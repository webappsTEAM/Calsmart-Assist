"""Fail-closed test runner: automated tests can never reach external providers.

The local `.env` may contain live credentials (Gemini, Groq, Google Cloud TTS,
SMTP). Blanking keys in settings is defence in depth only. This runner blocks
every non-loopback socket connection and non-local name resolution for the
whole test run, so an unmocked provider/SMTP/webhook call fails immediately
with ExternalNetworkBlocked instead of consuming quota or sending mail. Mocked
providers and the offline fallback are unaffected; local PostgreSQL works.
"""
import ipaddress
import os
import socket

from django.test.runner import DiscoverRunner

_LOCAL_NAMES = {'localhost', 'localhost.localdomain', 'ip6-localhost', ''}


class ExternalNetworkBlocked(ConnectionError):
    """Raised when a test attempts an external network connection."""


def _is_local_host(host) -> bool:
    if host is None:
        return True
    if isinstance(host, bytes):
        host = host.decode('idna', 'ignore')
    host = str(host).strip('[]').lower()
    if host in _LOCAL_NAMES:
        return True
    try:
        address = ipaddress.ip_address(host.split('%')[0])
    except ValueError:
        return False
    return address.is_loopback or address.is_unspecified


_original = {}


def install_network_guard():
    if _original:
        return
    _original['connect'] = socket.socket.connect
    _original['connect_ex'] = socket.socket.connect_ex
    _original['getaddrinfo'] = socket.getaddrinfo

    def _target_host(address):
        if isinstance(address, (tuple, list)) and address:
            return address[0]
        return None if isinstance(address, (str, bytes)) else address  # AF_UNIX paths are local

    def guarded_connect(sock, address):
        if not _is_local_host(_target_host(address)):
            raise ExternalNetworkBlocked(f'External network access blocked during tests: {address!r}')
        return _original['connect'](sock, address)

    def guarded_connect_ex(sock, address):
        if not _is_local_host(_target_host(address)):
            raise ExternalNetworkBlocked(f'External network access blocked during tests: {address!r}')
        return _original['connect_ex'](sock, address)

    def guarded_getaddrinfo(host, *args, **kwargs):
        if not _is_local_host(host):
            raise ExternalNetworkBlocked(f'External name resolution blocked during tests: {host!r}')
        return _original['getaddrinfo'](host, *args, **kwargs)

    socket.socket.connect = guarded_connect
    socket.socket.connect_ex = guarded_connect_ex
    socket.getaddrinfo = guarded_getaddrinfo


def uninstall_network_guard():
    if not _original:
        return
    socket.socket.connect = _original.pop('connect')
    socket.socket.connect_ex = _original.pop('connect_ex')
    socket.getaddrinfo = _original.pop('getaddrinfo')


class FailClosedTestRunner(DiscoverRunner):
    def setup_test_environment(self, **kwargs):
        super().setup_test_environment(**kwargs)  # also forces the locmem email backend
        from django.conf import settings
        os.environ.pop('GOOGLE_APPLICATION_CREDENTIALS', None)
        settings.GEMINI_API_KEY = ''
        settings.GEMINI_API_KEYS = []
        settings.GROQ_API_KEY = ''
        settings.EMAIL_HOST_PASSWORD = ''
        install_network_guard()
        # The orchestrator singleton may have been built before this point.
        try:
            from apps.ai.service import ai_orchestrator
            ai_orchestrator.api_key = ''
            ai_orchestrator.client = None
        except Exception:
            pass

    def teardown_test_environment(self, **kwargs):
        uninstall_network_guard()
        super().teardown_test_environment(**kwargs)
