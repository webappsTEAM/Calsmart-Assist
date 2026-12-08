"""Cross-endpoint authorization matrix (security closure, targeted).

For every visitor-scoped resource: no credential and another visitor's
credential are refused, the owner is served. Every staff dashboard route
refuses anonymous and visitor credentials. No resource contents leak in
refusal bodies.
"""
import hashlib
from datetime import timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.conversations.models import Conversation, ConversationMessage
from apps.sessions_app.models import VisitorSession
from apps.staff.models import StaffAssignment, StaffSession
from apps.visitors.models import Visitor

SECRET = 'owner-private-requirement-7731'

DASHBOARD_ROUTES = [
    '/api/v1/dashboard/metrics/', '/api/v1/dashboard/visitors/', '/api/v1/dashboard/conversations/',
    '/api/v1/dashboard/leads/', '/api/v1/dashboard/api-limits/', '/api/v1/dashboard/api-logs/',
    '/api/v1/dashboard/emails/', '/api/v1/dashboard/email-templates/', '/api/v1/dashboard/notifications/',
    '/api/v1/dashboard/export-history/', '/api/v1/dashboard/system-diagnostics/',
    '/api/v1/dashboard/report-config/', '/api/v1/dashboard/transcript-jobs/', '/api/v1/admin/knowledge/',
    '/api/v1/dashboard/upload-retention/', '/api/v1/dashboard/uploads/', '/api/v1/dashboard/privacy-requests/',
    '/api/v1/staff/accounts/', '/api/v1/staff/auth/me/',
]


class AuthorizationMatrixTests(TestCase):
    def setUp(self):
        self.owner = Visitor.objects.create(full_name='Owner', company_name='Owner Co')
        self.owner_session = VisitorSession.objects.create(visitor=self.owner)
        self.conv = Conversation.objects.create(visitor=self.owner, session=self.owner_session)
        self.msg = ConversationMessage.objects.create(conversation=self.conv, role='assistant', content=SECRET)
        ConversationMessage.objects.create(conversation=self.conv, role='user', content=SECRET)
        self.other = Visitor.objects.create(full_name='Other', company_name='Other Co')
        self.other_session = VisitorSession.objects.create(visitor=self.other)

    def client_for(self, session=None, staff_token=None):
        client = APIClient()
        if session is not None:
            client.credentials(HTTP_X_SESSION_TOKEN=str(session.session_token))
        if staff_token:
            client.credentials(HTTP_AUTHORIZATION=f'Bearer {staff_token}')
        return client

    def visitor_routes(self):
        c = self.conv.id
        return [
            ('patch', f'/api/v1/conversations/{c}/', {'title': 'hijacked'}),
            ('get', f'/api/v1/conversations/{c}/messages/', None),
            ('post', f'/api/v1/conversations/{c}/messages/', {'content': 'hello'}),
            ('post', f'/api/v1/conversations/{c}/messages/{self.msg.id}/regenerate/', {}),
            ('get', f'/api/v1/conversations/{c}/queue/', None),
            ('post', f'/api/v1/conversations/{c}/complete/', {}),
            ('get', f'/api/v1/consultations/{c}/state/', None),
            ('get', f'/api/v1/uploads/conversations/{c}/documents/', None),
            ('post', f'/api/v1/uploads/sessions/create/', {'conversation_id': str(c)}),
            ('post', f'/api/v1/sessions/{self.owner_session.id}/end/', {}),
        ]

    def test_s01_visitor_resources_refuse_missing_and_foreign_credentials(self):
        for method, url, body in self.visitor_routes():
            for label, client in (('anonymous', self.client_for()), ('other visitor', self.client_for(self.other_session))):
                with self.subTest(url=url, caller=label):
                    response = getattr(client, method)(url, body, format='json') if body is not None else getattr(client, method)(url)
                    self.assertIn(response.status_code, (401, 403, 404), response.content[:200])
                    self.assertNotIn(SECRET.encode(), response.content)
        self.assertEqual(ConversationMessage.objects.filter(conversation=self.conv).count(), 2)
        self.conv.refresh_from_db()
        self.assertNotEqual(self.conv.title, 'hijacked')
        self.owner_session.refresh_from_db()
        self.assertTrue(self.owner_session.is_active)

    def test_s02_owner_is_served(self):
        client = self.client_for(self.owner_session)
        response = client.get(f'/api/v1/conversations/{self.conv.id}/messages/')
        self.assertEqual(response.status_code, 200)
        self.assertIn(SECRET.encode(), response.content)

    def test_s03_conversation_list_is_scoped_to_caller(self):
        response = self.client_for(self.other_session).get('/api/v1/conversations/')
        self.assertIn(response.status_code, (200, 401, 403))
        self.assertNotIn(str(self.conv.id).encode(), response.content)

    def test_s04_ended_session_token_is_no_longer_accepted(self):
        client = self.client_for(self.owner_session)
        self.assertEqual(client.post(f'/api/v1/sessions/{self.owner_session.id}/end/', {}, format='json').status_code, 200)
        response = client.get(f'/api/v1/conversations/{self.conv.id}/messages/')
        self.assertIn(response.status_code, (401, 403, 404))
        self.assertNotIn(SECRET.encode(), response.content)

    def test_s05_dashboard_refuses_anonymous_visitor_and_revoked_staff(self):
        user = User.objects.create_user(username='matrix_staff', password='Synthetic!Pass987')
        assignment = StaffAssignment.objects.create(user=user, role='admin', is_active=True)
        token = 'matrix-staff-token'
        staff_session = StaffSession.objects.create(staff_assignment=assignment, is_active=True,
                                                    token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                                    expires_at=timezone.now() + timedelta(hours=1))
        for url in DASHBOARD_ROUTES:
            for label, client in (('anonymous', self.client_for()), ('visitor', self.client_for(self.owner_session))):
                with self.subTest(url=url, caller=label):
                    self.assertIn(client.get(url).status_code, (401, 403))
        self.assertEqual(self.client_for(staff_token=token).get('/api/v1/staff/auth/me/').status_code, 200)
        staff_session.expires_at = timezone.now() - timedelta(seconds=1)
        staff_session.save(update_fields=['expires_at'])
        self.assertIn(self.client_for(staff_token=token).get('/api/v1/dashboard/metrics/').status_code, (401, 403))
        staff_session.expires_at = timezone.now() + timedelta(hours=1)
        staff_session.is_active = False
        staff_session.save(update_fields=['expires_at', 'is_active'])
        self.assertIn(self.client_for(staff_token=token).get('/api/v1/dashboard/metrics/').status_code, (401, 403))

    def test_s06_malformed_tokens_are_refused_without_server_error(self):
        for token in ('', 'not-a-uuid', "' OR 1=1 --", 'a' * 4096, str(self.other_session.session_token).upper()):
            with self.subTest(token=token[:20]):
                client = APIClient()
                client.credentials(HTTP_X_SESSION_TOKEN=token)
                response = client.get(f'/api/v1/conversations/{self.conv.id}/messages/')
                self.assertIn(response.status_code, (400, 401, 403, 404))
