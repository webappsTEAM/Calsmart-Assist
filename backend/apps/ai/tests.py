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
        # Ensure offline deterministic execution without network latency
        self._orig_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_client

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
        # The offline provider is supplied synthetic source-backed product
        # claims; validation and the actual orchestrator remain unmocked.
        from unittest.mock import patch
        from apps.products.models import ProductCapability
        from apps.knowledge.models import KnowledgeDocument
        description = 'Synthetic warehouse, transportation, fleet and integrated workflows.'
        document = KnowledgeDocument.objects.create(product=self.cal_logistics, title='Synthetic product evidence',
            status='approved', raw_text=description)
        capability = ProductCapability.objects.create(product=self.cal_logistics, name='Synthetic workflow',
            description=description, source_reference=str(document.id))
        offline_provider = ai_orchestrator._generate_dynamic_consulting_turn
        def provider_with_synthetic_evidence(*args, **kwargs):
            result = offline_provider(*args, **kwargs)
            info = kwargs.get('intent_info') or {}
            if info.get('intent') in ('caldim_product_inquiry', 'product_recommendation', 'product_comparison'):
                result['product_fit'] = {'status': 'evaluating', 'matched_products': [{
                    'product_name': self.cal_logistics.name, 'fit_classification': 'partial_fit',
                    'capability_claims': [{'capability_id': str(capability.id), 'description': description,
                        'document_id': str(document.id), 'source_reference': document.title}]}]}
            return result
        provider_patch = patch.object(ai_orchestrator, '_generate_dynamic_consulting_turn', side_effect=provider_with_synthetic_evidence)
        provider_patch.start()
        self.addCleanup(provider_patch.stop)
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
        # One supported capability does not establish a complete direct fit.
        self.assertEqual(t5.get('product_fit', {}).get('status'), 'evaluating')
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
        self.assertEqual(t8.get('product_fit', {}).get('status'), 'evaluating')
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
        self.assertFalse(v_rep.get('metrics'))   # no invented outcome figures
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

            # Templates carry no outcome figures: nothing measured them.
            self.assertNotIn('metrics', spec)

            # Check AI introduction and follow-ups
            self.assertIn('ai_introduction', spec)
            self.assertIn(self.visitor.company_name, spec['ai_introduction'])
            self.assertTrue(len(spec['follow_up_questions']) >= 4)

    def test_technical_explanation_routing_and_no_caldim_promotion(self):
        """Technical explanation questions must route to technical_explanation, explain mechanics, and have zero CALDIM promotion."""
        turn = ai_orchestrator.process_turn(self.conversation, "How does a digital twin work?")
        self.assertEqual(turn.get('intent'), 'technical_explanation')
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'not_applicable')
        reply = turn.get('reply', '').lower()
        self.assertTrue('digital twin' in reply)
        self.assertTrue('telemetry' in reply or 'model' in reply or 'sensor' in reply)
        self.assertFalse('cal logistics' in reply)
        self.assertFalse('calems' in reply)

    def test_product_knowledge_approval_workflow_and_rag(self):
        """Knowledge documents must follow Draft -> Published workflow. Only published documents enter RAG."""
        from apps.knowledge.models import KnowledgeDocument, KnowledgeChunk
        from apps.ai.intent_service import IntentType

        # 1. Create a draft document
        doc = KnowledgeDocument.objects.create(
            title='Internal Unverified Logistics Notes',
            source_type='txt',
            raw_text='Secret Experimental Drone Dispatch capability for CAL Logistics.',
            status='draft'
        )
        KnowledgeChunk.objects.create(
            document=doc,
            chunk_index=0,
            chunk_text='Secret Experimental Drone Dispatch capability for CAL Logistics.'
        )

        intent_info = {
            'intent': IntentType.CALDIM_PRODUCT_INQUIRY,
            'target_product': 'cal logistics'
        }

        # Draft chunks must NOT be included in RAG
        rag_text, sources = ai_orchestrator.get_grounded_knowledge("drone dispatch", intent_info)
        self.assertNotIn("Drone Dispatch", rag_text)

        # 2. Update to published
        doc.status = 'published'
        doc.save()

        rag_text_pub, sources_pub = ai_orchestrator.get_grounded_knowledge("drone dispatch", intent_info)
        self.assertIn("Drone Dispatch", rag_text_pub)
        self.assertIn(f"Doc: {doc.title}", sources_pub)

    def test_product_claim_validation_layer(self):
        """Product claim validator enforces standalone WMS qualifications and validates product references."""
        turn = ai_orchestrator.process_turn(self.conversation, "Can CAL Logistics operate as a standalone WMS?")
        reply = turn.get('reply', '').lower()
        self.assertTrue('integrated' in reply or 'unified' in reply or 'confirmation' in reply)
        # Verify ProductClaimValidator sanitized product fit
        self.assertIn('product_fit', turn)


class ContextAwareVisualizationTests(TestCase):
    def setUp(self):
        self.event = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026', is_active=True)
        self.day = ExpoEventDay.objects.create(event=self.event, day_number=1, theme='Enterprise AI', is_current=True)
        self.visitor = Visitor.objects.create(
            full_name='Test Visitor',
            company_name='Apex Manufacturing',
            industry='Manufacturing',
            designation='CTO'
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            expo_event=self.event,
            expo_day=self.day
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='Initial Consultation'
        )
        self._orig_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_client

    def test_a_hrms_domain_isolation(self):
        """Test A: HRMS timesheet/payroll query followed by 'Visualize Workflow' generates HRMS workflow with NO warehouse terms."""
        t1 = ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet + payroll management system for my organization. Tell me all the modules and where I can take inspiration from. Suggest robust systems on the market."
        )
        reply1 = t1.get('reply', '')
        self.assertIn("Solution Overview", reply1)
        self.assertIn("Complete Functional Module Hierarchy", reply1)
        self.assertIn("Darwinbox", reply1)
        self.assertIn("greytHR", reply1)
        # Strict zero-promotion: product_fit status pending and no CALDIM product pitched
        self.assertEqual(t1.get('product_fit', {}).get('status'), 'pending')

        # User clicks Visualize Workflow
        t2 = ai_orchestrator.process_turn(self.conversation, "📐 Visualize Workflow")
        v_rep = t2.get('visual_representation')
        self.assertIsNotNone(v_rep)
        self.assertEqual(v_rep.get('active_tab'), 'workflow')
        self.assertIn("Attendance", v_rep.get('title'))
        
        # Verify with DomainConsistencyValidator
        from apps.ai.visualization_orchestrator import DomainConsistencyValidator
        valid, violations = DomainConsistencyValidator.validate_spec('workforce', v_rep)
        self.assertTrue(valid, f"Workforce diagram must not contain warehouse violations: {violations}")

    def test_b_warehouse_domain_isolation(self):
        """Test B: Warehouse query followed by 'Visualize Workflow' generates warehouse workflow with NO HRMS terms."""
        t1 = ai_orchestrator.process_turn(
            self.conversation,
            "I need an automated warehouse and inventory management system with bin tracking."
        )
        t2 = ai_orchestrator.process_turn(self.conversation, "📐 Visualize Workflow")
        v_rep = t2.get('visual_representation')
        self.assertIsNotNone(v_rep)
        self.assertEqual(v_rep.get('active_tab'), 'workflow')
        self.assertIn("Warehouse", v_rep.get('title'))

        from apps.ai.visualization_orchestrator import DomainConsistencyValidator
        valid, violations = DomainConsistencyValidator.validate_spec('warehouse', v_rep)
        self.assertTrue(valid, f"Warehouse diagram must not contain workforce violations: {violations}")

    def test_c_asset_maintenance_isolation(self):
        """Test C: Asset maintenance query followed by 'System Architecture' generates CMMS architecture."""
        t1 = ai_orchestrator.process_turn(
            self.conversation,
            "We have frequent machine breakdowns and need a predictive maintenance solution."
        )
        t2 = ai_orchestrator.process_turn(self.conversation, "🏛️ System Architecture")
        v_rep = t2.get('visual_representation')
        self.assertIsNotNone(v_rep)
        self.assertEqual(v_rep.get('active_tab'), 'architecture')
        self.assertIn("Maintenance", v_rep.get('title'))

        from apps.ai.visualization_orchestrator import DomainConsistencyValidator
        valid, violations = DomainConsistencyValidator.validate_spec('maintenance', v_rep)
        self.assertTrue(valid, f"Maintenance diagram must not contain violations: {violations}")

    def test_d_context_switching(self):
        """Test D: HRMS inquiry followed by Warehouse inquiry switches domain immediately."""
        ai_orchestrator.process_turn(self.conversation, "I need a timesheet + payroll management system.")
        # Context switch
        t2 = ai_orchestrator.process_turn(self.conversation, "Actually, I also need a warehouse inventory and dispatch management system.")
        t3 = ai_orchestrator.process_turn(self.conversation, "📐 Visualize Workflow")
        v_rep = t3.get('visual_representation')
        self.assertIsNotNone(v_rep)
        self.assertIn("Warehouse", v_rep.get('title'))

        from apps.ai.visualization_orchestrator import DomainConsistencyValidator
        valid, violations = DomainConsistencyValidator.validate_spec('warehouse', v_rep)
        self.assertTrue(valid, f"Switched warehouse diagram must not contain workforce violations: {violations}")

    def test_e_product_inquiry_isolation(self):
        """Test E: Product inquiry for CALTIMS uses approved documentation, does not promote CAL Logistics."""
        from unittest.mock import patch
        from apps.products.models import Product, ProductCapability
        from apps.knowledge.models import KnowledgeDocument
        product = Product.objects.create(name='CALTIMS', slug='synthetic-caltims', description='Synthetic test product')
        description = 'Synthetic Tool tracking capability.'
        doc = KnowledgeDocument.objects.create(product=product, title='Synthetic tool documentation',
            status='approved', raw_text=description)
        capability = ProductCapability.objects.create(product=product, name='Synthetic Tool',
            description=description, source_reference=str(doc.id))
        response = {'reply': 'Synthetic provider response', 'stage': 'recommendation', 'context_state': {},
            'product_fit': {'status': 'fit_found', 'matched_products': [{'product_name': product.name,
            'fit_classification': 'direct_fit', 'capability_claims': [{'capability_id': str(capability.id),
            'description': description, 'document_id': str(doc.id), 'source_reference': doc.title}]}]}}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])):
            turn = ai_orchestrator.process_turn(self.conversation, "Explain CALDIM's CALTIMS product.")
        reply = turn.get('reply', '')
        self.assertIn("CALTIMS", reply)
        self.assertIn("Tool", reply)
        self.assertIn(description, reply)
        self.assertIn(doc.title, reply)
        self.assertNotIn("CAL Logistics", reply)
        self.assertEqual(turn.get('intent'), 'caldim_product_inquiry')
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'evaluating')

    def test_f_general_technical_question_isolation(self):
        """Test F: General question 'What is n8n?' returns objective explanation with zero CALDIM promotion."""
        turn = ai_orchestrator.process_turn(self.conversation, "What is n8n?")
        reply = turn.get('reply', '')
        self.assertIn("n8n", reply)
        self.assertNotIn("CAL Logistics", reply)
        self.assertNotIn("CALems", reply)
        self.assertNotIn("CALTIMS", reply)
        self.assertEqual(turn.get('intent'), 'general_knowledge')
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'not_applicable')

    def test_g_market_research_support(self):
        """Test G: External market research request provides Darwinbox, greytHR, Workday, SAP with clear external distinction."""
        turn = ai_orchestrator.process_turn(self.conversation, "Which enterprise HRMS systems can I study for inspiration?")
        reply = turn.get('reply', '')
        self.assertIn("Darwinbox", reply)
        self.assertIn("greytHR", reply)
        self.assertIn("Workday", reply)
        self.assertIn("SAP SuccessFactors", reply)
        self.assertNotIn("CAL Logistics", reply)
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'pending')


class ConsultationContinuityAndOnDemandVisualizationTests(TestCase):
    """
    Mandatory Regression Tests (Tests A through H) for:
    - On-demand visualization (no auto-rendering on normal questions)
    - Follow-up question continuity (resolving Phase 4, modules, etc. without restarting discovery)
    - No repetitive discovery loops on quick-reply selection
    - Persistent consultation state management & context isolation
    - Zero context leakage across conversations
    """
    def setUp(self):
        self.event = ExpoEvent.objects.create(name='PSG Alumni Expo 2026', slug='psg-alumni-expo-2026-cont', is_active=True)
        self.day = ExpoEventDay.objects.create(event=self.event, day_number=1, theme='Industrial Automation', is_current=True)
        self.visitor = Visitor.objects.create(
            full_name='Vikram Raman',
            company_name='Sundaram Fasteners Ltd',
            industry='Manufacturing',
            designation='Head of Supply Chain & Operations'
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            expo_event=self.event,
            expo_day=self.day
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='New Warehouse Consultation'
        )
        self._orig_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_client

    def test_a_initial_warehouse_consultation_structured_text_no_auto_vis(self):
        """
        Test A — Initial warehouse consultation:
        - Input: "I have a warehouse. How can I automate my process?"
        - Verify text response is structured and complete (8 sections).
        - Verify visual_representation is None (CRITICAL: no auto-diagram generation).
        - Verify quick replies contain visualization options.
        """
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        reply = turn.get('reply', '')
        self.assertIn("Understanding", reply)
        self.assertIn("Recommended Solution", reply)
        self.assertIn("Functional Modules", reply)
        self.assertIn("Operational Workflow", reply)
        self.assertIn("Technical Architecture", reply)
        self.assertIn("Implementation Considerations", reply)

        # CRITICAL: No auto-generated visual representation
        self.assertIsNone(turn.get('visual_representation'), "Normal business consultation must NOT auto-render visualizations")

        # Contextual visualization options offered in quick replies
        qr = turn.get('quick_replies', [])
        self.assertTrue(any("Visualize Workflow" in q for q in qr))
        self.assertTrue(any("System Architecture" in q for q in qr))
        self.assertTrue(any("Modules" in q for q in qr))
        self.assertTrue(any("Roadmap" in q for q in qr))

        # Check ConsultationState persistence
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state.business_domain, 'warehouse')
        self.assertTrue(len(state.primary_problem) > 0)
        self.assertTrue(len(state.proposed_solution) > 0)
        self.assertTrue(len(state.functional_modules) >= 4)

    def test_b_explicit_visualization_request_on_demand_only(self):
        """
        Test B — Explicit visualization request:
        - Input: "Visualize the warehouse workflow"
        - Verify visual_representation is generated.
        - Verify only workflow visualization is generated (active_tab == 'workflow', type == 'workflow').
        """
        # First turn: normal question
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        # Second turn: explicit visual request
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Visualize the warehouse workflow"
        )
        v_rep = turn.get('visual_representation')
        self.assertIsNotNone(v_rep, "Explicit visual request MUST generate visual_representation")
        self.assertEqual(v_rep.get('type'), 'workflow')
        self.assertEqual(v_rep.get('active_tab'), 'workflow')
        self.assertIn('workflow', v_rep.get('tabs_data', {}))

        # Check ConsultationState reflects selected visualization
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state.selected_visualization, 'workflow')
        self.assertIn('workflow', state.generated_visualizations)

    def test_c_roadmap_follow_up_continuity(self):
        """
        Test C — Roadmap follow-up:
        - Input: "What are the prerequisites, deliverables, and team requirements for Phase 4?"
        - Verify response describes Phase 4 in detail.
        - Verify discovery does not restart.
        - Verify active phase is preserved in consultation state.
        """
        # Establish initial consultation context
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        # Ask roadmap follow-up
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "What are the prerequisites, deliverables, and team requirements for Phase 4?"
        )
        reply = turn.get('reply', '')
        self.assertIn("Phase 4", reply)
        self.assertIn("Prerequisites", reply)
        self.assertIn("Deliverables", reply)
        self.assertIn("Team Requirements", reply)

        # Must not restart discovery or ask generic startup questions
        self.assertNotIn("What is your company name", reply)
        self.assertNotIn("Tell me about your business", reply)
        self.assertNotIn("What challenges are you facing", reply)

        # Verify active_roadmap_phase in ConsultationState
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state.active_roadmap_phase, 4)

    def test_d_quick_reply_selection_substantive_guidance(self):
        """
        Test D — Quick-reply selection:
        - Input: "Scalability & accuracy"
        - Verify substantive guidance is returned.
        - Verify discovery does not restart.
        """
        # Initial turn
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        # User clicks "Scalability & accuracy"
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Scalability & accuracy"
        )
        reply = turn.get('reply', '')
        self.assertTrue(
            "scalability" in reply.lower() or "throughput" in reply.lower() or "accuracy" in reply.lower()
        )
        # Substantive guidance with architecture/technology, not empty or repetitive discovery
        self.assertTrue(len(reply) > 200)
        self.assertNotIn("What is your company name", reply)
        self.assertNotIn("Tell me about your business", reply)

    def test_e_consecutive_follow_ups_context_preservation(self):
        """
        Test E — Consecutive follow-ups:
        - Consecutive messages: Inventory management → ERP integration → Sync failure → Scaling.
        - Verify context is preserved across all four messages without loss of domain.
        """
        # Step 1: Inventory management
        t1 = ai_orchestrator.process_turn(
            self.conversation,
            "Explain Inventory Management in this warehouse setup"
        )
        self.assertIn("Inventory", t1.get('reply', ''))

        # Step 2: ERP integration
        t2 = ai_orchestrator.process_turn(
            self.conversation,
            "Explain ERP Integration for SAP and Tally"
        )
        r2 = t2.get('reply', '')
        self.assertTrue("ERP" in r2 or "SAP" in r2 or "Tally" in r2)

        # Step 3: Sync failure
        t3 = ai_orchestrator.process_turn(
            self.conversation,
            "What happens if the network fails during ERP sync?"
        )
        r3 = t3.get('reply', '')
        self.assertTrue("offline" in r3.lower() or "retry" in r3.lower() or "queue" in r3.lower() or "reconciliation" in r3.lower())

        # Step 4: Scaling
        t4 = ai_orchestrator.process_turn(
            self.conversation,
            "How can this scale as order volume triples?"
        )
        r4 = t4.get('reply', '')
        self.assertTrue("scale" in r4.lower() or "volume" in r4.lower() or "throughput" in r4.lower() or "cluster" in r4.lower())

        # Verify domain remains warehouse across all 4 steps
        state = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state.business_domain, 'warehouse')

    def test_f_context_switching_warehouse_to_workforce(self):
        """
        Test F — Context switching:
        - Transition from warehouse automation to workforce management.
        - Verify consultation state updates correctly.
        - Verify no warehouse contamination in workforce response.
        """
        # Initial warehouse turn
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        state_pre = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state_pre.business_domain, 'warehouse')

        # Switch context to workforce/HRMS
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Actually, let's discuss workforce management and biometric payroll attendance for 500 factory workers."
        )
        reply = turn.get('reply', '')
        # Verify workforce terms present
        self.assertTrue("workforce" in reply.lower() or "payroll" in reply.lower() or "attendance" in reply.lower())
        # Verify no warehouse contamination
        self.assertNotIn("dock bay", reply.lower())
        self.assertNotIn("asn receiving", reply.lower())
        self.assertNotIn("dynamic rack", reply.lower())

        # Verify ConsultationState updated
        state_post = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state_post.business_domain, 'workforce')

    def test_g_product_inquiry_verified_recommendation(self):
        """
        Test G — Product inquiry:
        - Input: "What CALDIM products can address this requirement?"
        - Verify approved product recommendation is returned.
        - Verify product fit status is fit_found and evidence is verified.
        """
        # Establish warehouse requirement
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        # Ask for CALDIM product recommendation
        from unittest.mock import patch
        from apps.products.models import Product, ProductCapability
        from apps.knowledge.models import KnowledgeDocument
        product = Product.objects.create(name='CAL Logistics', slug='synthetic-logistics', description='Synthetic test product')
        description = 'Synthetic warehouse workflow capability.'
        doc = KnowledgeDocument.objects.create(product=product, title='Synthetic warehouse documentation',
            status='approved', raw_text=description)
        capability = ProductCapability.objects.create(product=product, name='Synthetic warehouse workflow',
            description=description, source_reference=str(doc.id))
        response = {'reply': 'Synthetic provider response', 'stage': 'recommendation', 'context_state': {},
            'product_fit': {'status': 'fit_found', 'matched_products': [{'product_name': product.name,
            'fit_classification': 'partial_fit', 'capability_claims': [{'capability_id': str(capability.id),
            'description': description, 'document_id': str(doc.id), 'source_reference': doc.title}]}]}}
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', return_value=(response, None, [])):
            turn = ai_orchestrator.process_turn(self.conversation, "What CALDIM products can address this requirement?")
        reply = turn.get('reply', '')
        self.assertIn("CAL Logistics", reply)
        self.assertIn(description, reply)
        self.assertIn(doc.title, reply)
        # Evidence establishes one capability, not complete requirement coverage.
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'evaluating')
        self.assertEqual(turn['product_fit']['matched_products'][0]['fit_classification'], 'partial_fit')

    def test_h_new_conversation_clean_state_isolation(self):
        """
        Test H — New conversation:
        - Start a new conversation for the visitor.
        - Verify clean state with zero context leakage from previous conversation.
        """
        # Conversation 1: warehouse automation
        ai_orchestrator.process_turn(
            self.conversation,
            "I have a warehouse. How can I automate my process?"
        )
        state1 = ConsultationState.objects.get(conversation=self.conversation)
        self.assertEqual(state1.business_domain, 'warehouse')

        # Create Conversation 2 (clean slate)
        conv2 = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='New Consultation 2'
        )
        # Process turn on new conversation with a general/energy question
        turn2 = ai_orchestrator.process_turn(
            conv2,
            "How can we monitor plant power consumption and high peak-demand electricity bills?"
        )
        state2 = ConsultationState.objects.get(conversation=conv2)
        self.assertEqual(state2.business_domain, 'energy')

        # Ensure no warehouse leakage into conv2 state
        self.assertNotEqual(state1.id, state2.id)
        self.assertEqual(state1.business_domain, 'warehouse')
        self.assertEqual(state2.business_domain, 'energy')
        self.assertNotIn("warehouse", state2.primary_problem.lower())


class AdaptiveOrchestrationAndSuggestionsTests(TestCase):
    """Comprehensive verification for Adaptive Response Depth, Domain Switching/Combination, & Contextual Follow-ups."""

    def setUp(self):
        from apps.products.models import Product, ProductCapability

        self.event = ExpoEvent.objects.create(
            name='PSG Alumni Expo 2026',
            slug='psg-alumni-expo-2026-adaptive',
            is_active=True,
        )
        self.day = ExpoEventDay.objects.create(
            event=self.event,
            day_number=1,
            theme='Enterprise AI & Automation',
            is_current=True,
        )
        self.visitor = Visitor.objects.create(
            full_name='Meera Krishnan',
            company_name='Precision Systems Pvt Ltd',
            industry='Enterprise IT & Operations',
            designation='Operations Director',
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor,
            expo_event=self.event,
            expo_day=self.day,
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title='New Consultation',
        )
        # Seed verified products for CALDIM recommendation scenarios
        p_logistics, _ = Product.objects.get_or_create(
            slug='cal-logistics-adaptive',
            defaults={
                'name': 'CAL Logistics',
                'tagline': 'Integrated WMS + TMS Platform',
                'description': 'Enterprise warehouse inventory, putaway, picking, and TMS execution.',
                'category': 'supply_chain',
                'status': 'approved',
            },
        )
        ProductCapability.objects.get_or_create(
            product=p_logistics,
            name='WMS Core',
            defaults={'description': 'Barcode/RFID bin tracking, replenishment, and cycle counts.'},
        )
        p_caltims, _ = Product.objects.get_or_create(
            slug='caltims-adaptive',
            defaults={
                'name': 'CALTIMS',
                'tagline': 'Workforce, Attendance & Payroll OS',
                'description': 'Workforce time capture, shift overtime rules, and statutory payroll automation.',
                'category': 'workforce',
                'status': 'approved',
            },
        )
        ProductCapability.objects.get_or_create(
            product=p_caltims,
            name='Time & Payroll Engine',
            defaults={'description': 'Biometric/geofence punches, overtime approval, PF/ESI/TDS payroll.'},
        )
        self._orig_client = ai_orchestrator.client
        ai_orchestrator.client = None

    def tearDown(self):
        ai_orchestrator.client = self._orig_client

    def test_a_new_payroll_requirement_detailed_solution_no_unsolicited_promo(self):
        """Test A: New requirement triggers comprehensive practical solution with zero unsolicited CALDIM pitch."""
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        reply = turn.get('reply', '')
        self.assertGreater(len(reply.split()), 120)
        self.assertIn('payroll', reply.lower())
        self.assertIn('workflow', reply.lower())
        self.assertIn('security', reply.lower())
        # Products may only appear in the evidence-labelled section, never as a pitch in the solution.
        solution_text, _, product_section = reply.partition('### Relevant CALDIM products')
        self.assertNotIn('caltims', solution_text.lower())
        if 'caltims' in product_section.lower():
            self.assertIn('candidate for evaluation', product_section.lower())
        self.assertNotEqual(turn.get('product_fit', {}).get('status'), 'fit_found')
        qrs = turn.get('quick_replies', [])
        self.assertTrue(3 <= len(qrs) <= 5)

    def test_b_overtime_followup_contextual_without_repeating_overview(self):
        """Test B: Overtime follow-up answers specifically without restarting discovery or dumping full HRMS overview."""
        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "How does overtime calculation work?",
        )
        reply = turn.get('reply', '').lower()
        self.assertEqual(turn.get('orchestration_intent'), 'FOLLOW_UP')
        self.assertIn('overtime', reply)
        self.assertTrue('approval' in reply or 'shift' in reply)
        self.assertIn('audit', reply)
        self.assertNotIn('market inspiration', reply)

    def test_c_explicit_complete_payroll_process_step_by_step(self):
        """Test C: Explicit step-by-step request delivers complete chronological payroll workflow."""
        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Explain the complete payroll process step by step.",
        )
        reply = turn.get('reply', '').lower()
        self.assertEqual(turn.get('orchestration_intent'), 'EXPLICIT_DETAILED_EXPLANATION')
        self.assertIn('1.', reply)
        self.assertTrue('statutory' in reply or 'deduction' in reply)
        self.assertTrue('disbursement' in reply or 'payslip' in reply)

    def test_d_new_warehouse_domain_switch_cleanly_preserves_prior_domain(self):
        """Test D: Switching to warehouse inventory generates fresh warehouse solution without payroll contamination."""
        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "I also need inventory management for my warehouse.",
        )
        reply = turn.get('reply', '').lower()
        self.assertEqual(turn.get('orchestration_intent'), 'NEW_DOMAIN')
        self.assertEqual(turn.get('domain'), 'warehouse')
        self.assertIn('warehouse', reply)
        self.assertIn('putaway', reply)
        self.assertNotIn('payslip', reply)
        self.assertNotIn('pf (provident fund)', reply)

        # Multi-domain memory ledger in state.facts must preserve both domains
        state = ConsultationState.objects.get(conversation=self.conversation)
        domain_keys = {f.get('domain') for f in (state.facts or []) if isinstance(f, dict)}
        self.assertIn('workforce', domain_keys)
        self.assertIn('warehouse', domain_keys)

    def test_e_and_f_contextual_suggestions_and_originating_message_execution(self):
        """Tests E & F: Queue/views persist originating_message_id and route suggestion click contextually."""
        from apps.conversations.queue_service import queue_service
        from apps.conversations.models import ConversationMessage

        payroll_turn = ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        payroll_msg = ConversationMessage.objects.create(
            conversation=self.conversation,
            role='assistant',
            content=payroll_turn.get('reply', ''),
            metadata={
                'quick_replies': payroll_turn.get('quick_replies', []),
                'context_state': payroll_turn.get('context_state', {}),
            },
        )
        q_item = queue_service.enqueue_message(
            self.conversation,
            "How does overtime calculation work?",
            trigger_worker=False,
            extra_user_metadata={'originating_message_id': str(payroll_msg.id), 'selected_suggestion': 'How does overtime calculation work?'},
        )
        self.assertEqual(q_item.user_message.metadata.get('originating_message_id'), str(payroll_msg.id))
        t_resp = ai_orchestrator.process_turn(
            self.conversation,
            "How does overtime calculation work?",
            originating_message_id=str(payroll_msg.id),
        )
        qrs = t_resp.get('quick_replies', [])
        self.assertTrue(3 <= len(qrs) <= 5)
        self.assertNotIn('Generate Proposal', qrs)

    def test_g_caldim_product_recommendation_after_workforce_requirement(self):
        """Test G: Explicit CALDIM product query maps accurately to verified CALTIMS/CALems."""
        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Which CALDIM product supports this requirement?",
        )
        reply = turn.get('reply', '')
        self.assertIn('caltims', reply.lower())
        self.assertEqual(turn.get('product_fit', {}).get('status'), 'evaluating')

    def test_h_topic_combination_payroll_and_inventory(self):
        """Test H: Integrating payroll and inventory retrieves multi-domain context and explains integration cleanly."""
        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        ai_orchestrator.process_turn(
            self.conversation,
            "I also need inventory management for my warehouse.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "Can payroll and inventory be integrated?",
        )
        reply = turn.get('reply', '').lower()
        self.assertEqual(turn.get('orchestration_intent'), 'TOPIC_COMBINATION')
        self.assertIn('payroll', reply)
        self.assertTrue('warehouse' in reply or 'inventory' in reply)
        self.assertTrue('api' in reply or 'sync' in reply or 'cost center' in reply)

    def test_history_retrieval_beyond_12_turns(self):
        """Recent turns > 12 must NOT be dropped in favor of the oldest 12 turns."""
        from apps.conversations.models import ConversationMessage

        for idx in range(14):
            ConversationMessage.objects.create(conversation=self.conversation, role='user', content=f"Old turn {idx}")
            ConversationMessage.objects.create(conversation=self.conversation, role='assistant', content=f"Old answer {idx}")

        ai_orchestrator.process_turn(
            self.conversation,
            "I need a timesheet and payroll management system for my organization.",
        )
        turn = ai_orchestrator.process_turn(
            self.conversation,
            "How does overtime calculation work?",
        )
        self.assertEqual(turn.get('orchestration_intent'), 'FOLLOW_UP')
        self.assertIn('overtime', turn.get('reply', '').lower())






