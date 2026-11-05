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
        from apps.products.models import Product, ProductCapability
        self.cal_logistics = Product.objects.create(
            name='CAL Logistics',
            slug='cal-logistics',
            tagline='Unified WMS, TMS, and Fleet Intelligence with 3D Digital Twin visualization',
            description='Enterprise-grade logistics execution platform combining WMS, TMS, and Fleet Intelligence with native 3D digital twin warehouse visualization.',
            category='supply_chain',
            status='approved'
        )
        ProductCapability.objects.create(
            product=self.cal_logistics,
            name='3D Digital Twin Visualization',
            description='Interactive 3D spatial modeling of warehouse racks, aisles, and real-time pallet density.'
        )

    def test_scenario_1_general_technical_question(self):
        """Test 1: Visitor asks general question 'What is n8n?'. Must answer directly without forcing CALDIM promotion."""
        turn = ai_orchestrator.process_turn(self.conversation, "What is n8n?")
        reply = turn.get('reply', '')
        self.assertTrue('n8n' in reply.lower(), "Should mention n8n")
        self.assertTrue(len(reply) > 40, "Should provide an explanatory answer")
        self.assertEqual(turn.get('intent'), 'general_knowledge')
        self.assertEqual(turn.get('stage'), 'discovery')
        # Product fit must be not_applicable for general knowledge
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'not_applicable')
        # Zero CALDIM product pitch
        self.assertFalse('cal logistics' in reply.lower())
        self.assertFalse('calems' in reply.lower())

    def test_intent_based_knowledge_routing_all_10_questions(self):
        """
        Comprehensive test running all 10 required questions through the orchestration pipeline.
        Asserts intent classification, knowledge segregation, and product fit boundaries.
        """
        # Question 1: What is n8n?
        t1 = ai_orchestrator.process_turn(self.conversation, "What is n8n?")
        self.assertEqual(t1.get('intent'), 'general_knowledge')
        self.assertEqual(t1.get('product_fit', {}).get('status'), 'not_applicable')
        self.assertFalse('cal logistics' in t1.get('reply', '').lower())
        self.assertFalse('calems' in t1.get('reply', '').lower())

        # Question 2: What is ERP?
        t2 = ai_orchestrator.process_turn(self.conversation, "What is ERP?")
        self.assertEqual(t2.get('intent'), 'general_knowledge')
        self.assertEqual(t2.get('product_fit', {}).get('status'), 'not_applicable')
        self.assertFalse('cal logistics' in t2.get('reply', '').lower())

        # Question 3: How can I improve warehouse efficiency?
        t3 = ai_orchestrator.process_turn(self.conversation, "How can I improve warehouse efficiency?")
        self.assertEqual(t3.get('intent'), 'business_consultation')
        self.assertEqual(t3.get('product_fit', {}).get('status'), 'pending')
        self.assertTrue('slotting' in t3.get('reply', '').lower() or 'barcode' in t3.get('reply', '').lower())

        # Question 4: I have inventory tracking problems.
        t4 = ai_orchestrator.process_turn(self.conversation, "I have inventory tracking problems.")
        self.assertEqual(t4.get('intent'), 'business_consultation')
        self.assertEqual(t4.get('product_fit', {}).get('status'), 'pending')
        self.assertTrue('variance' in t4.get('reply', '').lower() or 'tracking' in t4.get('reply', '').lower())

        # Question 5: What products does CALDIM offer?
        t5 = ai_orchestrator.process_turn(self.conversation, "What products does CALDIM offer?")
        self.assertEqual(t5.get('intent'), 'caldim_product_inquiry')
        self.assertEqual(t5.get('product_fit', {}).get('status'), 'fit_found')
        self.assertTrue('cal logistics' in t5.get('reply', '').lower() or 'logistics' in t5.get('reply', '').lower())
        self.assertTrue('calems' in t5.get('reply', '').lower() or 'energy' in t5.get('reply', '').lower() or 'portfolio' in t5.get('reply', '').lower() or 'suite' in t5.get('reply', '').lower())

        # Question 6: What is CAL Logistics?
        t6 = ai_orchestrator.process_turn(self.conversation, "What is CAL Logistics?")
        self.assertEqual(t6.get('intent'), 'caldim_product_inquiry')
        self.assertTrue('wms' in t6.get('reply', '').lower() or 'logistics' in t6.get('reply', '').lower())
        self.assertTrue('tms' in t6.get('reply', '').lower() or 'fleet' in t6.get('reply', '').lower() or 'warehouse' in t6.get('reply', '').lower())

        # Question 7: Explain all CAL Logistics modules.
        t7 = ai_orchestrator.process_turn(self.conversation, "Explain all CAL Logistics modules.")
        self.assertEqual(t7.get('intent'), 'caldim_product_inquiry')
        self.assertTrue('warehouse' in t7.get('reply', '').lower())
        self.assertTrue('transportation' in t7.get('reply', '').lower())
        self.assertTrue('fleet' in t7.get('reply', '').lower())

        # Question 8: Which CALDIM product suits my requirements?
        t8 = ai_orchestrator.process_turn(self.conversation, "Which CALDIM product suits my requirements?")
        self.assertEqual(t8.get('intent'), 'product_recommendation')
        self.assertEqual(t8.get('product_fit', {}).get('status'), 'fit_found')
        self.assertTrue('cal logistics' in t8.get('reply', '').lower())

        # Question 9: Can CAL Logistics operate as a standalone WMS?
        t9 = ai_orchestrator.process_turn(self.conversation, "Can CAL Logistics operate as a standalone WMS?")
        self.assertEqual(t9.get('intent'), 'caldim_product_inquiry')
        reply_9 = t9.get('reply', '').lower()
        self.assertTrue('integrated' in reply_9 or 'unified' in reply_9)
        self.assertTrue('confirmation' in reply_9 or 'review' in reply_9 or 'engineering' in reply_9)

        # Question 10: Compare CAL Logistics with SAP EWM.
        t10 = ai_orchestrator.process_turn(self.conversation, "Compare CAL Logistics with SAP EWM.")
        self.assertEqual(t10.get('intent'), 'product_comparison')
        reply_10 = t10.get('reply', '')
        self.assertTrue('SAP' in reply_10)
        self.assertTrue('CAL Logistics' in reply_10)
        self.assertTrue('TCO' in reply_10 or 'Total Cost' in reply_10)

    def test_scenario_2_open_ended_business_problem(self):
        """Test 2: Visitor says 'I have problems in my manufacturing company.' Must ask intelligent clarifying question."""
        turn = ai_orchestrator.process_turn(self.conversation, "I have problems in my manufacturing company.")
        reply = turn.get('reply', '').lower()
        self.assertTrue(any(w in reply for w in ['area', 'friction', 'challenge', 'bottleneck', 'issue', 'problem', 'which', 'operational']))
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

    def test_scenario_8_multi_tab_solution_presentation_engine(self):
        """Test 8: Premium multi-tab solution presentation engine delivers structured enterprise tabs."""
        domains = ['warehouse', 'workforce', 'maintenance', 'energy', 'integration']
        for domain in domains:
            spec = ai_orchestrator._build_visual_representation(domain, 'workflow', self.visitor, self.conversation)
            self.assertTrue(spec['should_generate'])
            self.assertEqual(spec['active_tab'], 'workflow')
            self.assertIn('tabs_data', spec)
            
            tabs = spec['tabs_data']
            for expected_tab in ['workflow', 'architecture', 'modules', 'features', 'use_cases', 'roadmap']:
                self.assertIn(expected_tab, tabs, f"Domain {domain} must have {expected_tab} tab data")
                tab_item = tabs[expected_tab]
                self.assertTrue(len(tab_item['title']) > 0)
                self.assertTrue(len(tab_item['description']) > 0)

            # Check modules pillar structure
            modules_tab = tabs['modules']
            self.assertIn('pillars', modules_tab)
            self.assertTrue(len(modules_tab['pillars']) >= 3)
            for pillar in modules_tab['pillars']:
                self.assertTrue(len(pillar['name']) > 0)
                self.assertTrue(len(pillar['submodules']) > 0)

            # Check CAL Logistics 4 pillars specifically for warehouse domain
            if domain == 'warehouse':
                pillar_ids = [p['id'] for p in modules_tab['pillars']]
                self.assertIn('wms', pillar_ids)
                self.assertIn('tms', pillar_ids)
                self.assertIn('quality', pillar_ids)
                self.assertIn('foundation', pillar_ids)

            # Check features breakdown
            features_tab = tabs['features']
            self.assertIn('feature_groups', features_tab)
            self.assertTrue(len(features_tab['feature_groups']) >= 2)

            # Check use cases
            use_cases_tab = tabs['use_cases']
            self.assertIn('scenarios', use_cases_tab)
            self.assertTrue(len(use_cases_tab['scenarios']) >= 2)
            for scenario in use_cases_tab['scenarios']:
                self.assertIn('actor', scenario)
                self.assertIn('existing_problem', scenario)
                self.assertIn('proposed_process', scenario)
                self.assertIn('expected_outcome', scenario)

            # Check roadmap
            roadmap_tab = tabs['roadmap']
            self.assertIn('phases', roadmap_tab)
            self.assertTrue(len(roadmap_tab['phases']) >= 4)
            for phase in roadmap_tab['phases']:
                self.assertIn('phase_number', phase)
                self.assertIn('duration', phase)
                self.assertIn('deliverables', phase)

            # Check key outcomes panel metrics
            self.assertTrue(len(spec['metrics']) >= 3)
            for metric in spec['metrics']:
                self.assertIn('label', metric)
                self.assertIn('value', metric)
                self.assertIn('source', metric)

            # Check AI introduction and follow-ups
            self.assertIn('ai_introduction', spec)
            self.assertIn(self.visitor.company_name, spec['ai_introduction'])
            self.assertTrue(len(spec['follow_up_questions']) >= 4)



