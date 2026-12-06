from dataclasses import FrozenInstanceError, fields, is_dataclass
from datetime import timedelta
from unittest.mock import patch
from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from apps.ai.turn_contracts import (prepare_turn_snapshot, StagedTurnResult, ProposedIntentChanges,
    ProposedTelemetryEvent, ProposedDiscoveryChanges, ProposedDiscoveryField)
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.sessions_app.models import VisitorSession
from apps.uploads.models import UploadedDocument
from apps.visitors.models import Visitor


class SnapshotContractTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Example', company_name='Acme')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.message = ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Our factory needs help')

    def prepare(self, **kwargs):
        args = dict(session_token=self.session.session_token, conversation_id=self.conversation.id, message_id=self.message.id)
        args.update(kwargs)
        return prepare_turn_snapshot(**args)

    def test_t01_complete_snapshot(self):
        snap = self.prepare()
        self.assertEqual(snap.current_message.id, str(self.message.id))
        self.assertEqual(snap.session.visitor_id, str(self.visitor.id))
        self.assertEqual(snap.conversation.id, str(self.conversation.id))
        self.assertEqual(snap.history[-1], snap.current_message)
        self.assertEqual(len(snap.fingerprint), 64)

    def test_t02_missing_consultation(self):
        self.assertFalse(self.prepare().consultation.exists)
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_t03_preparation_is_read_only(self):
        with CaptureQueriesContext(connection) as queries:
            self.prepare()
        self.assertFalse([q['sql'] for q in queries if q['sql'].lstrip().upper().startswith(('INSERT', 'UPDATE', 'DELETE'))])
        self.assertFalse(ConsultationState.objects.exists())

    def test_t04_nested_immutability(self):
        snap = self.prepare()
        with self.assertRaises(FrozenInstanceError): snap.fingerprint = 'changed'
        with self.assertRaises(TypeError): snap.history[0] = snap.current_message
        with self.assertRaises(TypeError): ProposedIntentChanges('x', 'y', 0.5, evidence=['mutable'])

    def test_t05_no_live_models_or_querysets(self):
        def check(v):
            if is_dataclass(v):
                for f in fields(v): check(getattr(v, f.name))
            elif isinstance(v, tuple):
                for x in v: check(x)
            else: self.assertIsInstance(v, (str, int, float, bool, type(None)))
        check(self.prepare())

    def test_t06_other_session_denied(self):
        other = Visitor.objects.create(full_name='Other')
        session = VisitorSession.objects.create(visitor=other)
        with self.assertRaises(PermissionDenied): self.prepare(session_token=session.session_token)

    def test_t07_closed_session_denied(self):
        self.session.is_active = False; self.session.save(update_fields=['is_active'])
        with self.assertRaises(PermissionDenied): self.prepare()

    def test_t08_attachment_ownership_and_expiry(self):
        doc = UploadedDocument.objects.create(visitor=self.visitor, conversation=self.conversation, original_filename='x.pdf', file='x.pdf', file_type='application/pdf', file_extension='.pdf', file_size=1, checksum='x', validation_status='valid', processing_status='ready', expires_at=timezone.now()+timedelta(days=1))
        self.assertEqual(self.prepare(attachment_ids=[doc.id]).attachments[0].id, str(doc.id))
        doc.expires_at = timezone.now()-timedelta(seconds=1); doc.save(update_fields=['expires_at'])
        with self.assertRaises(PermissionDenied): self.prepare(attachment_ids=[doc.id])
        other = Visitor.objects.create(full_name='Other')
        doc.visitor = other; doc.expires_at = timezone.now()+timedelta(days=1); doc.save(update_fields=['visitor','expires_at'])
        with self.assertRaises(PermissionDenied): self.prepare(attachment_ids=[doc.id])

    def test_t09_fingerprint_context_and_later_message(self):
        baseline = self.prepare().fingerprint
        ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Later')
        self.assertEqual(baseline, self.prepare().fingerprint)
        ConsultationState.objects.create(conversation=self.conversation, current_focus='Planning')
        self.assertNotEqual(baseline, self.prepare().fingerprint)

    def test_t10_result_construction_does_not_write(self):
        with CaptureQueriesContext(connection) as queries:
            result = StagedTurnResult('abc', 'answer', discovery=ProposedDiscoveryChanges(fields=(ProposedDiscoveryField('industry', 'Factory', 'CONFIRMED', 0.9, str(self.message.id)),)))
        self.assertEqual(result.assistant_reply, 'answer')
        self.assertEqual(len(queries), 0)

    def test_t11_telemetry_separate(self):
        event = ProposedTelemetryEvent('gemini', 'model', 200, 12.0)
        result = StagedTurnResult('abc', 'answer', intent=ProposedIntentChanges('business', 'BUSINESS_ENQUIRY', 0.9), telemetry=(event,))
        self.assertEqual(result.telemetry[0].provider, 'gemini')
        self.assertEqual(result.intent.topic_intent, 'business')

    def test_t12_queue_preflight_integration(self):
        item = queue_service.enqueue_message(self.conversation, 'queued question', trigger_worker=False)
        with patch('apps.ai.turn_contracts.prepare_turn_snapshot', wraps=prepare_turn_snapshot) as prepare, patch('apps.conversations.queue_service.ai_orchestrator.process_turn', return_value={'reply': 'Answer', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []}):
            queue_service.process_conversation_queue(str(self.conversation.id))
        self.assertTrue(prepare.called)
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')

    def test_queued_prompt_and_intent_use_current_snapshot_message(self):
        from apps.ai.service import ai_orchestrator
        from apps.consultations.models import IntentClassificationRecord
        first = queue_service.enqueue_message(self.conversation, 'First unique warehouse issue', trigger_worker=False)
        second = queue_service.enqueue_message(self.conversation, 'Second unique payroll issue', trigger_worker=False)
        prompts = []
        def provider(contents, system, message, intent, context, full_prompt, day):
            prompts.append(full_prompt)
            return ({'reply': 'A useful response for this requirement.', 'stage': 'discovery',
                     'context_state': {}, 'quick_replies': []}, None, [])
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider):
            queue_service.process_conversation_queue(str(self.conversation.id))
        self.assertEqual(len(prompts), 2)
        self.assertIn('First unique warehouse issue', prompts[0])
        self.assertNotIn('Second unique payroll issue', prompts[0])
        self.assertIn('Second unique payroll issue', prompts[1])
        self.assertIn('A useful response for this requirement.', prompts[1])
        ids = list(IntentClassificationRecord.objects.filter(conversation=self.conversation)
                   .order_by('created_at').values_list('message_id', flat=True))
        self.assertEqual(ids, [str(first.user_message_id), str(second.user_message_id)])

    def test_fifo_snapshot_excludes_current_answer_on_retry_and_regeneration(self):
        first = queue_service.enqueue_message(self.conversation, 'First queued question', trigger_worker=False)
        second = queue_service.enqueue_message(self.conversation, 'Second queued question', trigger_worker=False)
        answer = ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content='Answer to first',
                                                     metadata={'user_message_id': str(first.user_message_id)})
        first.status = 'completed'; first.assistant_message = answer
        first.save(update_fields=['status', 'assistant_message'])
        second_snapshot = self.prepare(message_id=second.user_message_id)
        second_history = [m.content for m in second_snapshot.history]
        self.assertLess(second_history.index('Answer to first'), second_history.index('Second queued question'))
        retry = self.prepare(message_id=first.user_message_id)
        regen = self.prepare(message_id=first.user_message_id, regeneration_target_id=answer.id)
        for snapshot in (retry, regen):
            contents = [m.content for m in snapshot.history]
            self.assertNotIn('Answer to first', contents)
            self.assertNotIn('Second queued question', contents)

    def test_fifo_snapshot_includes_legacy_answer_linked_only_by_metadata(self):
        first = queue_service.enqueue_message(self.conversation, 'First queued question', trigger_worker=False)
        second = queue_service.enqueue_message(self.conversation, 'Second queued question', trigger_worker=False)
        ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content='Legacy answer',
                                           metadata={'user_message_id': str(first.user_message_id)})
        history = [m.content for m in self.prepare(message_id=second.user_message_id).history]
        self.assertLess(history.index('Legacy answer'), history.index('Second queued question'))

    def test_generation_uses_snapshot_profile_consultation_and_document(self):
        from apps.ai.service import ai_orchestrator
        state = ConsultationState.objects.create(
            conversation=self.conversation, current_focus='Original focus', business_domain='warehouse',
            facts=[{'type': 'domain_context', 'domain': 'warehouse', 'primary_problem': 'Original issue',
                    'functional_modules': ['Receiving']}],
        )
        doc = UploadedDocument.objects.create(
            visitor=self.visitor, conversation=self.conversation, original_filename='original.pdf', file='original.pdf',
            file_type='application/pdf', file_extension='.pdf', file_size=1, checksum='snapshot-test',
            validation_status='valid', processing_status='ready', extracted_text='Original document evidence',
        )
        self.message.content = 'Please summarize the document'; self.message.save(update_fields=['content'])
        snap = self.prepare()
        self.visitor.company_name = 'Changed company'; self.visitor.save(update_fields=['company_name'])
        state.current_focus = 'Changed focus'; state.save(update_fields=['current_focus'])
        doc.extracted_text = 'Changed document evidence'; doc.save(update_fields=['extracted_text'])
        captured = {}
        def provider(contents, system, message, intent, context, prompt, day):
            captured.update(system=system, context=context)
            return (None, 'simulated outage', [])
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider):
            result = ai_orchestrator.process_turn(self.conversation, self.message.content, turn_snapshot=snap)
        self.assertTrue(result['is_error'])
        self.assertEqual(captured['context']['current_focus'], 'Original focus')
        self.assertEqual(captured['context']['established_domains']['warehouse']['functional_modules'], ['Receiving'])
        self.assertIn('Acme', captured['system'])
        self.assertNotIn('Changed company', captured['system'])
        self.assertIn('Original document evidence', captured['system'])
        self.assertNotIn('Changed document evidence', captured['system'])

    def test_snapshot_fallback_document_path_needs_no_orm_reads(self):
        from apps.ai.service import ai_orchestrator
        from apps.ai.snapshot_inputs import snapshot_generation_inputs
        UploadedDocument.objects.create(
            visitor=self.visitor, conversation=self.conversation, original_filename='original.pdf', file='original.pdf',
            file_type='application/pdf', file_extension='.pdf', file_size=1, checksum='snapshot-test-2',
            validation_status='valid', processing_status='ready', text_summary='Summary',
        )
        snap = self.prepare()
        with CaptureQueriesContext(connection) as queries:
            visitor, state, conversation, documents = snapshot_generation_inputs(snap)
            previous, _, _ = ai_orchestrator._build_turn_context(state, visitor)
            result = ai_orchestrator._generate_dynamic_consulting_turn(
                visitor, 'Please summarize the document', previous, [], conversation=conversation,
            )
        self.assertEqual(len(queries), 0)
        self.assertIn('original.pdf', result['reply'])

    def test_snapshot_document_expired_before_generation_is_rejected(self):
        from apps.ai.service import ai_orchestrator
        doc = UploadedDocument.objects.create(
            visitor=self.visitor, conversation=self.conversation, original_filename='temporary.pdf', file='temporary.pdf',
            file_type='application/pdf', file_extension='.pdf', file_size=1, checksum='snapshot-expired',
            validation_status='valid', processing_status='ready', expires_at=timezone.now() + timedelta(days=1),
        )
        snap = self.prepare()
        doc.expires_at = timezone.now() - timedelta(seconds=1); doc.save(update_fields=['expires_at'])
        with patch.object(ai_orchestrator, '_generate_provider_response') as provider:
            with self.assertRaises(PermissionDenied):
                ai_orchestrator.process_turn(self.conversation, self.message.content, turn_snapshot=snap)
        provider.assert_not_called()

    def test_snapshot_visual_context_uses_history_without_orm_reads(self):
        from apps.ai.snapshot_inputs import snapshot_generation_inputs
        from apps.ai.visualization_orchestrator import ConversationContextResolver
        self.message.content = 'Our warehouse uses barcode scanners'
        self.message.save(update_fields=['content'])
        snap = self.prepare()
        with CaptureQueriesContext(connection) as queries:
            visitor, _, conversation, _ = snapshot_generation_inputs(snap)
            context = ConversationContextResolver.resolve_context(visitor, conversation, 'workflow')
        self.assertEqual(len(queries), 0)
        self.assertIsInstance(context, dict)

    def test_t13_regeneration_rejects_an_unrelated_turn(self):
        other = ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Other question')
        target = ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content='Reply', metadata={'user_message_id': str(other.id)})
        with self.assertRaises(PermissionDenied):
            self.prepare(regeneration_target_id=target.id)
        self.assertEqual(self.prepare(message_id=other.id, regeneration_target_id=target.id).regeneration_target.id, str(target.id))

    def test_t14_regeneration_supports_legacy_nearest_preceding_user(self):
        target = ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content='Reply')
        self.assertEqual(self.prepare(regeneration_target_id=target.id).regeneration_target.id, str(target.id))

    def test_t15_identity_and_consent_changes_update_fingerprint_without_otp(self):
        from apps.visitors.models import VisitorIdentity, VisitorConsent
        baseline = self.prepare().fingerprint
        identity = VisitorIdentity.objects.create(visitor=self.visitor, identity_type='email', identity_value='person@example.org', otp_code='sensitive-test-hash')
        snap = self.prepare()
        self.assertNotEqual(baseline, snap.fingerprint)
        self.assertNotIn('sensitive-test-hash', str(snap.visitor_identities))
        self.assertNotIn('person@example.org', repr(snap))
        VisitorConsent.objects.create(visitor=self.visitor, consent_type='data_storage', is_granted=True)
        self.assertNotEqual(snap.fingerprint, self.prepare().fingerprint)
        identity.otp_code = 'changed-hash'; identity.save(update_fields=['otp_code'])

    def test_t16_implicit_documents_share_owner_and_validation_rules(self):
        from apps.ai.service import ai_orchestrator
        other = Visitor.objects.create(full_name='Other')
        def document(name, owner, validation):
            return UploadedDocument.objects.create(
                visitor=owner, conversation=self.conversation, original_filename=name,
                file=name, file_type='application/pdf', file_extension='.pdf', file_size=1,
                checksum=name, validation_status=validation, processing_status='ready',
                extracted_text='unique-' + name,
            )
        allowed = document('allowed.pdf', self.visitor, 'valid')
        document('foreign.pdf', other, 'valid')
        document('rejected.pdf', self.visitor, 'rejected')
        snap = self.prepare()
        self.assertEqual([a.id for a in snap.implicit_attachments], [str(allowed.id)])
        context, _ = ai_orchestrator.get_attached_documents_context(self.conversation, 'Please summarize the document')
        self.assertIn('unique-allowed.pdf', context)
        self.assertNotIn('unique-foreign.pdf', context)
        self.assertNotIn('unique-rejected.pdf', context)
