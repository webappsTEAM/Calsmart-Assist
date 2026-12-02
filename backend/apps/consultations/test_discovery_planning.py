from dataclasses import FrozenInstanceError
from unittest.mock import patch
from django.test import TestCase
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.core.exceptions import PermissionDenied
from apps.ai.visitor_intent_service import VisitorIntentCategory
from apps.consultations.discovery_planning import calculate_discovery, discovery_input_from_snapshot
from apps.consultations.models import ExtractedBusinessField
from apps.consultations.services import BusinessDiscoveryExtractor
from apps.conversations.models import Conversation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor, VisitorIdentity, VisitorConsent


class DiscoveryPlanningTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Expo Visitor', visitor_mode='anonymous')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)
        self.intent = {'visitor_intent': VisitorIntentCategory.BUSINESS_ENQUIRY, 'business_relevance_score': 0.9, 'confidence_score': 0.9}
        self.result = {'reply': 'Here is an approach.', 'context_state': {'primary_problem': 'Tracking delays'}}
        self.message = 'Our factory has 150 employees using Excel immediately. Contact test@example.org'

    def test_plan_is_read_only_then_applies_contact_and_fields(self):
        data = BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, self.visitor, self.message, self.intent, self.result, 'message-1')
        with CaptureQueriesContext(connection) as queries:
            proposal = calculate_discovery(data)
        self.assertEqual(len(queries), 0)
        self.assertFalse(ExtractedBusinessField.objects.exists())
        self.assertFalse(VisitorIdentity.objects.exists())
        self.assertFalse(VisitorConsent.objects.exists())
        self.assertEqual(proposal.identities[0].value, 'test@example.org')
        self.assertEqual(proposal.follow_up_state, 'accepted')
        self.assertTrue({'contact_email', 'industry_domain', 'operational_scale', 'current_systems', 'timeline_urgency', 'primary_challenge'}.issubset({p.name for p in proposal.fields}))
        with self.assertRaises(FrozenInstanceError): proposal.follow_up_state = 'offered'
        BusinessDiscoveryExtractor.apply_discovery_proposal(self.conversation, self.visitor, proposal)
        self.assertTrue(VisitorIdentity.objects.filter(identity_value='test@example.org').exists())
        self.assertTrue(ExtractedBusinessField.objects.filter(field_name='industry_domain', field_value='Manufacturing', is_current=True).exists())
        self.conversation.refresh_from_db(); self.visitor.refresh_from_db()
        self.assertEqual(self.conversation.follow_up_offer_state, 'accepted')
        self.assertEqual(self.visitor.visitor_category, 'business_prospect')

    def test_application_failure_rolls_back_discovery_and_consents(self):
        data = BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, self.visitor, self.message, self.intent, self.result)
        proposal = calculate_discovery(data)
        with patch('apps.consultations.services.record_consent_change', side_effect=RuntimeError('injected')):
            with self.assertRaises(RuntimeError): BusinessDiscoveryExtractor.apply_discovery_proposal(self.conversation, self.visitor, proposal)
        self.assertFalse(ExtractedBusinessField.objects.exists())
        self.assertFalse(VisitorIdentity.objects.exists())
        self.visitor.refresh_from_db(); self.conversation.refresh_from_db()
        self.assertEqual(self.visitor.visitor_mode, 'anonymous')
        self.assertEqual(self.conversation.follow_up_offer_state, 'not_offered')

    def test_inferred_fact_does_not_supersede_confirmed_fact(self):
        old = BusinessDiscoveryExtractor.upsert_extracted_field(self.conversation, self.visitor, 'industry_domain', 'Existing', 'CONFIRMED')
        data = BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, self.visitor, 'What is logistics?', self.intent, self.result)
        proposal = calculate_discovery(data)
        field = next(f for f in proposal.fields if f.name == 'industry_domain')
        self.assertEqual(field.provenance, 'INFERRED')
        self.assertIsNone(field.supersedes_id)
        BusinessDiscoveryExtractor.apply_discovery_proposal(self.conversation, self.visitor, proposal)
        old.refresh_from_db()
        self.assertTrue(old.is_current)
        self.assertEqual(ExtractedBusinessField.objects.filter(field_name='industry_domain').count(), 1)

    def test_confirmed_correction_proposes_and_applies_supersession(self):
        old = BusinessDiscoveryExtractor.upsert_extracted_field(self.conversation, self.visitor, 'industry_domain', 'Logistics', 'CONFIRMED')
        data = BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, self.visitor, 'Our factory needs support', self.intent, self.result)
        proposal = calculate_discovery(data)
        field = next(f for f in proposal.fields if f.name == 'industry_domain')
        self.assertEqual(field.supersedes_id, str(old.id))
        old.refresh_from_db()
        self.assertTrue(old.is_current)
        BusinessDiscoveryExtractor.apply_discovery_proposal(self.conversation, self.visitor, proposal)
        old.refresh_from_db()
        self.assertFalse(old.is_current)
        self.assertEqual(old.superseded_by.field_value, 'Manufacturing')

    def test_wrong_visitor_cannot_prepare_or_apply(self):
        data = BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, self.visitor, self.message, self.intent, self.result)
        proposal = calculate_discovery(data)
        other = Visitor.objects.create(full_name='Other')
        with self.assertRaises(PermissionDenied):
            BusinessDiscoveryExtractor.prepare_discovery_input(self.conversation, other, self.message, self.intent, self.result)
        with self.assertRaises(PermissionDenied):
            BusinessDiscoveryExtractor.apply_discovery_proposal(self.conversation, other, proposal)
        self.assertFalse(ExtractedBusinessField.objects.exists())

    def test_snapshot_discovery_stages_without_database_access_or_writes(self):
        from apps.ai.turn_contracts import StagedTurnResult, prepare_turn_snapshot
        from apps.conversations.models import ConversationMessage
        message = ConversationMessage.objects.create(conversation=self.conversation, role='user', content=self.message)
        snapshot = prepare_turn_snapshot(session_token=self.session.session_token, conversation_id=self.conversation.id, message_id=message.id)
        with CaptureQueriesContext(connection) as queries:
            data = discovery_input_from_snapshot(snapshot, self.intent, self.result)
            proposal = calculate_discovery(data)
            staged = StagedTurnResult(snapshot.fingerprint, self.result['reply'], discovery=proposal)
        self.assertEqual(len(queries), 0)
        self.assertEqual(staged.discovery.identities[0].value, 'test@example.org')
        self.assertEqual(staged.discovery.visitor_category, 'business_prospect')
        self.assertEqual(staged.discovery.visitor_mode, 'registered')
        self.assertEqual(staged.discovery.consent_types, ('followup_contact', 'data_storage'))
        self.assertFalse(ExtractedBusinessField.objects.exists())
        self.assertFalse(VisitorIdentity.objects.exists())
        self.visitor.refresh_from_db(); self.conversation.refresh_from_db()
        self.assertEqual(self.visitor.visitor_mode, 'anonymous')
        self.assertEqual(self.conversation.follow_up_offer_state, 'not_offered')

    def test_queue_uses_snapshot_discovery_in_legacy_commit(self):
        from apps.ai.service import ai_orchestrator
        from apps.conversations.queue_service import queue_service
        item = queue_service.enqueue_message(self.conversation, self.message, trigger_worker=False)
        with patch.object(ai_orchestrator, 'client', None), \
             patch('apps.consultations.discovery_planning.discovery_input_from_snapshot', wraps=discovery_input_from_snapshot) as build:
            queue_service.process_conversation_queue(str(self.conversation.id))
        item.refresh_from_db()
        self.assertEqual(item.status, 'completed')
        self.assertTrue(build.called)
        self.assertTrue(VisitorIdentity.objects.filter(visitor=self.visitor, identity_value='test@example.org').exists())
