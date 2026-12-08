"""Concurrency-safe admission control for provider-backed AI generations.

Semantics (configured in ApiLimitConfig, provider='gemini'; a value <= 0 disables a limit):

* per_session_limit: provider-backed generations (turns, regenerations and
  retries) per visitor session.
* per_visitor_limit: provider-backed generations per visitor in a rolling
  24 hours.
* total_quota (gemini and global rows): recorded successful requests plus
  in-flight ('reserved') and 'uncertain' reservations may not exceed the quota.
* token_quota (gemini row): no new admission once recorded tokens reach it.
  Tokens are only known after a call, so in-flight calls can exceed it by
  their own usage (documented limitation).

In leased mode admission is decided while holding the Gemini ApiLimitConfig
row lock, so concurrent workers cannot over-admit (PostgreSQL-tested). In the
legacy 'locked' rollback mode it is best-effort. Reservations are made only when a live
provider client is configured. A reservation is released only when the
generation provably made no provider call; an exception or crash leaves it
counted as 'uncertain' (never refunded).
"""
import json
import uuid
from contextlib import contextmanager
from datetime import timedelta

from django.db import connection, transaction
from django.utils import timezone

SESSION_LIMIT_MESSAGE = 'The AI consultation limit for this session has been reached.'
VISITOR_LIMIT_MESSAGE = 'The daily AI consultation limit for this visitor has been reached.'
GLOBAL_LIMIT_MESSAGE = 'Configured AI provider quota is exhausted.'


class Admission:
    def __init__(self, reservation_id=None, refusal=''):
        self.reservation_id = reservation_id
        self.refusal = refusal
        self.provider_called = None  # None = unknown (uncertain outcome)

    def observe(self, generated):
        try:
            self.provider_called = bool(json.loads(generated.telemetry_json))
        except (TypeError, ValueError, AttributeError):
            self.provider_called = None


def _limits(lock):
    from apps.staff.models import ApiLimitConfig
    ApiLimitConfig.objects.get_or_create(provider='gemini')
    rows = ApiLimitConfig.objects.select_for_update() if lock else ApiLimitConfig.objects
    gemini = rows.get(provider='gemini')
    global_cfg = ApiLimitConfig.objects.filter(provider='global').first()
    return gemini, global_cfg


def reserve(conversation, request_key=None):
    """Atomically admit one provider-backed generation or return a refusal."""
    from apps.staff.models import AiQuotaReservation
    key = request_key or f'gen:{uuid.uuid4()}'
    # Leased workers call this with no open transaction: the row lock makes
    # admission atomic. Inside a caller's transaction (legacy 'locked'
    # rollback mode) the lock would be held for the whole turn and serialize
    # every conversation, so admission there is best-effort (no row lock).
    lock = not connection.in_atomic_block
    with transaction.atomic():
        gemini, global_cfg = _limits(lock)
        counted = AiQuotaReservation.objects.exclude(status='released')
        if conversation.session_id and gemini.per_session_limit > 0 and \
                counted.filter(session_id=conversation.session_id).count() >= gemini.per_session_limit:
            return Admission(refusal=SESSION_LIMIT_MESSAGE)
        if gemini.per_visitor_limit > 0 and counted.filter(
                visitor_id=conversation.visitor_id,
                created_at__gt=timezone.now() - timedelta(hours=24)).count() >= gemini.per_visitor_limit:
            return Admission(refusal=VISITOR_LIMIT_MESSAGE)
        # In-flight and uncertain generations may have called the provider
        # without recorded usage, so both count against the global quota.
        outstanding = AiQuotaReservation.objects.filter(status__in=('reserved', 'uncertain')).count()
        for cfg in (gemini, global_cfg):
            if cfg is not None and cfg.total_quota > 0 and cfg.used_requests + outstanding >= cfg.total_quota:
                return Admission(refusal=GLOBAL_LIMIT_MESSAGE)
        if gemini.token_quota > 0 and gemini.used_tokens >= gemini.token_quota:
            return Admission(refusal=GLOBAL_LIMIT_MESSAGE)
        row = AiQuotaReservation.objects.create(
            request_key=key, visitor_id=conversation.visitor_id, session_id=conversation.session_id,
            conversation_id=conversation.id)
        return Admission(reservation_id=row.pk)


def settle(admission):
    from apps.staff.models import AiQuotaReservation
    if admission.reservation_id is None:
        return
    status = {True: 'settled', False: 'released', None: 'uncertain'}[admission.provider_called]
    AiQuotaReservation.objects.filter(pk=admission.reservation_id, status='reserved').update(
        status=status, updated_at=timezone.now())


@contextmanager
def provider_admission(conversation, client_configured):
    """Reserve before generation; settle after usage is recorded (or on failure)."""
    admission = reserve(conversation) if client_configured else Admission()
    try:
        yield admission
    finally:
        settle(admission)
