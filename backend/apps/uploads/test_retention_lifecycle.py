"""Retention lifecycle acceptance with real files in isolated temporary storage.

Every test writes actual bytes under a throwaway MEDIA_ROOT and asserts on the
file system, not on a dry-run count.
"""
import os
import shutil
import tempfile
from datetime import timedelta
from unittest.mock import patch

from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.conversations.models import Conversation, ConversationMessage, QueuedMessage
from apps.core.models import ActivityAuditLog
from apps.knowledge.models import KnowledgeDocument
from apps.notifications.models import TranscriptEmailJob
from apps.notifications.transcript_service import cleanup_expired_consultation_reports
from apps.sessions_app.models import VisitorSession
from apps.uploads.lifecycle import cleanup_expired_visitor_documents, get_effective_retention_policy
from apps.uploads.models import UploadedDocument
from apps.visitors.models import Visitor


class RetentionLifecycleTests(TestCase):
    def setUp(self):
        self.media = tempfile.mkdtemp(prefix='calsmart_retention_')
        self._ov = override_settings(MEDIA_ROOT=self.media)
        self._ov.enable()
        self.visitor = Visitor.objects.create(full_name='Retention visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.client = APIClient()
        self.client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        self.policy = get_effective_retention_policy()

    def tearDown(self):
        self._ov.disable()
        shutil.rmtree(self.media, ignore_errors=True)

    def doc(self, expired=True, name='plan.txt'):
        document = UploadedDocument(
            visitor=self.visitor, conversation=self.conv, original_filename=name, file_type='text/plain',
            file_extension='.txt', file_size=11, checksum='0' * 64, validation_status='valid',
            processing_status='ready', extracted_text='secret plan text', text_summary='secret summary',
            status='active', is_active=True,
            expires_at=timezone.now() + (timedelta(hours=-1) if expired else timedelta(hours=100)))
        document.file.save(name, ContentFile(b'secret plan'), save=False)
        derived = os.path.join(self.media, f'derived_{name}.cache')
        with open(derived, 'wb') as fh:
            fh.write(b'derived extract')
        document.derived_artifacts = [derived]
        document.save()
        return document

    def assert_physically_deleted(self, doc, path, derived):
        doc.refresh_from_db()
        self.assertEqual((doc.status, doc.is_active), ('deleted', False))
        self.assertFalse(os.path.exists(path))
        self.assertFalse(os.path.exists(derived))
        self.assertEqual(doc.extracted_text, '')
        self.assertNotIn('secret', doc.text_summary)
        self.assertIsNotNone(doc.deleted_at)

    def test_t01_expired_file_and_derived_artifacts_are_physically_removed(self):
        doc = self.doc()
        path, derived = doc.file.path, doc.derived_artifacts[0]
        self.assertTrue(os.path.exists(path) and os.path.exists(derived))
        stats = cleanup_expired_visitor_documents()
        self.assertEqual((stats['claimed'], stats['deleted'], stats['failed']), (1, 1, 0))
        self.assert_physically_deleted(doc, path, derived)
        audit = ActivityAuditLog.objects.get(action='temporary_document_deleted', resource_id=str(doc.id))
        self.assertNotIn('plan.txt', str(audit.details))
        self.assertNotIn('secret', str(audit.details))

    def test_t02_unexpired_and_staff_knowledge_documents_are_preserved(self):
        keep = self.doc(expired=False, name='keep.txt')
        knowledge = KnowledgeDocument.objects.create(title='Staff evidence', status='approved', raw_text='kept')
        cleanup_expired_visitor_documents()
        keep.refresh_from_db()
        self.assertEqual(keep.status, 'active')
        self.assertTrue(os.path.exists(keep.file.path))
        self.assertTrue(KnowledgeDocument.objects.filter(pk=knowledge.pk, status='approved').exists())

    def test_t03_extracted_text_copies_in_messages_and_queue_are_scrubbed(self):
        doc = self.doc()
        attachment = {'id': str(doc.id), 'extracted_text': 'secret plan text', 'text_summary': 'secret summary'}
        message = ConversationMessage.objects.create(conversation=self.conv, role='user', content='See attached',
                                                     metadata={'user_attachments': [attachment]})
        item = QueuedMessage.objects.create(conversation=self.conv, visitor=self.visitor, content='See attached',
                                            attachments=[attachment], status='completed', sequence_number=1)
        cleanup_expired_visitor_documents()
        message.refresh_from_db(); item.refresh_from_db()
        self.assertNotIn('secret', str(message.metadata))
        self.assertNotIn('secret', str(item.attachments))
        self.assertEqual(message.metadata['user_attachments'][0]['status'], 'deleted')

    def test_t04_cleanup_is_idempotent_and_tolerates_already_missing_file(self):
        doc = self.doc()
        os.remove(doc.file.path)  # removed out of band
        self.assertEqual(cleanup_expired_visitor_documents()['deleted'], 1)
        self.assertEqual(cleanup_expired_visitor_documents(), {'claimed': 0, 'deleted': 0, 'failed': 0})
        doc.refresh_from_db()
        self.assertEqual(doc.status, 'deleted')

    def test_t05_failed_physical_delete_is_retried_after_delay_and_alerts(self):
        doc = self.doc()
        path = doc.file.path
        with patch('apps.uploads.lifecycle.os.remove', side_effect=PermissionError('locked by scanner')):
            self.assertEqual(cleanup_expired_visitor_documents()['failed'], 1)
        doc.refresh_from_db()
        self.assertEqual((doc.status, doc.is_active), ('deletion_failed', False))
        self.assertIn('locked by scanner', doc.last_deletion_error)
        # Not retried before the configured delay.
        self.assertEqual(cleanup_expired_visitor_documents()['claimed'], 0)
        UploadedDocument.objects.filter(pk=doc.pk).update(updated_at=timezone.now() - timedelta(hours=1))
        stats = cleanup_expired_visitor_documents()
        self.assertEqual(stats['deleted'], 1)
        self.assertFalse(os.path.exists(path))

    def test_t06_worker_crash_mid_deletion_is_recovered(self):
        doc = self.doc()
        path = doc.file.path
        UploadedDocument.objects.filter(pk=doc.pk).update(status='deleting')  # crashed worker
        self.assertEqual(cleanup_expired_visitor_documents()['claimed'], 0)  # not stolen while fresh
        UploadedDocument.objects.filter(pk=doc.pk).update(updated_at=timezone.now() - timedelta(hours=1))
        self.assertEqual(cleanup_expired_visitor_documents()['deleted'], 1)
        self.assertFalse(os.path.exists(path))

    def test_t07_expired_and_deleted_documents_reject_access(self):
        doc = self.doc()
        url = f'/api/v1/uploads/documents/{doc.id}/download/'
        response = self.client.get(url)
        self.assertEqual(response.status_code, 410)  # expired before the worker runs
        cleanup_expired_visitor_documents()
        self.assertEqual(self.client.get(url).status_code, 410)
        other = Visitor.objects.create(full_name='Other', company_name='Other')
        other_session = VisitorSession.objects.create(visitor=other)
        intruder = APIClient()
        intruder.credentials(HTTP_X_SESSION_TOKEN=str(other_session.session_token))
        self.assertEqual(intruder.get(url).status_code, 403)

    def test_t08_management_command_deletes_and_dry_run_does_not(self):
        doc = self.doc()
        call_command('cleanup_expired_documents', '--dry-run', stdout=open(os.devnull, 'w'))
        self.assertTrue(os.path.exists(doc.file.path))
        path = doc.file.path
        call_command('cleanup_expired_documents', stdout=open(os.devnull, 'w'))
        self.assertFalse(os.path.exists(path))

    def test_t09_expired_report_pdfs_and_snapshots_are_purged(self):
        job = TranscriptEmailJob.objects.create(
            session=self.session, visitor=self.visitor, conversation=self.conv, recipient_email='v@example.test',
            idempotency_key='retention-test', consent_verified_at=timezone.now(),
            structured_report_json={'consultation_summary': {'purpose': 'secret'}},
            report_expires_at=timezone.now() - timedelta(minutes=1), status='accepted_by_provider')
        job.pdf_file.save('report.pdf', ContentFile(b'%PDF-1.4 secret'), save=True)
        path = job.pdf_file.path
        self.assertTrue(os.path.exists(path))
        self.assertEqual(cleanup_expired_consultation_reports(), 1)
        job.refresh_from_db()
        self.assertFalse(os.path.exists(path))
        self.assertEqual(job.structured_report_json, {})
        self.assertEqual(cleanup_expired_consultation_reports(), 0)

    # T10
    def test_t10_background_worker_cycle_runs_cleanup_and_policy_exposes_notice(self):
        policy = self.client.get('/api/v1/uploads/policy/').json()
        self.assertEqual(policy['retention_hours'], 120)
        self.assertIn('five days', policy['notice_text'])
        document = self.doc(expired=True)
        path, derived = document.file.path, document.derived_artifacts[0]
        keep = self.doc(expired=False, name='keep.txt')
        call_command('run_background_worker', '--once', stdout=open(os.devnull, 'w'))
        self.assert_physically_deleted(document, path, derived)
        keep.refresh_from_db()
        self.assertEqual(keep.status, 'active')
        self.assertTrue(os.path.exists(keep.file.path))
