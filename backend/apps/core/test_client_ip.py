"""Spoofed X-Forwarded-For entries must not change rate-limit keys (SEC-PROXY)."""
from django.core.cache import cache
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient

from apps.core.client_ip import client_ip


class ClientIpResolutionTests(SimpleTestCase):
    def req(self, xff=None, remote='10.0.0.5'):
        meta = {'REMOTE_ADDR': remote}
        if xff is not None:
            meta['HTTP_X_FORWARDED_FOR'] = xff
        return RequestFactory().get('/', **meta)

    @override_settings(TRUSTED_PROXY_COUNT=0)
    def test_p01_no_trusted_proxy_ignores_forwarded_header(self):
        self.assertEqual(client_ip(self.req('1.2.3.4')), '10.0.0.5')

    @override_settings(TRUSTED_PROXY_COUNT=1)
    def test_p02_one_trusted_proxy_uses_the_hop_it_appended(self):
        self.assertEqual(client_ip(self.req('203.0.113.9')), '203.0.113.9')
        self.assertEqual(client_ip(self.req('6.6.6.6, 203.0.113.9')), '203.0.113.9')  # spoofed left entry ignored
        self.assertEqual(client_ip(self.req()), '10.0.0.5')

    @override_settings(TRUSTED_PROXY_COUNT=2)
    def test_p03_short_chain_falls_back_to_peer(self):
        self.assertEqual(client_ip(self.req('203.0.113.9')), '10.0.0.5')


@override_settings(TRUSTED_PROXY_COUNT=1, OTP_IP_RATE_LIMIT=2)
class SpoofedForwardedForRateLimitTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_p04_rotating_spoofed_left_entries_still_hit_the_otp_ip_limit(self):
        client = APIClient()
        codes = [client.post('/api/v1/auth/otp/request/', {'identifier': f'user{i}@example.test'}, format='json',
                             HTTP_X_FORWARDED_FOR=f'198.51.100.{i}, 203.0.113.9').status_code for i in range(4)]
        self.assertEqual(codes[-1], 429)


@override_settings(TRUSTED_PROXY_COUNT=0, STAFF_LOGIN_MAX_FAILURES=3)
class StaffLoginThrottleTests(TestCase):
    def setUp(self):
        cache.clear()
        from apps.core.test_handover_gates import _make_staff
        _make_staff('throttle_admin', 'admin', password='Correct-Pass!234')
        self.url = '/api/v1/staff/auth/login/'

    def login(self, password, username='throttle_admin', ip='10.0.0.7'):
        return APIClient().post(self.url, {'username': username, 'password': password}, format='json',
                                REMOTE_ADDR=ip).status_code

    def test_p05_repeated_failures_lock_the_account_and_address_even_for_the_right_password(self):
        self.assertEqual([self.login('wrong') for _ in range(3)], [401, 401, 401])
        self.assertEqual(self.login('Correct-Pass!234'), 429)               # account locked for the window
        self.assertEqual(self.login('Correct-Pass!234', ip='10.0.0.8'), 429)  # from any address
        self.assertEqual(self.login('x', username='someone_else'), 429)     # this address is locked too

    def test_p06_success_before_the_limit_resets_the_account_counter(self):
        self.assertEqual([self.login('wrong') for _ in range(2)], [401, 401])
        self.assertEqual(self.login('Correct-Pass!234', ip='10.0.0.9'), 200)
        self.assertEqual(self.login('wrong', ip='10.0.0.9'), 401)
