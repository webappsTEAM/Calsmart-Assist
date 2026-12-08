"""STG-05 acceptance: queue metadata, roadmap and title planning."""
import json
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from django.core.exceptions import PermissionDenied
from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext

from apps.ai.queue_metadata_planning import (
    QueueMetadataInput, apply_queue_metadata_proposal, plan_queue_metadata, prepare_queue_metadata_input)
from apps.consultations.models import ConsultationState
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.conversations.test_support import mocked_turns
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

PHASES = [{'name': 'Phase 1', 'title': 'Assess'}, {'name': 'Phase 2', 'title': 'Pilot'}]


def turn(**changes):
    value = {'reply': 'Synthetic reply', 'stage': 'solution_design', 'quick_replies': ['Next'],
             'context_state': {'current_focus': 'Warehouse Picking'}, 'roadmap': {'phases': PHASES},
             'product_fit': {'status': 'evaluating', 'matched_products': [
                 {'product_name': 'Synthetic Product', 'fit_classification': 'partial_fit',
                  'requires_staff_review': True}]},
             'diagram': {'should_generate': True, 'title': 'Flow', 'nodes': [{'id': 'a'}], 'edges': []},
             'cost_comparison': {'should_include': True, 'traditional_cost': 100.0, 'caldim_solution_cost': 60.0,
                                 'provenance': {'verification_status': 'customer_reported'}},
             'unrelated_provider_field': object()}  # never copied into the plan
    value.update(changes)
    return value


class QueueMetadataPlannerTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(full_name='Synthetic', company_name='Example', industry='Retail')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session,
                                                        title='New Consultation')

    def prepared(self, ai_turn=None, update_title=True, extra=None):
        return prepare_queue_metadata_input(self.conversation, ai_turn or turn(), 7,
                                            extra or {'queued_id': 'q1'}, update_title)

    def test_t01_planning_is_immutable_query_free_and_write_free(self):
        inputs = self.prepared()
        with CaptureQueriesContext(connection) as queries:
            proposal = plan_queue_metadata(inputs)
        self.assertEqual(len(queries), 0)
        with self.assertRaises(FrozenInstanceError):
            proposal.title = 'changed'
        with self.assertRaises(TypeError):
            QueueMetadataInput(**{**inputs.__dict__, 'turn_json': {'mutable': True}})
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.title, 'New Consultation')
        self.assertNotIn('unrelated_provider_field', inputs.turn_json)

    def test_t02_metadata_content_matches_legacy_rules(self):
        metadata = json.loads(plan_queue_metadata(self.prepared()).metadata_json)
        self.assertEqual(metadata['sequence_number'], 7)
        self.assertEqual(metadata['queued_id'], 'q1')
        self.assertEqual(metadata['context_state']['industry'], 'Retail')  # visitor fallback
        self.assertEqual(metadata['context_state']['current_focus'], 'Warehouse Picking')
        self.assertEqual(metadata['recommendations'][0]['fit_label'], 'Partial Fit')
        self.assertTrue(metadata['recommendations'][0]['requires_staff_review'])
        self.assertEqual(metadata['diagram']['title'], 'Flow')
        self.assertEqual(metadata['chart']['title'], 'Customer-provided Annual Cost Comparison')

    def test_t03_missing_or_invalid_costs_produce_no_chart(self):
        for bad in (None, float('inf'), -1, True, '100'):
            cost = {'should_include': True, 'traditional_cost': bad, 'caldim_solution_cost': 50}
            metadata = json.loads(plan_queue_metadata(self.prepared(turn(cost_comparison=cost))).metadata_json)
            self.assertNotIn('chart', metadata, bad)

    def test_t04_existing_state_supplies_fallbacks(self):
        ConsultationState.objects.create(conversation=self.conversation, current_focus='Stored focus',
                                         product_fit_status='partial_fit')
        metadata = json.loads(plan_queue_metadata(self.prepared(turn(context_state={}, product_fit={}))).metadata_json)
        self.assertEqual(metadata['context_state']['current_focus'], 'Stored focus')
        self.assertEqual(metadata['context_state']['product_fit_status'], 'partial_fit')

    def test_t05_roadmap_only_replaced_when_phases_present(self):
        self.assertEqual(json.loads(plan_queue_metadata(self.prepared()).roadmap_json), PHASES)
        self.assertIsNone(plan_queue_metadata(self.prepared(turn(roadmap={}))).roadmap_json)
        self.assertIsNone(plan_queue_metadata(self.prepared(turn(roadmap={'phases': []}))).roadmap_json)

    def test_t06_title_rules(self):
        proposal = plan_queue_metadata(self.prepared(turn(conversation_title='  Picking optimisation  ')))
        self.assertEqual((proposal.title, proposal.topic_summary), ('Picking optimisation',) * 2)
        self.conversation.title = 'Custom user title'
        proposal = plan_queue_metadata(self.prepared())
        self.assertIsNone(proposal.title)
        self.assertEqual(proposal.topic_summary, 'Warehouse Picking')
        self.conversation.topic_summary = 'Already set'
        proposal = plan_queue_metadata(self.prepared())
        self.assertIsNone(proposal.topic_summary)
        self.conversation.title = 'New Consultation'
        self.assertEqual(len(plan_queue_metadata(self.prepared(turn(conversation_title='x' * 90))).title), 60)

    def test_t07_regeneration_mode_never_changes_title(self):
        proposal = plan_queue_metadata(self.prepared(update_title=False))
        self.assertIsNone(proposal.title)
        self.assertIsNone(proposal.topic_summary)

    def test_t08_explicit_application(self):
        proposal = plan_queue_metadata(self.prepared(turn(conversation_title='Picking')))
        metadata = apply_queue_metadata_proposal(proposal, self.conversation)
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.conversation.refresh_from_db()
        self.assertEqual(state.implementation_roadmap, PHASES)
        self.assertEqual((self.conversation.title, self.conversation.topic_summary), ('Picking', 'Picking'))
        self.assertEqual(metadata, json.loads(proposal.metadata_json))

    def test_t09_application_rejects_other_conversation(self):
        other = Conversation.objects.create(visitor=self.visitor, session=self.session)
        with self.assertRaises(PermissionDenied):
            apply_queue_metadata_proposal(plan_queue_metadata(self.prepared()), other)
        self.assertFalse(ConsultationState.objects.filter(conversation__in=[self.conversation, other]).exists())

    def test_t10_failure_during_application_rolls_back(self):
        proposal = plan_queue_metadata(self.prepared(turn(conversation_title='Picking')))
        with patch.object(Conversation, 'save', side_effect=RuntimeError('injected title failure')):
            with self.assertRaises(RuntimeError):
                apply_queue_metadata_proposal(proposal, self.conversation)
        self.assertFalse(ConsultationState.objects.filter(conversation=self.conversation).exists())

    def test_t11_real_queue_applies_metadata_roadmap_and_title(self):
        queue_service.enqueue_message(self.conversation, 'Synthetic picking question', trigger_worker=False)
        ai_turn = turn(conversation_title='Picking optimisation')
        ai_turn.pop('unrelated_provider_field')
        with mocked_turns(ai_turn):
            queue_service.process_conversation_queue(str(self.conversation.id))
        reply = ConversationMessage.objects.get(conversation=self.conversation, role='assistant')
        self.conversation.refresh_from_db()
        self.assertEqual(reply.metadata['context_state']['current_focus'], 'Warehouse Picking')
        self.assertIn('queued_id', reply.metadata)
        self.assertEqual(self.conversation.title, 'Picking optimisation')
        self.assertEqual(ConsultationState.objects.get(conversation=self.conversation).implementation_roadmap, PHASES)

    def test_t12_regeneration_keeps_title_and_updates_roadmap(self):
        queue_service.enqueue_message(self.conversation, 'Synthetic picking question', trigger_worker=False)
        first = turn(conversation_title='Picking optimisation')
        first.pop('unrelated_provider_field')
        with mocked_turns(first):
            queue_service.process_conversation_queue(str(self.conversation.id))
        target = ConversationMessage.objects.get(conversation=self.conversation, role='assistant')
        second = dict(first, conversation_title='Different title', roadmap={'phases': [{'name': 'Only'}]},
                      reply='Regenerated')
        with mocked_turns(second):
            message, error, status = queue_service.regenerate_assistant_message(self.conversation, target)
        self.assertEqual((error, status), (None, 200))
        self.conversation.refresh_from_db()
        self.assertEqual(self.conversation.title, 'Picking optimisation')
        self.assertEqual(message.metadata['regenerate_count'], 1)
        self.assertEqual(ConsultationState.objects.get(conversation=self.conversation).implementation_roadmap,
                         [{'name': 'Only'}])
