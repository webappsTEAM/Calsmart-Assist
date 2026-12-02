import json
import re
from datetime import date, datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth.models import User
from django.contrib.auth.hashers import make_password
from django.core import mail
from django.core.cache import cache
from django.test import Client, TestCase, override_settings
from django.urls import resolve

from apps.conversations.models import Conversation, ConversationMessage
from apps.expo.models import (
    ExpoEvent,
    ExpoEventDay,
    VisitorAccessConfiguration,
    VisitorRegistration,
)
from apps.sessions_app.models import VisitorSession
from apps.staff.auth_views import issue_staff_session_for_user
from apps.staff.models import StaffAssignment
from apps.visitors.models import Visitor, VisitorIdentity


class RegisteredOtpAuthenticationTests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = Client()
        self.admin_user = User.objects.create_user(
            username='expo_admin',
            email='expo.admin@caldim.local',
            password='StrongPassword!2026',
            is_staff=True,
            is_superuser=True,
        )
        StaffAssignment.objects.create(user=self.admin_user, role='admin')
        staff_token, _ = issue_staff_session_for_user(self.admin_user)
        self.staff_headers = {
            'HTTP_X_STAFF_TOKEN': staff_token
        }
        self.event = ExpoEvent.objects.create(
            name='Test Industrial Expo',
            slug='test-industrial-expo',
            timezone='Asia/Kolkata',
            start_date=date.today(),
            end_date=date.today() + timedelta(days=2),
            is_active=True,
        )
        self.day1 = ExpoEventDay.objects.create(
            event=self.event,
            day_number=1,
            date=date.today() + timedelta(days=1),
            theme='Smart Manufacturing',
            is_current=True,
        )
        self.day2 = ExpoEventDay.objects.create(
            event=self.event,
            day_number=2,
            date=date.today() + timedelta(days=2),
            theme='Supply Chain Twins',
            is_current=False,
        )
        self.cfg = VisitorAccessConfiguration.objects.create(
            event=self.event,
            registration_mode='registered',
            require_otp_verification=True,
        )

    def tearDown(self):
        cache.clear()

    def _latest_otp_from_mail_or_payload(self, payload: dict) -> str:
        if payload.get('dev_otp'):
            return payload['dev_otp']
        self.assertGreater(len(mail.outbox), 0, 'Expected an OTP email in mail.outbox')
        match = re.search(r'(\d{6})', mail.outbox[-1].body)
        self.assertIsNotNone(match, f'Could not find 6-digit OTP in email body: {mail.outbox[-1].body}')
        return match.group(1)

    def test_slots_endpoints_are_removed(self):
        match1 = resolve('/api/v1/expo/slots/')
        match2 = resolve('/api/v1/dashboard/expo-slots/')
        self.assertEqual(match1.func.__name__, 'serve_spa')
        self.assertEqual(match2.func.__name__, 'serve_spa')

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_new_visitor_email_otp_then_profile_then_consultation_no_slots(self):
        # 1. Access mode returns registered + mandatory OTP
        mode_res = self.client.get('/api/v1/expo/access-mode/')
        self.assertEqual(mode_res.status_code, 200)
        self.assertEqual(mode_res.json()['registration_mode'], 'registered')
        self.assertTrue(mode_res.json()['require_otp_verification'])

        # 2. Protected endpoints require OTP verification first
        unauth_days = self.client.get('/api/v1/expo/days/')
        self.assertEqual(unauth_days.status_code, 401)
        unauth_prof = self.client.post(
            '/api/v1/expo/profile/complete/',
            data=json.dumps({'full_name': 'Sneaker'}),
            content_type='application/json',
        )
        self.assertEqual(unauth_prof.status_code, 401)
        unauth_reg = self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({'entry_channel': 'kiosk'}),
            content_type='application/json',
        )
        self.assertEqual(unauth_reg.status_code, 401)

        # 3. Step 1: Request Email OTP
        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'New.Visitor@Factory.com', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(otp_req.status_code, 200)
        otp_payload = otp_req.json()
        self.assertTrue(otp_payload['success'])
        self.assertFalse(otp_payload['is_registered'])
        dev_otp = self._latest_otp_from_mail_or_payload(otp_payload)
        self.assertEqual(len(dev_otp), 6)

        # Stored OTP must be hashed, never plaintext
        ident = VisitorIdentity.objects.get(identity_value='new.visitor@factory.com')
        self.assertNotEqual(ident.otp_code, dev_otp)

        # 4. Step 2: Verify OTP
        ver_res = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'new.visitor@factory.com', 'otp': dev_otp, 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(ver_res.status_code, 200)
        ver_data = ver_res.json()
        self.assertTrue(ver_data['success'])
        self.assertFalse(ver_data['is_existing_visitor'])
        self.assertTrue(ver_data['requires_registration'])
        token = ver_data['session']['session_token']

        # 5. Step 3: Complete dynamic visitor details
        prof_res = self.client.post(
            '/api/v1/expo/profile/complete/',
            data=json.dumps({
                'full_name': 'Priya Dharshini',
                'company_name': 'Coimbatore Precision Works',
                'industry': 'Manufacturing',
                'designation': 'VP Operations',
                'mobile': '+91 98422 11122',
                'business_interest': 'Shop floor scheduling & quality automation',
                'consent_storage': True,
                'consent_email': True,
            }),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=token,
        )
        self.assertEqual(prof_res.status_code, 200)
        self.assertEqual(prof_res.json()['visitor']['full_name'], 'Priya Dharshini')

        # 6. Step 4: Confirm registration directly (no time slot needed)
        reg_res = self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({'entry_channel': 'kiosk'}),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=token,
        )
        self.assertEqual(reg_res.status_code, 201)
        reg_data = reg_res.json()
        self.assertEqual(reg_data['registration']['registration_mode'], 'registered')
        self.assertEqual(reg_data['visitor']['email'], 'new.visitor@factory.com')
        self.assertIn('conversation_id', reg_data)
        self.assertIn('Priya Dharshini', reg_data['greeting'])
        self.assertEqual(VisitorRegistration.objects.filter(status='confirmed').count(), 1)

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_existing_visitor_email_otp_skips_registration_preserves_continuity(self):
        visitor = Visitor.objects.create(
            full_name='Karthik Subramanian',
            company_name='Kovai Foundries Pvt Ltd',
            industry='Foundry & Steel Fabrication',
            designation='Plant Head',
            visitor_mode='registered',
            visitor_category='business_prospect',
            email_verification_status='VERIFIED',
        )
        VisitorIdentity.objects.create(
            visitor=visitor,
            identity_type='email',
            identity_value='karthik@kovaifoundries.in',
            is_verified=True,
            validation_status='VERIFIED',
        )
        prior_conv = Conversation.objects.create(
            visitor=visitor,
            title='Predictive Maintenance Scoping',
            topic_summary='Furnace IoT & Predictive Quality',
        )
        ConversationMessage.objects.create(
            conversation=prior_conv,
            role='user',
            content='We need predictive telemetry for our induction furnaces.',
        )

        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'karthik@kovaifoundries.in', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(otp_req.status_code, 200)
        self.assertTrue(otp_req.json()['is_registered'])
        pin = self._latest_otp_from_mail_or_payload(otp_req.json())

        ver_res = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'karthik@kovaifoundries.in', 'otp': pin, 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(ver_res.status_code, 200)
        ver_data = ver_res.json()
        self.assertTrue(ver_data['is_existing_visitor'])
        self.assertFalse(ver_data['requires_registration'])
        self.assertEqual(ver_data['active_conversation_id'], str(prior_conv.id))
        token = ver_data['session']['session_token']

        # Existing visitor confirms directly without re-submitting details
        confirm_res = self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({'entry_channel': 'kiosk'}),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=token,
        )
        self.assertEqual(confirm_res.status_code, 201)
        c_data = confirm_res.json()
        self.assertTrue(c_data['is_returning'])
        self.assertEqual(c_data['visitor']['id'], str(visitor.id))
        self.assertEqual(c_data['conversation_id'], str(prior_conv.id))
        self.assertIn('Furnace IoT & Predictive Quality', c_data['greeting'])
        self.assertEqual(Visitor.objects.filter(identities__identity_value='karthik@kovaifoundries.in').count(), 1)

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0, OTP_MAX_ATTEMPTS=3)
    def test_invalid_otp_replay_and_expired_otp_resend(self):
        req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'security@test.com', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        pin = self._latest_otp_from_mail_or_payload(req.json())

        # Wrong attempts up to limit
        for _ in range(3):
            bad = self.client.post(
                '/api/v1/auth/otp/verify/',
                data=json.dumps({'identifier': 'security@test.com', 'otp': '000000', 'intent': 'registered_auth'}),
                content_type='application/json',
            )
            self.assertEqual(bad.status_code, 400)

        # Now even valid OTP fails because max attempts exceeded
        locked = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'security@test.com', 'otp': pin, 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(locked.status_code, 400)

        # Expired OTP rejected -> resend -> verify -> replay rejected
        ident = VisitorIdentity.objects.get(identity_value='security@test.com')
        ident.otp_code = make_password('123456')
        ident.otp_attempts = 0
        ident.otp_expires_at = datetime.now(dt_timezone.utc) - timedelta(minutes=2)
        ident.save()

        exp_res = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'security@test.com', 'otp': '123456', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(exp_res.status_code, 400)

        resend = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'security@test.com', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        new_pin = self._latest_otp_from_mail_or_payload(resend.json())
        ok = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'security@test.com', 'otp': new_pin, 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(ok.status_code, 200)

        # Replay of same OTP fails
        replay = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'security@test.com', 'otp': new_pin, 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        self.assertEqual(replay.status_code, 400)

    def test_registered_mode_blocks_anonymous_and_forces_mandatory_otp(self):
        anon_res = self.client.post(
            '/api/v1/sessions/anonymous/',
            data=json.dumps({}),
            content_type='application/json',
        )
        self.assertEqual(anon_res.status_code, 403)
        self.assertEqual(anon_res.json()['code'], 'REGISTRATION_REQUIRED')

        patch_res = self.client.patch(
            '/api/v1/dashboard/expo-access-config/',
            data=json.dumps({'registration_mode': 'registered', 'require_otp_verification': False}),
            content_type='application/json',
            **self.staff_headers,
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertTrue(patch_res.json()['config']['require_otp_verification'])

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_walkin_mode_independent_and_preserves_history(self):
        # Create a registered visitor history first
        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'history@expo.com', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        ver = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'history@expo.com', 'otp': self._latest_otp_from_mail_or_payload(otp_req.json()), 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        tok = ver.json()['session']['session_token']
        self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({
                'full_name': 'Suresh Kumar',
                'company_name': 'Alpha Textiles',
                'industry': 'Textiles & Garments',
                'entry_channel': 'kiosk',
            }),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=tok,
        )
        self.assertEqual(VisitorRegistration.objects.count(), 1)

        # Switch to Walk-in mode via Command Center
        sw = self.client.patch(
            '/api/v1/dashboard/expo-access-config/',
            data=json.dumps({'registration_mode': 'walk_in'}),
            content_type='application/json',
            **self.staff_headers,
        )
        self.assertEqual(sw.status_code, 200)
        self.assertEqual(VisitorRegistration.objects.count(), 1)

        # Direct walk-in consultation works without OTP or registration gate
        anon = self.client.post(
            '/api/v1/sessions/anonymous/',
            data=json.dumps({}),
            content_type='application/json',
        )
        self.assertEqual(anon.status_code, 201)
        self.assertEqual(anon.json()['session']['access_mode'], 'walk_in')

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_qr_mobile_entry_registered_and_walkin_synced_to_kiosk(self):
        qr_res = self.client.post(
            '/api/v1/expo/qr-entry/create/',
            data=json.dumps({'event_slug': self.event.slug}),
            content_type='application/json',
        )
        self.assertEqual(qr_res.status_code, 201)
        channel_token = qr_res.json()['channel_token']

        conn_res = self.client.post(f'/api/v1/expo/qr-entry/{channel_token}/connect/', data='{}', content_type='application/json')
        self.assertEqual(conn_res.status_code, 200)

        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'mobile@qruser.in', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        ver = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'mobile@qruser.in', 'otp': self._latest_otp_from_mail_or_payload(otp_req.json()), 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        tok = ver.json()['session']['session_token']

        reg_res = self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({
                'full_name': 'Divya Bharathi',
                'company_name': 'Precision Gear Co',
                'industry': 'Automotive & Tier-1/2',
                'entry_channel': 'qr_mobile',
                'qr_channel_token': channel_token,
            }),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=tok,
        )
        self.assertEqual(reg_res.status_code, 201)

        status_res = self.client.get(f'/api/v1/expo/qr-entry/{channel_token}/status/')
        self.assertEqual(status_res.status_code, 200)
        st_data = status_res.json()
        self.assertEqual(st_data['status'], 'completed')
        self.assertEqual(st_data['visitor']['full_name'], 'Divya Bharathi')
        self.assertIsNotNone(st_data['conversation_id'])

        # Switch to walk-in and test mobile QR walk-in
        self.client.patch(
            '/api/v1/dashboard/expo-access-config/',
            data=json.dumps({'registration_mode': 'walk_in'}),
            content_type='application/json',
            **self.staff_headers,
        )
        qr_walk = self.client.post(
            '/api/v1/expo/qr-entry/create/',
            data=json.dumps({'event_slug': self.event.slug}),
            content_type='application/json',
        )
        wtok = qr_walk.json()['channel_token']
        walk_complete = self.client.post(
            f'/api/v1/expo/qr-entry/{wtok}/complete-walkin/',
            data='{}',
            content_type='application/json',
        )
        self.assertEqual(walk_complete.status_code, 201)
        wstatus = self.client.get(f'/api/v1/expo/qr-entry/{wtok}/status/')
        self.assertEqual(wstatus.json()['status'], 'completed')
        self.assertEqual(wstatus.json()['session']['access_mode'], 'walk_in')

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_dynamic_multi_day_and_custom_fields_validation(self):
        # Add Day 3 dynamically
        d3 = self.client.post(
            '/api/v1/dashboard/expo-days/',
            data=json.dumps({'day_number': 3, 'date': (date.today() + timedelta(days=3)).isoformat(), 'theme': 'AI Supply Chain'}),
            content_type='application/json',
            **self.staff_headers,
        )
        self.assertEqual(d3.status_code, 201)
        self.assertEqual(d3.json()['day']['day_number'], 3)

        # Configure dynamic fields: make company_name optional, disable industry, add mandatory custom field plant_location
        f_update = self.client.patch(
            '/api/v1/dashboard/expo-fields/',
            data=json.dumps({
                'fields': [
                    {'field_key': 'full_name', 'label': 'Full Name', 'field_type': 'text', 'is_enabled': True, 'is_required': True, 'is_system': True, 'display_order': 1},
                    {'field_key': 'email', 'label': 'Email', 'field_type': 'email', 'is_enabled': True, 'is_required': True, 'is_system': True, 'display_order': 2},
                    {'field_key': 'company_name', 'label': 'Company', 'field_type': 'text', 'is_enabled': True, 'is_required': False, 'is_system': True, 'display_order': 3},
                    {'field_key': 'industry', 'label': 'Industry', 'field_type': 'select', 'is_enabled': False, 'is_required': False, 'is_system': True, 'display_order': 4},
                    {'field_key': 'plant_location', 'label': 'Plant Location', 'field_type': 'text', 'is_enabled': True, 'is_required': True, 'is_system': False, 'display_order': 5},
                ]
            }),
            content_type='application/json',
            **self.staff_headers,
        )
        self.assertEqual(f_update.status_code, 200)

        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'custom@fieldtest.com', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        ver = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'custom@fieldtest.com', 'otp': self._latest_otp_from_mail_or_payload(otp_req.json()), 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        tok = ver.json()['session']['session_token']

        # Missing required custom field -> 400
        bad_prof = self.client.post(
            '/api/v1/expo/profile/complete/',
            data=json.dumps({'full_name': 'Anand Raj'}),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=tok,
        )
        self.assertEqual(bad_prof.status_code, 400)

        # Providing required custom field without optional company_name -> 200
        good_prof = self.client.post(
            '/api/v1/expo/profile/complete/',
            data=json.dumps({'full_name': 'Anand Raj', 'plant_location': 'Hosur Unit II'}),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=tok,
        )
        self.assertEqual(good_prof.status_code, 200)
        self.assertEqual(good_prof.json()['field_values']['plant_location'], 'Hosur Unit II')

    @override_settings(DEBUG=True, OTP_RESEND_COOLDOWN_SECONDS=0)
    def test_registration_analytics_and_cancellation(self):
        otp_req = self.client.post(
            '/api/v1/auth/otp/request/',
            data=json.dumps({'identifier': 'analytics@expo.org', 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        ver = self.client.post(
            '/api/v1/auth/otp/verify/',
            data=json.dumps({'identifier': 'analytics@expo.org', 'otp': self._latest_otp_from_mail_or_payload(otp_req.json()), 'intent': 'registered_auth'}),
            content_type='application/json',
        )
        tok = ver.json()['session']['session_token']
        reg_res = self.client.post(
            '/api/v1/expo/registrations/',
            data=json.dumps({
                'full_name': 'Meenakshi Sundaram',
                'company_name': 'Madurai Spinning Mills',
                'industry': 'Textiles & Garments',
            }),
            content_type='application/json',
            HTTP_X_SESSION_TOKEN=tok,
        )
        reg_id = reg_res.json()['registration']['id']

        analytics_before = self.client.get('/api/v1/dashboard/registrations/analytics/', **self.staff_headers).json()
        self.assertEqual(analytics_before['total_active_registrations'], 1)
        self.assertEqual(analytics_before['cancelled_registrations'], 0)
        self.assertNotIn('per_slot', analytics_before)

        cancel_res = self.client.post(
            f'/api/v1/dashboard/registrations/{reg_id}/cancel/',
            data=json.dumps({'reason': 'Schedule change'}),
            content_type='application/json',
            **self.staff_headers,
        )
        self.assertEqual(cancel_res.status_code, 200)
        self.assertEqual(cancel_res.json()['registration']['status'], 'cancelled')

        analytics_after = self.client.get('/api/v1/dashboard/registrations/analytics/', **self.staff_headers).json()
        self.assertEqual(analytics_after['total_active_registrations'], 0)
        self.assertEqual(analytics_after['cancelled_registrations'], 1)
