import io
import json
import os
from unittest.mock import patch
from django.test import TestCase
from rest_framework.test import APIClient
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from apps.visitors.models import Visitor
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.consultations.models import ConsultationState
from apps.uploads.models import MobileUploadSession, UploadedDocument
from apps.ai.service import ai_orchestrator

class MobileUploadIntegrationTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.event = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026', is_active=True)
        self.day = ExpoEventDay.objects.create(event=self.event, day_number=1, is_current=True)
        self.visitor = Visitor.objects.create(
            full_name='MANIKANDAN R K',
            company_name='Tata Consultancy Service',
            industry='Manufacturing',
            designation='Operations Director'
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            expo_event=self.event,
            expo_day=self.day
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='Consultation with MANIKANDAN R K'
        )
        ConsultationState.objects.create(
            conversation=self.conversation,
            current_phase='discovery',
            discovered_industry='Manufacturing'
        )
        self.client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        self._orig_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_client

    def test_upload_session_status_and_revoke_require_credentials(self):
        created = self.client.post('/api/v1/uploads/sessions/create/',
                                   {'conversation_id': str(self.conversation.id)}, format='json').json()
        session_id = created['session_id']
        other = APIClient()
        self.assertEqual(other.get(f'/api/v1/uploads/sessions/{session_id}/status/').status_code, 403)
        self.assertEqual(other.post(f'/api/v1/uploads/sessions/{session_id}/revoke/').status_code, 403)
        self.assertEqual(other.get(f'/api/v1/uploads/sessions/{session_id}/status/',
                                   HTTP_X_UPLOAD_TOKEN=created['raw_token']).status_code, 200)
        self.assertEqual(self.client.post(f'/api/v1/uploads/sessions/{session_id}/revoke/').status_code, 200)

    def test_document_deletion_scrubs_legacy_attachment_snapshots(self):
        from apps.uploads.lifecycle import delete_document_and_artifacts
        created = self.client.post('/api/v1/uploads/sessions/create/',
                                   {'conversation_id': str(self.conversation.id)}, format='json').json()
        uploaded = self.client.post(f"/api/v1/uploads/sessions/{created['session_id']}/upload/",
            {'token': created['raw_token'], 'files': [SimpleUploadedFile('notes.txt', b'private text')]})
        self.assertEqual(uploaded.status_code, 201)
        doc = UploadedDocument.objects.get(id=uploaded.json()['documents'][0]['id'])
        snapshot = {'id': str(doc.id), 'extracted_text': 'private text', 'text_summary': 'private summary'}
        message = ConversationMessage.objects.create(conversation=self.conversation, role='user', content='Review', metadata={'user_attachments': [snapshot]})
        item = QueuedMessage.objects.create(conversation=self.conversation, visitor=self.visitor,
                                           content='Review', sequence_number=1, attachments=[snapshot])
        self.assertTrue(delete_document_and_artifacts(doc))
        message.refresh_from_db(); item.refresh_from_db(); doc.refresh_from_db()
        self.assertNotIn('extracted_text', message.metadata['user_attachments'][0])
        self.assertNotIn('text_summary', item.attachments[0])
        self.assertEqual(doc.status, 'deleted')

    def test_erasure_reports_failed_physical_deletion(self):
        created = self.client.post('/api/v1/uploads/sessions/create/',
                                   {'conversation_id': str(self.conversation.id)}, format='json').json()
        uploaded = self.client.post(f"/api/v1/uploads/sessions/{created['session_id']}/upload/",
            {'token': created['raw_token'], 'files': [SimpleUploadedFile('notes.txt', b'private text')]})
        doc = UploadedDocument.objects.get(id=uploaded.json()['documents'][0]['id'])
        path = doc.file.path
        try:
            with patch('django.core.files.storage.FileSystemStorage.delete', side_effect=OSError('simulated failure')):
                response = self.client.post('/api/v1/visitors/privacy/erasure-request/', {'reason': 'test'}, format='json')
            self.assertEqual(response.status_code, 500)
            self.assertFalse(response.json()['success'])
            self.assertEqual(response.json()['summary']['attachments_failed'], 1)
            doc.refresh_from_db()
            self.assertEqual(doc.status, 'deletion_failed')
            self.assertFalse(doc.is_active)
            self.assertEqual(doc.extracted_text, '')
        finally:
            if os.path.isfile(path):
                os.remove(path)

    def test_01_create_upload_session(self):
        """Test 1: Desktop generates QR upload session."""
        res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json')

        self.assertEqual(res.status_code, 201)
        data = res.json()
        self.assertTrue(data['success'])
        self.assertIn('session_id', data)
        self.assertIn('raw_token', data)
        self.assertIn('qr_code_data_url', data)
        self.assertTrue(data['qr_code_data_url'].startswith('data:image/png;base64,'))
        self.assertEqual(data['visitor']['name'], 'MANIKANDAN R K')

    def test_02_mobile_connect_and_status(self):
        """Test 2: Mobile phone connects upon scanning QR code."""
        # 1. Create session
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        # 2. Connect mobile
        conn_res = self.client.post(f'/api/v1/uploads/sessions/{session_id}/connect/', {
            'token': token
        }, content_type='application/json')
        self.assertEqual(conn_res.status_code, 200)
        self.assertEqual(conn_res.json()['status'], 'connected')

        # 3. Check status from desktop
        status_res = self.client.get(f'/api/v1/uploads/sessions/{session_id}/status/')
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.json()['status'], 'connected')

    def test_03_valid_file_uploads_and_extraction(self):
        """Test 3: Upload valid text and CSV files, verifying extraction."""
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        # Upload a CSV file
        csv_content = b"PartNumber,Quantity,Location,Status\nAX-101,450,Bin-A12,InStock\nBX-204,12,Bin-C04,CriticalLow\n"
        uploaded_csv = SimpleUploadedFile("inventory_report.csv", csv_content, content_type="text/csv")

        upload_res = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [uploaded_csv]}
        )
        self.assertEqual(upload_res.status_code, 201)
        data = upload_res.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['uploaded_count'], 1)
        doc = data['documents'][0]
        self.assertEqual(doc['original_filename'], 'inventory_report.csv')
        self.assertEqual(doc['processing_status'], 'ready')

        # Verify document stored and extracted text exists
        doc_obj = UploadedDocument.objects.get(id=doc['id'])
        self.assertIn('AX-101', doc_obj.extracted_text)
        self.assertIn('CriticalLow', doc_obj.extracted_text)

    def test_04_unsupported_and_corrupt_files_rejected(self):
        """Test 4: Rejects unsupported extensions (.exe) and corrupt PDF headers."""
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        # 1. Unsupported extension
        fake_exe = SimpleUploadedFile("payload.exe", b"binary content", content_type="application/octet-stream")
        res_exe = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [fake_exe]}
        )
        self.assertEqual(res_exe.status_code, 400)
        self.assertIn("Unsupported file extension", res_exe.json()['errors'][0])

        # 2. Corrupt PDF (does not start with %PDF)
        corrupt_pdf = SimpleUploadedFile("corrupt.pdf", b"NOT_A_REAL_PDF_DATA", content_type="application/pdf")
        res_pdf = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [corrupt_pdf]}
        )
        self.assertEqual(res_pdf.status_code, 400)
        self.assertIn("Corrupt or invalid PDF file header", res_pdf.json()['errors'][0])

    def test_05_revoked_session_rejects_upload(self):
        """Test 5: Revoked upload session denies any subsequent upload attempts."""
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        # Revoke session
        rev_res = self.client.post(f'/api/v1/uploads/sessions/{session_id}/revoke/')
        self.assertEqual(rev_res.status_code, 200)

        # Attempt upload
        txt_file = SimpleUploadedFile("notes.txt", b"Plant operations notes", content_type="text/plain")
        fail_res = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [txt_file]}
        )
        self.assertEqual(fail_res.status_code, 400)
        self.assertIn("revoked", fail_res.json()['error'])

    def test_06_ai_analyzes_uploaded_documents(self):
        """Test 6: AI Orchestrator retrieves and analyzes the uploaded documents."""
        # Create an uploaded document attached to conversation
        doc = UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=self.conversation,
            original_filename='warehouse_spares_discrepancy.csv',
            file=SimpleUploadedFile("warehouse_spares_discrepancy.csv", b"Part,ActualCount,SystemCount,Variance\nBearing-6204,10,50,-40\nSeal-Ring,0,100,-100\n"),
            file_type='text/csv',
            file_extension='.csv',
            file_size=120,
            checksum='test-checksum-12345',
            validation_status='valid',
            processing_status='ready',
            extracted_text="Part,ActualCount,SystemCount,Variance\nBearing-6204,10,50,-40\nSeal-Ring,0,100,-100",
            text_summary="CSV Dataset with 2 variance rows."
        )

        # Ask AI to analyze the document
        turn = ai_orchestrator.process_turn(self.conversation, "Analyze the uploaded warehouse report and find discrepancies")
        reply = turn.get('reply', '')
        self.assertTrue(len(reply) > 20)
        # Should cite document or mention discrepancies
        self.assertTrue('warehouse' in reply.lower() or 'discrepanc' in reply.lower() or 'document' in reply.lower())

    def test_07_image_upload_and_multimodal_readiness(self):
        """Test 7: Upload a real PNG image, verify metadata, is_image property, and readiness."""
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (150, 80), color=(255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle([10, 10, 70, 70], fill=(18, 109, 101))
        d.text((20, 30), 'CONVEYOR', fill=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        png_bytes = buf.getvalue()

        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        uploaded_img = SimpleUploadedFile("conveyor_line.png", png_bytes, content_type="image/png")
        upload_res = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [uploaded_img]}
        )
        self.assertEqual(upload_res.status_code, 201)
        data = upload_res.json()
        self.assertEqual(data['uploaded_count'], 1)
        doc_data = data['documents'][0]
        self.assertTrue(doc_data['is_image'])
        self.assertEqual(doc_data['processing_status'], 'ready')

        # Check model properties
        doc_obj = UploadedDocument.objects.get(id=doc_data['id'])
        self.assertTrue(doc_obj.is_image)
        self.assertEqual(doc_obj.normalized_mime_type, 'image/png')
        self.assertIn("Visual Image Input", doc_obj.extracted_text)

    def test_08_corrupt_image_rejection(self):
        """Test 8: Upload a corrupt file pretending to be PNG, must be safely rejected with 400."""
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        corrupt_file = SimpleUploadedFile("fake_photo.png", b"Not a real PNG header at all", content_type="image/png")
        upload_res = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [corrupt_file]}
        )
        self.assertEqual(upload_res.status_code, 400)
        data = upload_res.json()
        self.assertEqual(data['uploaded_count'], 0)
        self.assertTrue(len(data['errors']) > 0)
        self.assertIn("Corrupt", data['errors'][0])

    def test_09_multimodal_image_ai_turn(self):
        """Test 9: AI processes visual question for attached image without generic document response."""
        from PIL import Image, ImageDraw
        img = Image.new('RGB', (100, 60), color=(255, 255, 255))
        d = ImageDraw.Draw(img)
        d.rectangle([5, 5, 50, 50], fill=(18, 109, 101))
        d.text((10, 20), 'AGV', fill=(255, 255, 255))
        buf = io.BytesIO()
        img.save(buf, format='PNG')

        doc = UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=self.conversation,
            original_filename='warehouse_agv_floor.png',
            file=SimpleUploadedFile("warehouse_agv_floor.png", buf.getvalue(), content_type="image/png"),
            file_type='image/png',
            file_extension='.png',
            file_size=len(buf.getvalue()),
            checksum='test-agv-checksum',
            validation_status='valid',
            processing_status='ready',
            text_summary="Visual Input (100x60 px, PNG)",
            extracted_text="[Visual Image Input: PNG Image (100x60 px)]"
        )

        turn = ai_orchestrator.process_turn(self.conversation, "What equipment is shown in this visual image?")
        reply = turn.get('reply', '')
        self.assertTrue(len(reply) > 20)
        # Must NOT return generic "I have analyzed your uploaded document"
        self.assertNotIn("analyzed the 1 document(s)", reply)
        # Should refer to image, agv, equipment, or visual inspection
        reply_lower = reply.lower()
        self.assertTrue(
            'agv' in reply_lower or 
            'image' in reply_lower or 
            'visual' in reply_lower or 
            'equipment' in reply_lower or 
            'warehouse' in reply_lower or
            'conveyor' in reply_lower
        )

    def test_10_mixed_document_and_image_context(self):
        """Test 10: Both document and image attached; context reflects both."""
        from PIL import Image
        buf = io.BytesIO()
        Image.new('RGB', (50, 50), color=(18, 109, 101)).save(buf, format='PNG')

        UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=self.conversation,
            original_filename='layout_photo.png',
            file=SimpleUploadedFile("layout_photo.png", buf.getvalue(), content_type="image/png"),
            file_type='image/png',
            file_extension='.png',
            file_size=len(buf.getvalue()),
            checksum='test-img-chk',
            validation_status='valid',
            processing_status='ready',
            text_summary="Visual Input (50x50 px, PNG)"
        )
        UploadedDocument.objects.create(
            visitor=self.visitor,
            conversation=self.conversation,
            original_filename='inventory_report.txt',
            file=SimpleUploadedFile("inventory_report.txt", b"Pallets: 450", content_type="text/plain"),
            file_type='text/plain',
            file_extension='.txt',
            file_size=12,
            checksum='test-txt-chk',
            validation_status='valid',
            processing_status='ready',
            text_summary="Plain Text Document (12 characters).",
            extracted_text="Pallets: 450"
        )

        context_text, image_docs = ai_orchestrator.get_attached_documents_context(self.conversation)
        self.assertEqual(len(image_docs), 1)
        self.assertIn("ATTACHED VISITOR DOCUMENTS & INDUSTRIAL VISUALS", context_text)
        self.assertIn("layout_photo.png", context_text)
        self.assertIn("inventory_report.txt", context_text)
        self.assertTrue(image_docs[0].is_image)

    def test_11_pdf_upload_authorized_binary_download_and_idor_protection(self):
        """Test 11: Uploaded PDF returns extracted_text, streams original %PDF bytes to owner, and blocks other visitors."""
        minimal_pdf = (
            b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"
        )
        create_res = self.client.post('/api/v1/uploads/sessions/create/', {
            'conversation_id': str(self.conversation.id)
        }, content_type='application/json').json()
        session_id = create_res['session_id']
        token = create_res['raw_token']

        pdf_file = SimpleUploadedFile("spec_sheet.pdf", minimal_pdf, content_type="application/octet-stream")
        upload_res = self.client.post(
            f'/api/v1/uploads/sessions/{session_id}/upload/',
            {'token': token, 'files': [pdf_file]}
        )
        self.assertEqual(upload_res.status_code, 201)
        doc_data = upload_res.json()['documents'][0]
        self.assertIn('extracted_text', doc_data)
        download_url = doc_data['download_url']

        # Owner downloads binary PDF
        dl_res = self.client.get(download_url)
        self.assertEqual(dl_res.status_code, 200)
        self.assertEqual(dl_res['Content-Type'], 'application/pdf')
        self.assertEqual(dl_res['X-Content-Type-Options'], 'nosniff')
        self.assertIn('no-store', dl_res['Cache-Control'])
        dl_bytes = b''.join(dl_res.streaming_content)
        self.assertTrue(dl_bytes.startswith(b'%PDF'))

        # Different visitor cannot access document (403)
        other_visitor = Visitor.objects.create(
            full_name='Other Visitor',
            company_name='Other Co',
            industry='Retail',
            designation='Lead'
        )
        other_session = VisitorSession.objects.create(visitor=other_visitor, expo_event=self.event, expo_day=self.day)
        other_client = APIClient()
        other_client.credentials(HTTP_X_SESSION_TOKEN=str(other_session.session_token))
        unauth_res = other_client.get(download_url)
        self.assertEqual(unauth_res.status_code, 403)

        # Unauthenticated request rejected (403)
        anon_res = APIClient().get(download_url)
        self.assertEqual(anon_res.status_code, 403)



