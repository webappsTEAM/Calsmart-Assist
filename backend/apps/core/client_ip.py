"""Client IP resolution that only trusts forwarding headers from configured proxies.

X-Forwarded-For is client-controlled except for the entries appended by our
own reverse proxies (nginx uses $proxy_add_x_forwarded_for, which appends the
peer address). With TRUSTED_PROXY_COUNT = N the client address is the N-th
entry from the right; with 0 (default) the header is ignored and REMOTE_ADDR
is used. A spoofed leftmost entry therefore cannot change rate-limit keys or
audit addresses.
"""
from django.conf import settings


def client_ip(request) -> str:
    remote = request.META.get('REMOTE_ADDR') or '127.0.0.1'
    trusted = int(getattr(settings, 'TRUSTED_PROXY_COUNT', 0) or 0)
    if trusted <= 0:
        return remote
    hops = [h.strip() for h in request.META.get('HTTP_X_FORWARDED_FOR', '').split(',') if h.strip()]
    if len(hops) < trusted:
        return remote
    return hops[-trusted]
