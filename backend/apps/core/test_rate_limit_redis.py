"""B1 — shared, atomic rate limiting on an isolated loopback Redis.

Set CALSMART_TEST_REDIS_URL to an isolated Redis on a loopback address, for
example ``redis://127.0.0.1:56379/15``. Non-loopback URLs are refused, so a
production Redis can never be used. Every test uses its own key prefix and
deletes only its own keys.
"""
import ipaddress
import os
import subprocess
import sys
import textwrap
import threading
import time
import uuid
from pathlib import Path
from urllib.parse import urlparse

from django.core.cache import cache
from django.test import TestCase, TransactionTestCase, override_settings
from rest_framework.test import APIClient

from apps.core import rate_limit

REDIS_URL = os.environ.get('CALSMART_TEST_REDIS_URL', '')
BACKEND_DIR = Path(__file__).resolve().parents[2]


def _loopback(url):
    try:
        return ipaddress.ip_address(urlparse(url).hostname).is_loopback
    except (TypeError, ValueError):
        return urlparse(url).hostname == 'localhost'


SKIP_REASON = 'Set CALSMART_TEST_REDIS_URL to an isolated loopback Redis to run the B1 integration tests'
ENABLED = bool(REDIS_URL) and _loopback(REDIS_URL)


def _subprocess_env(**extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('GEMINI', 'GROQ', 'EMAIL_HOST'))}
    env.update({'DJANGO_SETTINGS_MODULE': 'config.settings', 'PYTHONPATH': str(BACKEND_DIR)})
    env.update(extra)
    return env


class RedisIsolationMixin:
    def setUp(self):
        super().setUp()
        if not ENABLED:
            self.skipTest(SKIP_REASON)
        import redis
        self.redis = redis.Redis.from_url(REDIS_URL)
        self.prefix = f'calsmart-test:{uuid.uuid4().hex}'
        self._settings = override_settings(RATE_LIMIT_BACKEND='redis', RATE_LIMIT_REDIS_URL=REDIS_URL,
                                           RATE_LIMIT_KEY_PREFIX=self.prefix)
        self._settings.enable()
        cache.clear()

    def tearDown(self):
        if ENABLED:
            self._settings.disable()
            keys = list(self.redis.scan_iter(match=f'{self.prefix}:*'))
            if keys:
                self.redis.delete(*keys)
        super().tearDown()

    def run_workers(self, script, workers, **env):
        """Start independent Python processes (separate interpreters, connections) at the same moment."""
        start_at = time.time() + 6.0
        env = _subprocess_env(RATE_LIMIT_BACKEND='redis', RATE_LIMIT_REDIS_URL=REDIS_URL,
                              RATE_LIMIT_KEY_PREFIX=self.prefix, B1_START_AT=str(start_at), **env)
        procs = [subprocess.Popen([sys.executable, '-c', textwrap.dedent(script)], cwd=BACKEND_DIR, env=env,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                 for _ in range(workers)]
        outputs = []
        for proc in procs:
            out, err = proc.communicate(timeout=120)
            self.assertEqual(proc.returncode, 0, err[-2000:])
            outputs.append(out.strip().splitlines()[-1])
        return outputs


_WORKER_CONSUME = '''
import os, time, threading, django
django.setup()
from apps.core import rate_limit
key = rate_limit.key('b1', 'shared-counter')
time.sleep(max(0, float(os.environ['B1_START_AT']) - time.time()))
allowed = 0
lock = threading.Lock()
def hit():
    global allowed
    for _ in range(10):
        if rate_limit.consume((key,), 25, 60).allowed:
            with lock:
                allowed += 1
threads = [threading.Thread(target=hit) for _ in range(4)]
[t.start() for t in threads]; [t.join() for t in threads]
print(allowed)
'''


class B1SharedCounterTests(RedisIsolationMixin, TestCase):
    def test_b1_t02_t03_independent_processes_share_one_counter_and_cannot_overshoot(self):
        # 4 processes x 4 threads x 10 attempts = 160 concurrent attempts against a limit of 25.
        counts = [int(x) for x in self.run_workers(_WORKER_CONSUME, workers=4)]
        # Process-local counters would admit 25 per process (100 in total).
        self.assertEqual(sum(counts), 25, counts)
        key = rate_limit.key('b1', 'shared-counter')
        self.assertEqual(int(self.redis.get(key)), 25)
        self.assertGreater(self.redis.pttl(key), 0)

    def test_b1_t03_in_process_threads_cannot_overshoot(self):
        key = rate_limit.key('b1', 'threads')
        results = []
        lock = threading.Lock()

        def hit():
            decision = rate_limit.consume((key,), 7, 60)
            with lock:
                results.append(decision.allowed)
        threads = [threading.Thread(target=hit) for _ in range(40)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count(True), 7)

    def test_b1_t08_window_expiry_and_ttl_repair(self):
        key = rate_limit.key('b1', 'expiry')
        self.assertTrue(rate_limit.consume((key,), 2, 1).allowed)
        self.assertTrue(rate_limit.consume((key,), 2, 1).allowed)
        refused = rate_limit.consume((key,), 2, 1)
        self.assertFalse(refused.allowed)
        self.assertEqual(refused.retry_after_seconds, 1)
        self.assertEqual(int(self.redis.get(key)), 2)  # refused requests are not counted
        time.sleep(1.3)
        self.assertTrue(rate_limit.consume((key,), 2, 1).allowed)
        # A counter that somehow lost its TTL is repaired instead of locking forever.
        stuck = rate_limit.key('b1', 'no-ttl')
        self.redis.set(stuck, 5)
        self.assertFalse(rate_limit.consume((stuck,), 5, 30).allowed)
        self.assertGreater(self.redis.pttl(stuck), 0)

    def test_b1_t08_multi_key_consume_is_all_or_nothing_and_refund_never_goes_negative(self):
        a, b = rate_limit.key('b1', 'a'), rate_limit.key('b1', 'b')
        self.redis.set(b, 3, px=60000)
        self.assertFalse(rate_limit.consume((a, b), 3, 60).allowed)
        self.assertIsNone(self.redis.get(a))  # the allowed key was not incremented
        rate_limit.refund((a,))
        self.assertIsNone(self.redis.get(a))
        rate_limit.refund((b,))
        self.assertEqual(int(self.redis.get(b)), 2)

    def test_b1_keys_do_not_store_identifiers_in_clear_text(self):
        rate_limit.consume((rate_limit.key('staff_login:account', 'Alice@Example.test'),), 5, 60)
        stored = [k.decode() for k in self.redis.scan_iter(match=f'{self.prefix}:*')]
        self.assertEqual(len(stored), 1)
        self.assertNotIn('alice', stored[0].lower())
        self.assertEqual(stored[0], rate_limit.key('staff_login:account', 'alice@example.test'))


@override_settings(TRUSTED_PROXY_COUNT=1, STAFF_LOGIN_MAX_FAILURES=3, OTP_IP_RATE_LIMIT=2,
                   ANONYMOUS_SESSION_RATE_LIMIT=2, ANONYMOUS_ACTIVE_PER_IP_HOURLY_CAP=100,
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class B1EndpointTests(RedisIsolationMixin, TestCase):
    def setUp(self):
        super().setUp()
        from apps.core.test_handover_gates import _make_staff
        _make_staff('b1_admin', 'admin', password='Correct-Pass!234')

    def login(self, password, username='b1_admin', addr='203.0.113.10', spoof='6.6.6.6'):
        return APIClient().post('/api/v1/staff/auth/login/', {'username': username, 'password': password},
                                format='json', HTTP_X_FORWARDED_FOR=f'{spoof}, {addr}').status_code

    def other_worker_sees_lock(self, scope, identifier, limit, window):
        """A separate process (another gunicorn worker) checks the same shared counter."""
        out = self.run_workers(f'''
import django; django.setup()
from apps.core import rate_limit
print(rate_limit.consume((rate_limit.key({scope!r}, {identifier!r}),), {limit}, {window}).allowed)
''', workers=1)
        return out[0] == 'False'

    def test_b1_t04_account_limit_is_shared_across_workers(self):
        self.assertEqual([self.login('wrong', addr=f'203.0.113.{i}') for i in range(3)], [401, 401, 401])
        self.assertEqual(self.login('Correct-Pass!234', addr='203.0.113.99'), 429)
        self.assertTrue(self.other_worker_sees_lock('staff_login:account', 'b1_admin', 3, 900))

    def test_b1_t05_address_limit_is_shared_across_workers(self):
        self.assertEqual([self.login('wrong', username=f'nobody{i}') for i in range(3)], [401, 401, 401])
        self.assertEqual(self.login('Correct-Pass!234'), 429)
        self.assertTrue(self.other_worker_sees_lock('staff_login:address', '203.0.113.10', 3, 900))

    def test_b1_t08_successful_login_resets_account_and_returns_address_slot(self):
        self.assertEqual([self.login('wrong') for _ in range(2)], [401, 401])
        self.assertEqual(self.login('Correct-Pass!234'), 200)
        self.assertIsNone(self.redis.get(rate_limit.key('staff_login:account', 'b1_admin')))
        self.assertEqual(int(self.redis.get(rate_limit.key('staff_login:address', '203.0.113.10'))), 2)

    def test_b1_t06_otp_request_limit_is_shared_across_workers(self):
        client = APIClient()
        codes = [client.post('/api/v1/auth/otp/request/', {'identifier': f'user{i}@example.test'}, format='json',
                             HTTP_X_FORWARDED_FOR=f'198.51.100.{i}, 203.0.113.20').status_code for i in range(3)]
        self.assertEqual(codes[-1], 429)
        self.assertNotEqual(codes[0], 429)
        self.assertTrue(self.other_worker_sees_lock('otp_request:address', '203.0.113.20', 2, 600))

    def test_b1_t07_anonymous_session_limit_is_shared_across_workers(self):
        from apps.sessions_app.models import VisitorSession
        client = APIClient()
        codes = [client.post('/api/v1/sessions/anonymous/', {}, format='json',
                             HTTP_X_FORWARDED_FOR=f'192.0.2.{i}, 203.0.113.30').status_code for i in range(3)]
        self.assertEqual(codes, [201, 201, 429] if codes[0] == 201 else [200, 200, 429])
        self.assertEqual(VisitorSession.objects.filter(ip_address='203.0.113.30').count(), 2)
        self.assertTrue(self.other_worker_sees_lock('anonymous_session:address', '203.0.113.30', 2, 60))

    def test_b1_t10_forged_forwarded_for_cannot_bypass_address_limit(self):
        codes = [self.login('wrong', username=f'nobody{i}', spoof=f'10.9.8.{i}') for i in range(4)]
        self.assertEqual(codes, [401, 401, 401, 429])

    def test_b1_readiness_reports_reachable_store(self):
        response = APIClient().get('/api/v1/health/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['rate_limit_store'], {'backend': 'redis', 'reachable': True})


@override_settings(RATE_LIMIT_BACKEND='redis', RATE_LIMIT_REDIS_URL='redis://127.0.0.1:1/0',
                   EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class B1RedisUnavailableTests(TestCase):
    """B1-T09: an unreachable Redis makes protected operations fail closed (503), never unlimited."""

    def test_b1_t09_protected_endpoints_fail_closed(self):
        from apps.core.test_handover_gates import _make_staff
        from apps.sessions_app.models import VisitorSession
        _make_staff('b1_down', 'admin', password='Correct-Pass!234')
        client = APIClient()
        login = client.post('/api/v1/staff/auth/login/', {'username': 'b1_down', 'password': 'Correct-Pass!234'},
                            format='json')
        otp = client.post('/api/v1/auth/otp/request/', {'identifier': 'down@example.test'}, format='json')
        before = VisitorSession.objects.count()
        anon = client.post('/api/v1/sessions/anonymous/', {}, format='json')
        self.assertEqual((login.status_code, otp.status_code, anon.status_code), (503, 503, 503))
        self.assertEqual(login.json()['code'], 'rate_limit_unavailable')
        self.assertNotIn('127.0.0.1', login.content.decode())  # no connection details leak
        self.assertNotIn('token', login.json())
        self.assertEqual(VisitorSession.objects.count(), before)

    def test_b1_t09_readiness_reports_unreachable_store(self):
        response = APIClient().get('/api/v1/health/')
        self.assertEqual(response.status_code, 503)
        body = response.json()
        self.assertEqual(body['status'], 'unhealthy')
        self.assertEqual(body['rate_limit_store'], {'backend': 'redis', 'reachable': False})
        self.assertTrue(body['database']['reachable'])
        self.assertNotIn('127.0.0.1', response.content.decode())


class B1ConfigurationTests(TestCase):
    """B1-T01 / T12: settings resolution in fresh interpreters (no database or network used)."""

    def resolve(self, **env):
        base = {'DJANGO_ENV': 'development', 'DEBUG': 'True', 'REDIS_URL': '', 'RATE_LIMIT_REDIS_URL': '',
                'RATE_LIMIT_BACKEND': ''}
        base.update(env)
        script = ("import django\nfrom django.conf import settings\ntry:\n    django.setup()\n"
                  "    print(settings.RATE_LIMIT_BACKEND, settings.CACHES['default']['BACKEND'].rsplit('.', 1)[-1])\n"
                  "except Exception as exc:\n    print('REFUSED', type(exc).__name__)\n")
        clean = {k: v for k, v in _subprocess_env(**base).items() if v != ''}
        for key in [k for k, v in base.items() if v == '']:
            clean[key] = ''
        out = subprocess.run([sys.executable, '-c', script], cwd=BACKEND_DIR, env=clean, capture_output=True,
                             text=True, timeout=120)
        return out.stdout.strip().splitlines()[-1]

    def test_b1_t01_production_uses_shared_redis_cache_and_limits(self):
        prod = dict(DJANGO_ENV='production', DEBUG='False', DJANGO_SECRET_KEY='x' * 60, SECRET_KEY='x' * 60,
                    ALLOWED_HOSTS='calsmart.example.test', DATABASE_URL='postgresql://u:p@127.0.0.1:5/db',
                    CORS_ALLOW_ALL_ORIGINS='False')
        self.assertEqual(self.resolve(REDIS_URL='redis://127.0.0.1:6379/0', **prod), 'redis RedisCache')
        self.assertEqual(self.resolve(**prod), 'REFUSED ImproperlyConfigured')
        self.assertEqual(self.resolve(REDIS_URL='redis://127.0.0.1:6379/0', RATE_LIMIT_BACKEND='local', **prod),
                         'REFUSED ImproperlyConfigured')

    def test_b1_t12_development_without_redis_stays_local(self):
        self.assertEqual(self.resolve(), 'local LocMemCache')
        self.assertEqual(self.resolve(RATE_LIMIT_BACKEND='redis'), 'REFUSED ImproperlyConfigured')


class OtpVerificationAttemptTests(TestCase):
    """OTP verification attempts are claimed by a conditional UPDATE (shared across workers via the database)."""

    def setUp(self):
        from datetime import timedelta
        from django.contrib.auth.hashers import make_password
        from django.utils import timezone
        from apps.visitors.models import Visitor, VisitorIdentity
        visitor = Visitor.objects.create(full_name='OTP visitor', company_name='Example')
        self.identity = VisitorIdentity.objects.create(
            visitor=visitor, identity_type='email', identity_value='otp-visitor@example.test',
            otp_code=make_password('123456'), otp_expires_at=timezone.now() + timedelta(minutes=5), otp_attempts=0)

    def verify(self, code):
        return APIClient().post('/api/v1/auth/otp/verify/', {'identifier': 'otp-visitor@example.test', 'otp': code,
                                                              'intent': 'return_visit'}, format='json')

    @override_settings(OTP_MAX_ATTEMPTS=3)
    def test_b1_otp_attempts_are_capped_and_the_right_code_is_refused_after_the_cap(self):
        messages = [self.verify('000000').json()['error'] for _ in range(4)]
        self.assertIn('2 attempt(s) remaining', messages[0])
        self.assertIn('0 attempt(s) remaining', messages[2])
        self.assertIn('Maximum verification attempts exceeded', messages[3])
        self.assertIn('Maximum verification attempts exceeded', self.verify('123456').json()['error'])
        self.identity.refresh_from_db()
        self.assertEqual((self.identity.otp_attempts, self.identity.is_verified), (3, False))


class PostgreSQLOtpVerificationRaceTests(TransactionTestCase):
    def setUp(self):
        from django.db import connection
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks and independent connections')
        OtpVerificationAttemptTests.setUp(self)

    @override_settings(OTP_MAX_ATTEMPTS=3)
    def test_b1_concurrent_wrong_guesses_cannot_exceed_the_attempt_limit(self):
        from django.db import close_old_connections
        barrier = threading.Barrier(8)
        results = []
        lock = threading.Lock()

        def guess():
            try:
                barrier.wait()
                body = OtpVerificationAttemptTests.verify(self, '000000').json()['error']
                with lock:
                    results.append('invalid' if body.startswith('Invalid') else 'maximum')
            finally:
                close_old_connections()
        threads = [threading.Thread(target=guess) for _ in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(results.count('invalid'), 3, results)
        self.identity.refresh_from_db()
        self.assertEqual(self.identity.otp_attempts, 3)
