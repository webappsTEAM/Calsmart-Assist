import json
from django.test import TestCase, Client
from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.hashers import check_password
from apps.products.models import Product
from apps.visitors.models import Visitor, VisitorIdentity
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.uploads.models import UploadedDocument
from apps.staff.auth_views import issue_staff_session_for_user
from apps.staff.models import StaffAssignment
from django.core.files.uploadedfile import SimpleUploadedFile

class CaldimSecurityAndCoreTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.event, _ = ExpoEvent.objects.get_or_create(
            slug='psg-alumni-expo-2026',
            defaults={'name': 'PSG Alumni Expo 2026', 'is_active': True}
        )
        self.day1, _ = ExpoEventDay.objects.get_or_create(
            event=self.event,
            day_number=1,
            defaults={'is_current': True, 'theme': 'Smart Manufacturing'}
        )
        self.product = Product.objects.create(
            name='CAL Logistics (WMS + TMS)',
            slug='cal-logistics',
            description='Warehouse and transportation platform with 3D digital twin',
            status='approved',
            industries=['Manufacturing', 'Logistics']
        )
        self.staff_user = User.objects.create_user(
            username='admin_tester',
            email='admin@caldim.local',
            password='StrongPassword!2026',
            is_staff=True,
            is_superuser=True,
        )
        StaffAssignment.objects.create(user=self.staff_user, role='admin')
        raw_staff_token, _ = issue_staff_session_for_user(self.staff_user)
        self.staff_header = {'HTTP_X_STAFF_TOKEN': raw_staff_token}

    def test_health_check(self):
        response = self.client.get('/api/v1/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['status'], 'healthy')

    def test_product_catalogue_public(self):
        response = self.client.get('/api/v1/products/')
        self.assertEqual(response.status_code, 200)
        self.assertTrue(len(response.json()) >= 1)

    def test_unauthorized_dashboard_access_rejected(self):
        """Anonymous access to staff dashboard endpoints must return 403 Forbidden."""
        response = self.client.get('/api/v1/dashboard/metrics/')
        self.assertEqual(response.status_code, 403)

        # Authorized staff with token succeeds
        auth_response = self.client.get('/api/v1/dashboard/metrics/', **self.staff_header)
        self.assertEqual(auth_response.status_code, 200)
        data = auth_response.json()
        self.assertIn('total_unique_visitors', data)

    def test_otp_hashing_and_no_mock_bypass(self):
        """OTP values must be cryptographically hashed in database, not returned in API, and no 123456 backdoor."""
        from django.test import override_settings

        # With SMS disabled in non-debug/production, mobile OTP must honestly refuse rather than fake dispatch
        disabled_res = self.client.post('/api/v1/auth/otp/request/', {
            'identifier': '+91 98421 11111',
            'intent': 'register'
        }, content_type='application/json')
        self.assertEqual(disabled_res.status_code, 400)
        self.assertEqual(disabled_res.json().get('code'), 'SMS_PROVIDER_UNCONFIGURED')

        # With explicit dev SMS console adapter enabled in DEBUG, verify cryptographic OTP hashing & no 123456 backdoor
        with override_settings(DEBUG=True, OTP_SMS_PROVIDER='console'):
            req_res = self.client.post('/api/v1/auth/otp/request/', {
                'identifier': '+91 98421 11111',
                'intent': 'register'
            }, content_type='application/json')
            self.assertEqual(req_res.status_code, 200)
            req_data = req_res.json()
            self.assertTrue(req_data['success'])
            self.assertNotIn('test_otp', req_data)

        # 2. Check DB storage is hashed
        ident = VisitorIdentity.objects.filter(identity_value='9842111111').first()
        if not ident:
            ident = VisitorIdentity.objects.filter(identity_value__contains='9842111111').first()
        self.assertIsNotNone(ident)
        self.assertIsNotNone(ident.otp_code)
        # Hashed OTP starts with algorithm identifier (e.g. pbkdf2_sha256$)
        self.assertTrue(ident.otp_code.startswith('pbkdf2_') or len(ident.otp_code) > 20)

        # 3. Verify mock 123456 backdoor is completely rejected
        fail_res = self.client.post('/api/v1/auth/otp/verify/', {
            'identifier': '+91 98421 11111',
            'otp': '123456',
            'intent': 'register'
        }, content_type='application/json')
        # Unless 123456 happened to be randomly generated (1 in 900,000), it must fail
        if not check_password('123456', ident.otp_code):
            self.assertEqual(fail_res.status_code, 400)
            self.assertIn('Invalid', fail_res.json()['error'])

    def test_returning_visitor_email_only_enforcement(self):
        """Returning visitors must use email address only; mobile-only queries are rejected."""
        # 1. Register a visitor first
        reg_payload = {
            'full_name': 'Anand K',
            'company_name': 'Kovai Auto Components',
            'industry': 'Automotive',
            'designation': 'Plant Head',
            'mobile': '+91 94432 12345',
            'email': 'anand@kovaiauto.com',
            'consent_storage': True,
            'consent_email': True
        }
        reg_resp = self.client.post('/api/v1/visitors/register/', data=reg_payload, content_type='application/json')
        self.assertEqual(reg_resp.status_code, 201)

        # 2. Attempt returning visitor request with phone number -> rejected
        phone_req = self.client.post('/api/v1/auth/otp/request/', {
            'identifier': '+91 94432 12345',
            'intent': 'return_visit'
        }, content_type='application/json')
        self.assertEqual(phone_req.status_code, 400)
        self.assertIn('email', phone_req.json()['error'].lower())

        # 3. Attempt with registered email -> accepted
        email_req = self.client.post('/api/v1/auth/otp/request/', {
            'identifier': 'anand@kovaiauto.com',
            'intent': 'return_visit'
        }, content_type='application/json')
        self.assertEqual(email_req.status_code, 200)

        # 4. Check DB for hashed OTP
        email_ident = VisitorIdentity.objects.get(identity_type='email', identity_value='anand@kovaiauto.com')
        self.assertIsNotNone(email_ident.otp_code)
        self.assertTrue(check_password('999999', email_ident.otp_code) is False)

    def test_visitor_data_isolation(self):
        """Visitor A cannot view, modify, or delete Visitor B's conversations."""
        # Create Visitor A and session
        visitor_a = Visitor.objects.create(full_name='Visitor A', company_name='Alpha Corp', industry='Logistics')
        session_a = VisitorSession.objects.create(visitor=visitor_a, expo_event=self.event, expo_day=self.day1)
        conv_a = Conversation.objects.create(visitor=visitor_a, session=session_a, title="Alpha Operations")
        msg_a = ConversationMessage.objects.create(conversation=conv_a, role='user', content='Confidential alpha message')

        # Create Visitor B and session
        visitor_b = Visitor.objects.create(full_name='Visitor B', company_name='Beta Corp', industry='Manufacturing')
        session_b = VisitorSession.objects.create(visitor=visitor_b, expo_event=self.event, expo_day=self.day1)

        # 1. Unauthenticated request to conversation list -> rejected (401)
        unauth_list = self.client.get('/api/v1/conversations/')
        self.assertEqual(unauth_list.status_code, 401)

        # 2. Visitor B lists conversations -> only sees B's conversations, NOT A's
        b_list = self.client.get('/api/v1/conversations/', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_list.status_code, 200)
        results = b_list.json()['results']
        conv_ids = [c['id'] for c in results]
        self.assertNotIn(str(conv_a.id), conv_ids)

        # 3. Visitor B attempts to read Visitor A's messages -> 403 Forbidden
        b_read = self.client.get(f'/api/v1/conversations/{conv_a.id}/messages/', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_read.status_code, 403)

        # 4. Visitor B attempts to rename Visitor A's conversation -> 403 Forbidden
        b_rename = self.client.patch(f'/api/v1/conversations/{conv_a.id}/', data={'title': 'Hacked Title'}, content_type='application/json', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_rename.status_code, 403)
        conv_a.refresh_from_db()
        self.assertEqual(conv_a.title, 'Alpha Operations')

        # 5. Visitor B attempts to delete Visitor A's conversation -> 403 Forbidden
        b_delete = self.client.delete(f'/api/v1/conversations/{conv_a.id}/', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_delete.status_code, 403)
        self.assertTrue(Conversation.objects.filter(id=conv_a.id).exists())

    def test_document_idor_protection(self):
        """Visitor B cannot download or delete Visitor A's uploaded documents."""
        visitor_a = Visitor.objects.create(full_name='Visitor A', company_name='Alpha Corp')
        session_a = VisitorSession.objects.create(visitor=visitor_a, expo_event=self.event, expo_day=self.day1)
        conv_a = Conversation.objects.create(visitor=visitor_a, session=session_a)

        doc_a = UploadedDocument.objects.create(
            visitor=visitor_a,
            conversation=conv_a,
            original_filename='alpha_financials.csv',
            file=SimpleUploadedFile("alpha_financials.csv", b"Revenue,Profit\n100,20\n", content_type="text/csv"),
            file_type='text/csv',
            file_extension='.csv',
            file_size=25,
            checksum='chk-alpha-123'
        )

        visitor_b = Visitor.objects.create(full_name='Visitor B', company_name='Beta Corp')
        session_b = VisitorSession.objects.create(visitor=visitor_b, expo_event=self.event, expo_day=self.day1)

        # 1. Unauthenticated download -> 403 Forbidden
        unauth_dl = self.client.get(f'/api/v1/uploads/documents/{doc_a.id}/download/')
        self.assertEqual(unauth_dl.status_code, 403)

        # 2. Visitor B download attempt -> 403 Forbidden
        b_dl = self.client.get(f'/api/v1/uploads/documents/{doc_a.id}/download/', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_dl.status_code, 403)

        # 3. Visitor B delete attempt -> 403 Forbidden
        b_del = self.client.delete(f'/api/v1/uploads/documents/{doc_a.id}/', HTTP_X_SESSION_TOKEN=str(session_b.session_token))
        self.assertEqual(b_del.status_code, 403)
        self.assertTrue(UploadedDocument.objects.filter(id=doc_a.id).exists())

        # 4. Owner Visitor A can download
        a_dl = self.client.get(f'/api/v1/uploads/documents/{doc_a.id}/download/', HTTP_X_SESSION_TOKEN=str(session_a.session_token))
        self.assertEqual(a_dl.status_code, 200)
