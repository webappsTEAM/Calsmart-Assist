"""Read-only authorization boundaries for financial evidence preparation."""
from django.core.exceptions import PermissionDenied, ValidationError
import json
import re
from decimal import Decimal
from dataclasses import dataclass
from apps.ai.turn_contracts import ImmutableContract


@dataclass(frozen=True, repr=False)
class CustomerFinancialStatement(ImmutableContract):
    source_reference: str
    side: str
    kind: str
    basis: str
    period: str
    currency: str
    value: str
    verification_status: str = 'customer_reported'


def _authorized_conversation(session_token, conversation_id):
    from apps.conversations.models import Conversation
    from apps.sessions_app.models import VisitorSession
    try:
        session = VisitorSession.objects.filter(session_token=session_token, is_active=True,
            ended_at__isnull=True, is_kiosk_cleared=False).first()
        conversation = (Conversation.objects.filter(id=conversation_id, session=session,
                        visitor_id=session.visitor_id, is_active=True).first() if session else None)
    except (ValidationError, ValueError, TypeError):
        conversation = None
    if conversation is None:
        raise PermissionDenied('Financial record context is not authorized')
    return conversation


def prepare_authorized_application_evidence(session_token, conversation_id, record_id):
    """Reject existing comparison records as financial evidence.

    SolutionComparison has no product, currency, period, approval or reliable
    source provenance fields, and legacy rows have numeric model defaults. It
    cannot establish the required eligibility even when ownership is correct.
    """
    from apps.recommendations.models import SolutionComparison
    _authorized_conversation(session_token, conversation_id)
    try:
        # Ownership is checked on lookup; no information about another record
        # is returned and even an owned legacy record is ineligible.
        SolutionComparison.objects.filter(id=record_id, conversation_id=conversation_id,
                                          is_active=True).exists()
    except (ValidationError, ValueError, TypeError):
        pass
    return ()


def _authorized_customer_message(session_token, conversation_id, message_id):
    from apps.conversations.models import ConversationMessage
    conversation = _authorized_conversation(session_token, conversation_id)
    try:
        message = ConversationMessage.objects.filter(id=message_id, conversation=conversation,
                                                       role='user', is_active=True).first()
    except (ValidationError, ValueError, TypeError):
        message = None
    if message is None:
        raise PermissionDenied('Customer financial message is not authorized')
    return message


def prepare_customer_statement_facts(session_token, conversation_id, message_id):
    """Copy narrowly stated values without converting period or certainty."""
    message = _authorized_customer_message(session_token, conversation_id, message_id)
    pattern = re.compile(r'^(traditional|alternative) (actual|budget|estimated) '
                         r'(setup cost|monthly operating cost|annual operating cost): '
                         r'([A-Z]{3}) ([0-9]{1,10}(?:\.[0-9]{1,2})?)$')
    saving_pattern = re.compile(r'^(estimated|realized) (monthly|annual) savings: '
                                r'([A-Z]{3}) ([0-9]{1,10}(?:\.[0-9]{1,2})?)$')
    facts, seen = [], set()
    for raw_line in message.content.splitlines():
        line = raw_line.strip()
        if line.startswith('assumption: ') and line[len('assumption: '):].strip():
            continue
        match = pattern.fullmatch(line)
        saving = saving_pattern.fullmatch(line) if not match else None
        if match:
            side, basis, label, currency, value = match.groups()
            kind = 'setup' if label == 'setup cost' else 'operating'
            period = 'one_time' if kind == 'setup' else label.split(' ', 1)[0]
        elif saving:
            basis, period, currency, value = saving.groups()
            side, kind = 'comparison', 'savings'
        else:
            return ()
        key = (side, kind, basis, period)
        if key in seen or Decimal(value) >= Decimal('10000000000'):
            return ()
        seen.add(key)
        facts.append(CustomerFinancialStatement('customer_message:' + str(message.id), side, kind, basis,
                                                period, currency, value))
    return tuple(facts)


def prepare_customer_statement_evidence(session_token, conversation_id, message_id):
    """Create calculable evidence only from a complete annual-actual basis.

    No budget, monthly amount, inferred annualization or customer-stated saving
    is converted into an actual annual cost. Values remain customer-reported.
    """
    from apps.ai.visual_comparison_planning import FinancialEvidence
    message = _authorized_customer_message(session_token, conversation_id, message_id)
    pattern = re.compile(r'^(traditional|alternative) actual (setup cost|annual operating cost): '
                         r'([A-Z]{3}) ([0-9]{1,10}(?:\.[0-9]{1,2})?)$')
    values, assumptions = {}, []
    for line in message.content.splitlines():
        line = line.strip()
        if line.startswith('assumption: '):
            text = line[len('assumption: '):].strip()
            if not text: return ()
            assumptions.append(text)
            continue
        match = pattern.fullmatch(line)
        if not match:
            # Do not silently ignore a budget, period, estimated saving, or
            # any other statement which could change the financial basis.
            return ()
        side, kind, currency, raw = match.groups()
        key = side + ('_setup' if kind == 'setup cost' else '_cost')
        if key in values:
            return ()
        amount = Decimal(raw)
        if amount >= Decimal('10000000000'):
            return ()
        values[key] = (int(amount) if amount == amount.to_integral_value() else float(amount), currency)
    expected = {'traditional_setup', 'alternative_setup', 'traditional_cost', 'alternative_cost'}
    if set(values) != expected or not assumptions or len({v[1] for v in values.values()}) != 1:
        return ()
    currency = values['traditional_cost'][1]
    facts = {'traditional_cost': values['traditional_cost'][0], 'caldim_solution_cost': values['alternative_cost'][0],
             'traditional_setup': values['traditional_setup'][0], 'alternative_setup': values['alternative_setup'][0],
             'traditional_currency': currency, 'alternative_currency': currency,
             'traditional_period': 'annual', 'alternative_period': 'annual'}
    return (FinancialEvidence('customer', 'customer_message:' + str(message.id), '',
                              json.dumps(facts), json.dumps(assumptions)),)
