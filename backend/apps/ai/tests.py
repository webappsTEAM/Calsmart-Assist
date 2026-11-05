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

    def test_scenario_5_visual_offer_and_generation(self):
        """Test 5: Visitor requests a visual workflow. AI generates full visual representation and persists it."""
        from apps.diagrams.models import GeneratedDiagram
        from apps.core.models import ActivityAuditLog

        initial_diag_count = GeneratedDiagram.objects.count()
        turn = ai_orchestrator.process_turn(self.conversation, "Visualize the warehouse workflow diagram")
        v_rep = turn.get('visual_representation')
        self.assertIsNotNone(v_rep, "Turn must include visual_representation")
        self.assertEqual(v_rep.get('type'), 'workflow')
        self.assertTrue('mermaid_code' in v_rep)
        self.assertTrue(len(v_rep['mermaid_code']) > 30)
        self.assertTrue(len(v_rep.get('metrics', [])) > 0)
        self.assertTrue(len(v_rep.get('key_takeaways', [])) > 0)

        # Check database persistence in GeneratedDiagram
        self.assertTrue(GeneratedDiagram.objects.count() > initial_diag_count)
        diag = GeneratedDiagram.objects.filter(conversation=self.conversation).last()
        self.assertIsNotNone(diag)
        self.assertEqual(diag.diagram_type, 'workflow')

        # Check ActivityAuditLog
        audit = ActivityAuditLog.objects.filter(action='visual_representation_generated').last()
        self.assertIsNotNone(audit)
        self.assertEqual(audit.details.get('type'), 'workflow')

    def test_scenario_6_all_seven_visual_formats(self):
        """Test 6: All 7 required visual formats return valid specifications."""
        for v_format in ['workflow', 'architecture', 'roadmap', 'comparison', 'feature_breakdown', 'use_case', 'er_diagram']:
            spec = ai_orchestrator._build_visual_representation('warehouse', v_format, self.visitor, self.conversation)
            self.assertTrue(spec['should_generate'], f"Format {v_format} should have should_generate=True")
            self.assertEqual(spec['type'], v_format)
            self.assertTrue(len(spec['title']) > 0)
            if spec['format'] == 'mermaid':
                self.assertTrue(len(spec['mermaid_code']) > 20, f"Mermaid code for {v_format} must not be empty")
            elif spec['format'] == 'comparison_matrix':
                self.assertTrue(len(spec['comparison_data']) > 0, f"Comparison data for {v_format} must not be empty")


