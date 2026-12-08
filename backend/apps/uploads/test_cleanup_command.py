from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from apps.conversations.models import Conversation
from apps.sessions_app.models import VisitorSession
from apps.uploads.models import UploadedDocument
from apps.visitors.models import Visitor


class CleanupCommandDryRunTests(TestCase):
    """The operations runbook documents `cleanup_expired_documents --dry-run`."""

    def test_dry_run_reports_without_deleting(self):
        visitor = Visitor.objects.create(full_name='Retention', company_name='Example')
        conversation = Conversation.objects.create(visitor=visitor, session=VisitorSession.objects.create(visitor=visitor))
        doc = UploadedDocument.objects.create(
            visitor=visitor, conversation=conversation, original_filename='old.pdf', file='old.pdf',
            file_type='application/pdf', file_extension='.pdf', file_size=1, checksum='dry-run',
            validation_status='valid', processing_status='ready', expires_at=timezone.now() - timedelta(hours=1))
        out = StringIO()
        call_command('cleanup_expired_documents', '--dry-run', stdout=out)
        self.assertIn('1 expired document(s) eligible', out.getvalue())
        doc.refresh_from_db()
        self.assertEqual(doc.status, 'active')
