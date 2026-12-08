import time
import uuid
from unittest.mock import patch, MagicMock
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.conversations.queue_service import queue_service, IdempotencyConflict, InvalidAttachment


class FifoQueueTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.visitor = Visitor.objects.create(
            full_name="Arun Kumar",
            company_name="Apex Automotive",
            industry="Automotive",
            designation="Plant Manager"
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            session_token=uuid.uuid4()
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title="Automotive Operations"
        )
        # Patch out the background thread trigger by default so tests run deterministically
        self.patcher = patch.object(queue_service, 'trigger_worker_async')
        self.mock_trigger = self.patcher.start()

    def tearDown(self):
        self.patcher.stop()

    def test_enqueue_retry_does_not_consume_sequence_and_rejects_conflict(self):
        first = queue_service.enqueue_message(self.conversation, 'Hello', idempotency_key='retry-key')
        retry = queue_service.enqueue_message(self.conversation, 'Hello', idempotency_key='retry-key')
        self.assertEqual(first.id, retry.id)
        self.assertEqual(first.status, 'queued')
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.current_sequence_counter, 1)
        with self.assertRaises(IdempotencyConflict):
            queue_service.enqueue_message(self.conversation, 'Different', idempotency_key='retry-key')

    def test_invalid_attachment_is_rejected_without_persisting_turn(self):
        with self.assertRaises(InvalidAttachment):
            queue_service.enqueue_message(self.conversation, 'Review', attachments=[{'id': str(uuid.uuid4())}])
        self.assertFalse(self.conversation.messages.exists())

    def test_message_request_rejects_invalid_wait_and_types(self):
        from apps.conversations.views import MessageRequestSerializer
        for value in ('NaN', 'Infinity', 9, -1, 'bad'):
            serializer = MessageRequestSerializer(data={'message': 'Hello', 'wait_seconds': value})
            self.assertFalse(serializer.is_valid(), value)
        serializer = MessageRequestSerializer(data={'message': 'Hello', 'attachments': 'invalid'})
        self.assertFalse(serializer.is_valid())

    def test_session_closure_requires_exact_token_and_boolean(self):
        url = f'/api/v1/sessions/{self.session.id}/end/'
        response = self.client.post(url, {'send_report_email': False}, format='json')
        self.assertEqual(response.status_code, 403)
        response = self.client.post(url, {'send_report_email': 'false'}, format='json',
                                    HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        self.assertEqual(response.status_code, 400)
        self.session.refresh_from_db()
        self.assertTrue(self.session.is_active)
        response = self.client.post(url, {'send_report_email': False}, format='json',
                                    HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        self.assertEqual(response.status_code, 200)
        self.session.refresh_from_db()
        self.assertFalse(self.session.is_active)

    def test_session_resource_id_and_query_token_are_not_credentials(self):
        url = f'/api/v1/conversations/{self.conversation.id}/messages/'
        self.assertEqual(self.client.get(url, HTTP_X_SESSION_TOKEN=str(self.session.id)).status_code, 403)
        self.assertEqual(self.client.get(url + f'?session_token={self.session.session_token}').status_code, 403)
        self.assertEqual(self.client.get(url, HTTP_X_SESSION_TOKEN='not-a-uuid').status_code, 403)
        self.assertEqual(self.client.get(url, HTTP_X_SESSION_TOKEN=str(self.session.session_token)).status_code, 200)

    def test_create_conversation_requires_matching_session_secret(self):
        url = '/api/v1/conversations/create/'
        payload = {'session_id': str(self.session.id), 'topic': 'New'}
        self.assertEqual(self.client.post(url, payload, format='json').status_code, 401)
        self.assertEqual(self.client.post(url, payload, format='json', HTTP_X_SESSION_TOKEN=str(self.session.id)).status_code, 401)
        self.assertEqual(self.client.post(url, payload, format='json', HTTP_X_SESSION_TOKEN=str(self.session.session_token)).status_code, 201)

    @patch('apps.ai.service.ai_orchestrator.process_turn')
    def test_enqueue_atomic_sequence_monotonicity(self, mock_process):
        mock_process.return_value = {
            'reply': 'Analysis complete',
            'stage': 'diagnosis',
            'quick_replies': ['Option A', 'Option B']
        }

        # Enqueue 3 rapid messages
        item1 = queue_service.enqueue_message(self.conversation, "First message: Line bottleneck")
        item2 = queue_service.enqueue_message(self.conversation, "Second message: Shift timings")
        item3 = queue_service.enqueue_message(self.conversation, "Third message: Maintenance logs")

        self.assertEqual(item1.sequence_number, 1)
        self.assertEqual(item2.sequence_number, 2)
        self.assertEqual(item3.sequence_number, 3)

        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.current_sequence_counter, 3)

    @override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
    @patch('apps.ai.service.ai_orchestrator.process_turn')
    def test_sequential_fifo_order_execution(self, mock_process):
        processed_sequence = []

        def side_effect(conv, text, **kwargs):
            processed_sequence.append(text)
            return {
                'reply': f"Response to: {text}",
                'stage': 'solution',
                'context_state': {'current_focus': text}
            }

        mock_process.side_effect = side_effect

        # Enqueue messages
        queue_service.enqueue_message(self.conversation, "Msg 1")
        queue_service.enqueue_message(self.conversation, "Msg 2")
        queue_service.enqueue_message(self.conversation, "Msg 3")

        # Run worker processing synchronously
        queue_service.process_conversation_queue(str(self.conversation.id))

        # Verify strict FIFO execution order
        self.assertEqual(processed_sequence, ["Msg 1", "Msg 2", "Msg 3"])

        # Check all QueuedMessages completed
        items = QueuedMessage.objects.filter(conversation=self.conversation).order_by('sequence_number')
        self.assertEqual(items.count(), 3)
        for idx, it in enumerate(items, 1):
            self.assertEqual(it.status, 'completed')
            self.assertEqual(it.sequence_number, idx)
            self.assertIsNotNone(it.assistant_message)
            self.assertEqual(it.assistant_message.metadata.get('sequence_number'), idx)

    def test_queue_status_api(self):
        item1 = queue_service.enqueue_message(self.conversation, "Hello queue")
        
        response = self.client.get(
            f"/api/v1/conversations/{self.conversation.id}/queue/",
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()

        self.assertEqual(data['conversation_id'], str(self.conversation.id))
        self.assertEqual(data['total_queued'], 1)
        self.assertTrue(len(data['items']) >= 1)
        self.assertEqual(data['items'][0]['sequence_number'], 1)

    @patch('apps.ai.service.ai_orchestrator.process_turn')
    def test_retry_queued_message(self, mock_process):
        mock_process.return_value = {'reply': 'Recovered response', 'stage': 'solution'}

        item = queue_service.enqueue_message(self.conversation, "Failing test message")
        item.status = 'failed'
        item.retry_count = 3
        item.error_message = "Simulated API timeout"
        item.save()

        # Retry through service
        success = queue_service.retry_queued_message(str(item.id))
        self.assertTrue(success)

        item.refresh_from_db()
        self.assertEqual(item.status, 'queued')
        self.assertEqual(item.retry_count, 0)
        self.assertEqual(item.error_message, '')

    @override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
    @patch('apps.ai.service.ai_orchestrator.process_turn')
    def test_independent_conversations_concurrency(self, mock_process):
        conv2 = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title="Second Conversation"
        )

        mock_process.side_effect = lambda conv, text, **kwargs: {'reply': f"Processed {conv.id}: {text}", 'stage': 'solution'}

        item1 = queue_service.enqueue_message(self.conversation, "Conv 1 Turn")
        item2 = queue_service.enqueue_message(conv2, "Conv 2 Turn")

        # Process each independent queue
        queue_service.process_conversation_queue(str(self.conversation.id))
        queue_service.process_conversation_queue(str(conv2.id))

        item1.refresh_from_db()
        item2.refresh_from_db()

        self.assertEqual(item1.status, 'completed')
        self.assertEqual(item2.status, 'completed')
        self.assertEqual(item1.assistant_message.content, f"Processed {self.conversation.id}: Conv 1 Turn")
        self.assertEqual(item2.assistant_message.content, f"Processed {conv2.id}: Conv 2 Turn")


class ConversationAndContextLifecycleTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.visitor = Visitor.objects.create(
            full_name="Manikandan RK",
            company_name="Tata Consultancy Services",
            industry="Manufacturing",
            designation="IT Specialist"
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            session_token=uuid.uuid4()
        )

    def test_new_conversation_creates_database_persisted_greeting(self):
        """Verify New Chat endpoint creates a genuinely new conversation with persisted greeting in DB."""
        self.client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        response = self.client.post('/api/v1/conversations/create/', {
            'session_id': str(self.session.id),
            'topic': 'New Consultation'
        })
        self.assertEqual(response.status_code, 201)
        data = response.json()
        new_conv_id = data['conversation_id']

        # Verify conversation exists in DB
        conv = Conversation.objects.get(id=new_conv_id)
        self.assertEqual(conv.visitor, self.visitor)
        self.assertEqual(conv.session, self.session)

        # Verify initial greeting message exists in DB
        msgs = ConversationMessage.objects.filter(conversation=conv)
        self.assertEqual(msgs.count(), 1)
        greeting = msgs.first()
        self.assertEqual(greeting.role, 'assistant')
        self.assertIn("Manikandan", greeting.content)
        self.assertIn('quick_replies', greeting.metadata)
        self.assertEqual(len(greeting.metadata['quick_replies']), 0)

    def test_new_conversation_idempotency_guard(self):
        """Verify explicit New Chat creates distinct conversations unless explicit idempotency_key is reused."""
        self.client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        # 1. Distinct new conversations without idempotency key
        resp1 = self.client.post('/api/v1/conversations/create/', {'session_id': str(self.session.id)})
        self.assertEqual(resp1.status_code, 201)
        conv1_id = resp1.json()['conversation_id']

        resp2 = self.client.post('/api/v1/conversations/create/', {'session_id': str(self.session.id)})
        self.assertEqual(resp2.status_code, 201)
        conv2_id = resp2.json()['conversation_id']
        self.assertNotEqual(conv1_id, conv2_id)

        # 2. Reusing idempotency key returns existing conversation safely
        key = "idemp-client-key-123"
        resp3 = self.client.post('/api/v1/conversations/create/', {'session_id': str(self.session.id), 'idempotency_key': key})
        self.assertEqual(resp3.status_code, 201)
        conv3_id = resp3.json()['conversation_id']

        resp4 = self.client.post('/api/v1/conversations/create/', {'session_id': str(self.session.id), 'idempotency_key': key})
        self.assertEqual(resp4.status_code, 200)
        self.assertEqual(resp4.json()['conversation_id'], conv3_id)

    def test_conversation_switching_and_message_isolation(self):
        """Verify conversation messages are strictly isolated per conversation."""
        conv_a = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Warehouse Consultation")
        conv_b = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Payroll Consultation")

        ConversationMessage.objects.create(conversation=conv_a, role='user', content="Warehouse layout question")
        ConversationMessage.objects.create(conversation=conv_b, role='user', content="Overtime calculation question")

        resp_a = self.client.get(
            f'/api/v1/conversations/{conv_a.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        resp_b = self.client.get(
            f'/api/v1/conversations/{conv_b.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )

        msgs_a = [m['content'] for m in resp_a.json()]
        msgs_b = [m['content'] for m in resp_b.json()]

        self.assertIn("Warehouse layout question", msgs_a)
        self.assertNotIn("Overtime calculation question", msgs_a)

        self.assertIn("Overtime calculation question", msgs_b)
        self.assertNotIn("Warehouse layout question", msgs_b)

    def test_dynamic_roadmap_generation_and_persistence(self):
        """Verify AI consulting turn updates implementation roadmap dynamically."""
        from apps.ai.service import ai_orchestrator
        conv = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Workforce Discovery")
        
        # Simulate processing turn with workforce requirements
        with patch.object(ai_orchestrator, 'client', None): # triggers robust deterministic fallback
            result = ai_orchestrator.process_turn(conv, "We have shift scheduling and payroll calculation delays")

        state = conv.consultation_state
        self.assertIsNotNone(state)
        self.assertIsNotNone(state.implementation_roadmap)
        self.assertEqual(len(state.implementation_roadmap), 4)
        phase_names = [p.get('title') or p.get('name', '') for p in state.implementation_roadmap]
        self.assertTrue(any('Assessment' in p for p in phase_names))

    def test_otp_registration_flow_for_new_and_existing_visitors(self):
        """Verify OTP request, OTP verify, and registration flow works with hashed OTP in DB."""
        from django.contrib.auth.hashers import make_password
        from django.test import override_settings
        from apps.visitors.models import VisitorIdentity

        # 1. Request OTP for brand new number under dev SMS console adapter
        with override_settings(DEBUG=True, OTP_SMS_PROVIDER='console'):
            req_resp = self.client.post('/api/v1/auth/otp/request/', {
                'identifier': '+919876543210',
                'intent': 'register'
            })
        self.assertEqual(req_resp.status_code, 200)
        req_data = req_resp.json()
        self.assertTrue(req_data['success'])
        # test_otp is NOT returned in production API response for security
        self.assertNotIn('test_otp', req_data)

        # Set known OTP hash in identity record to test verification
        identity = VisitorIdentity.objects.filter(identity_value='+919876543210').first()
        self.assertIsNotNone(identity)
        identity.otp_code = make_password('654321')
        identity.save(update_fields=['otp_code'])

        # 2. Verify OTP with correct code
        ver_resp = self.client.post('/api/v1/auth/otp/verify/', {
            'identifier': '+919876543210',
            'otp': '654321',
            'intent': 'register'
        })
        self.assertEqual(ver_resp.status_code, 200)
        self.assertTrue(ver_resp.json()['success'])

        # 3. Register visitor
        reg_resp = self.client.post('/api/v1/visitors/register/', {
            'full_name': 'New Visitor',
            'company_name': 'Precision Engineering',
            'industry': 'Manufacturing',
            'designation': 'Operations Head',
            'mobile': '+919876543210',
            'email': 'newvisitor@precisioneng.com',
            'consent_storage': True,
            'consent_email': True
        })
        self.assertEqual(reg_resp.status_code, 201)
        reg_data = reg_resp.json()
        self.assertTrue(reg_data['success'])
        self.assertEqual(reg_data['visitor']['full_name'], 'New Visitor')
        self.assertIn('conversation_id', reg_data)
        self.assertIn('greeting', reg_data)

    def test_attachment_association_and_persistence(self):
        """Verify uploaded documents attach directly to message and restore when reading conversation messages."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.uploads.models import UploadedDocument

        conv = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Documented Analysis")
        doc = UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=conv,
            original_filename='warehouse_manifest.csv',
            file=SimpleUploadedFile("warehouse_manifest.csv", b"SKU,Qty\nA101,500\n", content_type="text/csv"),
            file_type='text/csv',
            file_extension='.csv',
            file_size=20,
            checksum='chk-manifest-999',
            processing_status='ready',
            validation_status='valid',
            extracted_text='SKU: A101, Qty: 500'
        )

        # Enqueue message referencing this attachment
        queue_item = queue_service.enqueue_message(
            conv,
            "Please analyze our manifest",
            attachments=[{'id': str(doc.id), 'name': 'warehouse_manifest.csv'}],
            trigger_worker=False
        )

        doc.refresh_from_db()
        self.assertEqual(doc.message_id, queue_item.user_message.id)
        self.assertEqual(queue_item.attachments, [{'id': str(doc.id)}])
        self.assertNotIn('extracted_text', queue_item.user_message.metadata['user_attachments'][0])

        # Fetch messages endpoint
        resp = self.client.get(
            f'/api/v1/conversations/{conv.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(resp.status_code, 200)
        msgs = resp.json()
        self.assertEqual(len(msgs), 1)
        user_msg = msgs[0]
        self.assertEqual(len(user_msg['attachments']), 1)
        att = user_msg['attachments'][0]
        self.assertEqual(att['original_filename'], 'warehouse_manifest.csv')
        self.assertIn('download_url', att)

    def test_multi_tab_solution_presentation_persistence_and_isolation(self):
        """Verify visual solution presentation persists in metadata and remains isolated per conversation."""
        from apps.ai.service import ai_orchestrator
        from apps.conversations.queue_service import queue_service
        conv_a = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Warehouse Optimization")
        conv_b = Conversation.objects.create(visitor=self.visitor, session=self.session, title="General Conversation")

        # Process a visual request through the FIFO queue on Conv A
        with patch.object(ai_orchestrator, 'client', None):
            queue_item = queue_service.enqueue_message(conv_a, "Visualize warehouse workflow", trigger_worker=False)
            queue_service.process_conversation_queue(str(conv_a.id))

        # Conv A should have an assistant message with visual_representation
        resp_a = self.client.get(
            f'/api/v1/conversations/{conv_a.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(resp_a.status_code, 200)
        msgs_a = resp_a.json()
        assistant_msgs_a = [m for m in msgs_a if m['role'] == 'assistant' and m.get('visual_representation')]
        self.assertTrue(len(assistant_msgs_a) > 0, "Conv A should have a visual representation in assistant message")
        
        v_rep = assistant_msgs_a[0]['visual_representation']
        self.assertEqual(v_rep['active_tab'], 'workflow')
        self.assertIn('tabs_data', v_rep)
        self.assertIn('workflow', v_rep['tabs_data'])
        self.assertIn('architecture', v_rep['tabs_data'])
        self.assertIn('modules', v_rep['tabs_data'])
        self.assertIn('features', v_rep['tabs_data'])
        self.assertIn('use_cases', v_rep['tabs_data'])
        self.assertIn('roadmap', v_rep['tabs_data'])

        # Conv B should have no messages or visuals from Conv A
        resp_b = self.client.get(
            f'/api/v1/conversations/{conv_b.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(resp_b.status_code, 200)
        msgs_b = resp_b.json()
        self.assertEqual(len(msgs_b), 0, "Conv B must not receive Conv A messages or visuals")

    def test_message_feedback_persistence_and_attachment_metadata(self):
        """Verify message helpful/not_helpful feedback persists in metadata and enriched attachment metadata is serialized."""
        from django.core.files.uploadedfile import SimpleUploadedFile
        from apps.uploads.models import UploadedDocument

        conv = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Feedback Test")
        doc = UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=conv,
            original_filename='blueprint.pdf',
            file=SimpleUploadedFile("blueprint.pdf", b"%PDF-1.4\n%%EOF", content_type="application/pdf"),
            file_type='application/pdf',
            file_extension='.pdf',
            file_size=15,
            checksum='chk-bp-123',
            processing_status='ready',
            validation_status='valid',
            text_summary='PDF Document with 1 page(s).',
            extracted_text='Extracted page 1 details'
        )
        q_item = queue_service.enqueue_message(
            conv,
            "Review attached PDF",
            attachments=[{'id': str(doc.id)}],
            trigger_worker=False
        )
        assistant_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content='Here is the review of blueprint.pdf'
        )

        # Persist helpful feedback
        patch_res = self.client.patch(
            f'/api/v1/conversations/{conv.id}/',
            {'message_feedback': {'message_id': str(assistant_msg.id), 'feedback': 'helpful'}},
            format='json',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.json()['message_feedback']['feedback'], 'helpful')

        # Retrieve messages and inspect feedback + enriched attachment fields
        get_res = self.client.get(
            f'/api/v1/conversations/{conv.id}/messages/',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token)
        )
        self.assertEqual(get_res.status_code, 200)
        msgs = get_res.json()
        user_m = next(m for m in msgs if m['id'] == str(q_item.user_message.id))
        att = user_m['attachments'][0]
        self.assertEqual(att['file_extension'], '.pdf')
        self.assertEqual(att['file_size'], 15)
        self.assertEqual(att['extracted_text'], 'Extracted page 1 details')
        asst_m = next(m for m in msgs if m['id'] == str(assistant_msg.id))
        self.assertEqual(asst_m['feedback'], 'helpful')

        # Switch to not_helpful and then clear feedback
        patch_not_helpful = self.client.patch(
            f'/api/v1/conversations/{conv.id}/',
            {'message_feedback': {'message_id': str(assistant_msg.id), 'feedback': 'not_helpful'}},
            format='json',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token),
        )
        self.assertEqual(patch_not_helpful.status_code, 200)
        self.assertEqual(patch_not_helpful.json()['message_feedback']['feedback'], 'not_helpful')

        patch_clear = self.client.patch(
            f'/api/v1/conversations/{conv.id}/',
            {'message_feedback': {'message_id': str(assistant_msg.id), 'feedback': None}},
            format='json',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token),
        )
        self.assertEqual(patch_clear.status_code, 200)
        self.assertIsNone(patch_clear.json()['message_feedback']['feedback'])

    @override_settings(QUEUE_EXECUTION_MODE='locked')  # legacy rollback-mode coverage
    def test_regenerate_assistant_message_in_place_and_guards(self):
        """Verify regenerate replaces an assistant response in place, clears stale feedback, and enforces guards."""
        conv = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Regen Test")
        greeting_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content='Welcome to CAL SmartAssist.',
            metadata={'sequence_number': 1},
        )
        user_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='user',
            content='How can we automate warehouse dispatch?',
            metadata={'sequence_number': 2},
        )
        assistant_msg = ConversationMessage.objects.create(
            conversation=conv,
            role='assistant',
            content='Original response',
            metadata={
                'sequence_number': 2,
                'user_message_id': str(user_msg.id),
                'feedback': 'not_helpful',
            },
        )

        # 1. Cannot regenerate an initial greeting with no preceding user prompt
        bad_res = self.client.post(
            f'/api/v1/conversations/{conv.id}/messages/{greeting_msg.id}/regenerate/',
            format='json',
            HTTP_X_SESSION_TOKEN=str(self.session.session_token),
        )
        self.assertEqual(bad_res.status_code, 400)

        # 2. Unauthorized access is blocked
        unauth_res = self.client.post(
            f'/api/v1/conversations/{conv.id}/messages/{assistant_msg.id}/regenerate/',
            format='json',
        )
        self.assertEqual(unauth_res.status_code, 403)

        # 3. Valid regenerate replaces assistant response in place and clears stale feedback
        mock_ai_turn = {
            'reply': 'Regenerated CALDIM Logistics recommendation with WMS/TMS dispatch optimization.',
            'intent': 'caldim_product_inquiry',
            'stage': 'recommendation',
            'quick_replies': ['Compare implementation phases'],
            'knowledge_sources': ['CAL Logistics Spec'],
            'context_state': {
                'industry': 'Automotive',
                'current_focus': 'Warehouse Dispatch Automation',
                'known_so_far': 'Dispatch bottlenecks',
                'still_to_clarify': 'Daily shipment volume',
            },
            'product_fit': {
                'status': 'fit_found',
                'title': 'CAL Logistics Fit',
                'message': 'Strong fit for integrated WMS/TMS workflows.',
                'matched_products': [
                    {
                        'product_name': 'CAL Logistics',
                        'fit_classification': 'direct_fit',
                        'rationale': 'Unifies warehouse dispatch and fleet tracking.',
                        'evidence_points': ['Real-time dispatch visibility'],
                        'gaps': [],
                        'requires_staff_review': False,
                    }
                ],
            },
            'is_error': False,
        }

        with patch('apps.conversations.queue_service.ai_orchestrator.process_turn', return_value=mock_ai_turn) as mock_turn:
            regen_res = self.client.post(
                f'/api/v1/conversations/{conv.id}/messages/{assistant_msg.id}/regenerate/',
                format='json',
                HTTP_X_SESSION_TOKEN=str(self.session.session_token),
            )

        self.assertEqual(regen_res.status_code, 200)
        mock_turn.assert_called_once()
        data = regen_res.json()
        self.assertEqual(data['id'], str(assistant_msg.id))
        self.assertEqual(data['content'], mock_ai_turn['reply'])
        self.assertEqual(data['regenerate_count'], 1)
        self.assertIsNone(data['feedback'])
        self.assertEqual(data['recommendations'][0]['product_name'], 'CAL Logistics')
        # Ensure no duplicate user messages were created
        self.assertEqual(conv.messages.filter(role='user').count(), 1)
        self.assertEqual(conv.messages.filter(role='assistant').count(), 2)


