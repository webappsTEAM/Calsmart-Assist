import json
from django.test import TestCase, Client
from django.contrib.auth.hashers import make_password
from apps.visitors.models import Visitor, VisitorIdentity
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.notifications.models import EmailNotification

class VisitorEmailOtpAuthTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.event = ExpoEvent.objects.create(
            name='PSG Alumni Expo 2026',
            slug='psg-alumni-expo-2026',
            is_active=True
        )
        self.day = ExpoEventDay.objects.create(
            event=self.event,
            day_number=1,
            theme='Smart Manufacturing & Industrial AI',
            is_current=True
        )

    def test_request_otp_with_email_for_registration(self):
        """Requesting OTP with email creates pending identity and dispatches email OTP."""
        response = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'test.engineer@kovaimfg.com', 'intent': 'register'}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertTrue(data['success'])
        self.assertIn('Verification code dispatched to test.engineer@kovaimfg.com', data['message'])

        # Verify identity was created with type 'email'
        identity = VisitorIdentity.objects.filter(
            identity_type='email',
            identity_value='test.engineer@kovaimfg.com'
        ).first()
        self.assertIsNotNone(identity)
        self.assertIsNotNone(identity.otp_code)
        self.assertFalse(identity.is_verified)

        # Verify EmailNotification was recorded
        notification = EmailNotification.objects.filter(
            recipient_email='test.engineer@kovaimfg.com',
            email_type='otp_verification'
        ).first()
        self.assertIsNotNone(notification)

    def test_verify_otp_and_register_without_mobile(self):
        """Visitor can register completely with only an email address and NO mobile number."""
        email = 'director@aerotextiles.in'

        # 1. Request OTP
        req_res = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': email, 'intent': 'register'}),
            content_type='application/json'
        )
        self.assertEqual(req_res.status_code, 200)

        identity = VisitorIdentity.objects.get(identity_value=email)
        # Set a known code for deterministic verification test
        raw_code = '554433'
        identity.otp_code = make_password(raw_code)
        identity.save(update_fields=['otp_code'])

        # 2. Verify OTP
        verify_res = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': email, 'otp': raw_code, 'intent': 'register'}),
            content_type='application/json'
        )
        self.assertEqual(verify_res.status_code, 200)
        verify_data = verify_res.json()
        self.assertTrue(verify_data['success'])

        # 3. Register visitor without mobile
        reg_payload = {
            'full_name': 'Karthik Subramanian',
            'company_name': 'Aero Textiles Ltd',
            'industry': 'Textiles & Garments',
            'designation': 'Managing Director',
            'email': email,
            'mobile': '',  # Blank mobile
            'consent_storage': True,
            'consent_email': True
        }
        reg_res = self.client.post(
            '/api/v1/visitors/register/',
            data=json.dumps(reg_payload),
            content_type='application/json'
        )
        self.assertEqual(reg_res.status_code, 201)
        reg_data = reg_res.json()
        self.assertTrue(reg_data['success'])
        self.assertEqual(reg_data['visitor']['full_name'], 'Karthik Subramanian')
        self.assertEqual(reg_data['visitor']['email'], email)
        self.assertEqual(reg_data['visitor']['mobile'], '')

        # Ensure conversation and session were established
        self.assertIn('conversation_id', reg_data)
        self.assertIn('session_token', reg_data['session'])

    def test_register_visitor_with_optional_mobile(self):
        """Visitor can optionally provide mobile number along with email."""
        email = 'plant.head@foundrycorp.com'
        mobile = '+91 94433 11223'

        # Pre-seed verified email identity
        visitor = Visitor.objects.create(
            full_name='Pending Registration',
            company_name='Pending',
            industry='Foundry & Steel Fabrication',
            designation='Visitor'
        )
        VisitorIdentity.objects.create(
            visitor=visitor,
            identity_type='email',
            identity_value=email,
            is_verified=True
        )

        reg_payload = {
            'full_name': 'Senthil Kumar',
            'company_name': 'Foundry Corp',
            'industry': 'Foundry & Steel Fabrication',
            'designation': 'General Manager',
            'email': email,
            'mobile': mobile,
            'consent_storage': True,
            'consent_email': True
        }
        reg_res = self.client.post(
            '/api/v1/visitors/register/',
            data=json.dumps(reg_payload),
            content_type='application/json'
        )
        self.assertEqual(reg_res.status_code, 201)
        reg_data = reg_res.json()
        self.assertEqual(reg_data['visitor']['full_name'], 'Senthil Kumar')
        self.assertEqual(reg_data['visitor']['email'], email)
        self.assertEqual(reg_data['visitor']['mobile'], '+919443311223')

        # Check that both identities exist and are verified
        visitor_obj = Visitor.objects.get(id=reg_data['visitor']['id'])
        self.assertTrue(visitor_obj.identities.filter(identity_type='email', is_verified=True).exists())
        self.assertTrue(visitor_obj.identities.filter(identity_type='mobile', is_verified=True).exists())

    def test_returning_visitor_email_auth_and_session_restore(self):
        """Returning visitors authenticate and resume 5-day continuity with email OTP."""
        email = 'returning.exec@valvecraft.com'
        visitor = Visitor.objects.create(
            full_name='Rajesh Varma',
            company_name='ValveCraft Industries',
            industry='Manufacturing',
            designation='VP Technology'
        )
        identity = VisitorIdentity.objects.create(
            visitor=visitor,
            identity_type='email',
            identity_value=email,
            is_verified=True
        )

        # 1. Request OTP for return visit
        req_res = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': email, 'intent': 'return_visit'}),
            content_type='application/json'
        )
        self.assertEqual(req_res.status_code, 200)

        # 2. Inject verified OTP
        identity.refresh_from_db()
        raw_code = '789123'
        identity.otp_code = make_password(raw_code)
        identity.save(update_fields=['otp_code'])

        # 3. Restore session
        restore_res = self.client.post(
            '/api/v1/sessions/restore/',
            data=json.dumps({'identifier': email, 'otp': raw_code}),
            content_type='application/json'
        )
        self.assertEqual(restore_res.status_code, 200)
        data = restore_res.json()
        self.assertTrue(data['success'])
        self.assertEqual(data['visitor']['full_name'], 'Rajesh Varma')
        self.assertIn('Rajesh Varma', data['greeting'])
