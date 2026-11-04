from django.test import TestCase
from apps.visitors.models import Visitor, VisitorIdentity
from apps.expo.models import ExpoEvent, ExpoEventDay
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.consultations.models import ConsultationState
from apps.ai.service import ai_orchestrator

class ConversationalIntelligenceTests(TestCase):
    def setUp(self):
        self.event = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026', is_active=True)
        self.day = ExpoEventDay.objects.create(event=self.event, day_number=1, theme='Enterprise AI & Manufacturing', is_current=True)
        self.visitor = Visitor.objects.create(
            full_name='MANIKANDAN R K',
            company_name='Tata Consultancy Service',
            industry='Manufacturing',
            designation='Operations Director'
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            expo_event=self.event,
            expo_day=self.day
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='Consultation with MANIKANDAN R K'
        )
        self.state = ConsultationState.objects.create(
            conversation=self.conversation,
            current_phase='discovery',
            discovered_industry='Manufacturing',
            current_focus='General Exploration',
            known_so_far='Visitor registered for consultation',
            still_to_clarify='Operational bottleneck or question to address',
            product_fit_status='pending',
            product_fit_title='Pending discovery',
            product_fit_message='No product recommendation until requirements are clear.'
        )

    def test_scenario_1_general_technical_question(self):
        """Test 1: Visitor asks general question 'What is n8n?'. Must answer directly without forcing industry question."""
        turn = ai_orchestrator.process_turn(self.conversation, "What is n8n?")
        reply = turn.get('reply', '')
        self.assertTrue('n8n' in reply.lower(), "Should mention n8n")
        self.assertTrue(len(reply) > 40, "Should provide an explanatory answer")
        self.assertEqual(turn.get('stage'), 'discovery')
        # Product fit must be pending, not forced
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'pending')

    def test_scenario_2_open_ended_business_problem(self):
        """Test 2: Visitor says 'I have problems in my manufacturing company.' Must ask intelligent clarifying question."""
        turn = ai_orchestrator.process_turn(self.conversation, "I have problems in my manufacturing company.")
        self.assertTrue('area' in turn.get('reply', '').lower() or 'friction' in turn.get('reply', '').lower() or 'challenge' in turn.get('reply', '').lower())
        self.assertTrue(len(turn.get('quick_replies', [])) > 0)

    def test_scenario_3_product_recommendation_request(self):
        """Test 3: Visitor asks for product recommendation for warehouse. Must investigate requirements first."""
        turn = ai_orchestrator.process_turn(self.conversation, "Can you suggest a product for warehouse management?")
        # Must ask clarifying questions about what the warehouse system must accomplish
        reply = turn.get('reply', '').lower()
        self.assertTrue('warehouse' in reply or 'inventory' in reply or 'friction' in reply or 'issue' in reply)
        # Context focus should reflect warehouse
        self.assertTrue('warehouse' in turn.get('context_state', {}).get('current_focus', '').lower())

    def test_scenario_4_specific_technical_question(self):
        """Test 4: Visitor asks 'What is ERP?' or integration question. Answers technical question directly."""
        turn = ai_orchestrator.process_turn(self.conversation, "What is ERP?")
        reply = turn.get('reply', '').lower()
        self.assertTrue('erp' in reply)
        self.assertTrue('integrate' in reply or 'resource' in reply or 'business' in reply)

