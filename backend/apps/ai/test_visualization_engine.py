"""
CAL SmartAssist — Advanced Dynamic Visualization Engine Test Suite
Tests all six primary visualization categories (Workflow, Architecture, Modules,
Features, Use Cases, Roadmap), evidence validation, dynamic context injection,
and conversation persistence.
"""

from django.test import TestCase
from apps.visitors.models import Visitor
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from apps.diagrams.models import GeneratedDiagram
from apps.ai.visualization_orchestrator import (
    VisualizationOrchestrator,
    IntentResolver,
    ConversationContextResolver,
    EvidenceValidator,
    StructuredDiagramGenerator
)
from apps.ai.solution_presentation import build_solution_presentation


class DynamicVisualizationEngineTests(TestCase):
    def setUp(self):
        self.visitor = Visitor.objects.create(
            full_name="Rajesh Sharma",
            company_name="Sharma Global Manufacturing",
            designation="VP Supply Chain & Operations",
            industry="Automotive & Heavy Manufacturing"
        )
        self.session = VisitorSession.objects.create(
            visitor=self.visitor
        )
        self.conversation = Conversation.objects.create(
            visitor=self.visitor,
            session=self.session,
            title="Warehouse Inventory & Logistics Consultation"
        )

    def test_01_intent_resolution_selective_triggering(self):
        """Verify that simple questions do not trigger diagrams, while solution/process queries do."""
        # Simple conversation queries -> should NOT visualize
        should_vis, _ = IntentResolver.should_visualize("Hello, good morning", stage='discovery')
        self.assertFalse(should_vis)
        should_vis, _ = IntentResolver.should_visualize("Who are you?", stage='discovery')
        self.assertFalse(should_vis)

        # Solution / Process queries -> SHOULD visualize
        should_vis, v_type = IntentResolver.should_visualize("Can you visualize the workflow for our dock receiving?")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'workflow')

        should_vis, v_type = IntentResolver.should_visualize("Show me the multi-tier system architecture diagram")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'architecture')

        should_vis, v_type = IntentResolver.should_visualize("Give me the module breakdown hierarchy")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'modules')

        should_vis, v_type = IntentResolver.should_visualize("What are the key features and capabilities?")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'features')

        should_vis, v_type = IntentResolver.should_visualize("What are the use cases for our plant supervisors?")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'use_cases')

        should_vis, v_type = IntentResolver.should_visualize("What is the implementation roadmap and timeline?")
        self.assertTrue(should_vis)
        self.assertEqual(v_type, 'roadmap')

    def test_02_dynamic_context_injection(self):
        """Verify visitor company, industry, touchpoints and ERP are dynamically woven into visuals."""
        ConversationMessage.objects.create(
            conversation=self.conversation,
            role='user',
            content="We have barcode scanners and our ERP is SAP S/4HANA. We need automated PO verification."
        )

        ctx = ConversationContextResolver.resolve_context(
            self.visitor,
            self.conversation,
            user_message="Show our warehouse workflow and architecture."
        )

        self.assertEqual(ctx['company_name'], "Sharma Global Manufacturing")
        self.assertEqual(ctx['domain_key'], 'warehouse')
        self.assertIn("Rugged Handheld Barcode Scanners", ctx['touchpoints'])
        self.assertIn("SAP S/4HANA ERP", ctx['external_systems'])

    def test_03_category_a_workflow_validation(self):
        """Category A: Sequential flow, decision gates, exception paths, and detailed node specifications."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Show me the warehouse workflow",
            requested_type='workflow'
        )

        self.assertTrue(spec['should_generate'])
        self.assertIn('tabs_data', spec)
        wf = spec['tabs_data']['workflow']

        self.assertEqual(wf['type'], 'workflow')
        self.assertEqual(wf['format'], 'mermaid')
        self.assertTrue(len(wf['mermaid_code']) > 50)
        self.assertIn('flowchart TD', wf['mermaid_code'])

        # Verify decision gate and exception routing in Mermaid
        self.assertIn('QC Inspection Gate', wf['mermaid_code'])
        self.assertIn('Quarantine', wf['mermaid_code'])

        # Verify node specifications
        nodes = wf['nodes']
        self.assertTrue(len(nodes) >= 5)
        node_ids = [n['id'] for n in nodes]
        self.assertIn('A', node_ids)
        self.assertIn('D', node_ids) # Decision gate

        # Check node fields
        qc_gate = next(n for n in nodes if n['id'] == 'D')
        self.assertIn('condition', qc_gate)
        self.assertIn('inputs', qc_gate)
        self.assertIn('outputs', qc_gate)
        self.assertIn('operation', qc_gate)

    def test_04_category_b_system_architecture_validation(self):
        """Category B: Enterprise 5-tier architecture, layers, components, and topology."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Show system architecture",
            requested_type='architecture'
        )

        arch = spec['tabs_data']['architecture']
        self.assertEqual(arch['type'], 'architecture')
        self.assertTrue(len(arch['mermaid_code']) > 50)
        self.assertIn('subgraph Layer1', arch['mermaid_code'])
        self.assertIn('subgraph Layer5', arch['mermaid_code'])

        # Check 5 architectural layers
        layers = arch['layers']
        self.assertEqual(len(layers), 5)
        layer_names = [l['name'] for l in layers]
        self.assertTrue(any('Touchpoints' in name for name in layer_names))
        self.assertTrue(any('Gateway' in name for name in layer_names))
        self.assertTrue(any('Engines' in name for name in layer_names))
        self.assertTrue(any('Storage' in name for name in layer_names))
        self.assertTrue(any('External' in name for name in layer_names))

        # Check items inside layers
        for layer in layers:
            self.assertTrue(len(layer['items']) >= 3)

    def test_05_category_c_modules_hierarchy_validation(self):
        """Category C: Dynamic module hierarchies with pillars, submodules, and standalone statuses."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Show module breakdown",
            requested_type='modules'
        )

        mod = spec['tabs_data']['modules']
        self.assertEqual(mod['type'], 'modules')
        self.assertEqual(mod['format'], 'tree')

        pillars = mod['pillars']
        self.assertTrue(len(pillars) >= 3)
        pillar_ids = [p['id'] for p in pillars]
        self.assertIn('wms', pillar_ids)
        self.assertIn('tms', pillar_ids)
        self.assertIn('quality', pillar_ids)
        self.assertIn('foundation', pillar_ids)

        for pillar in pillars:
            self.assertTrue(len(pillar['name']) > 0)
            self.assertTrue(len(pillar['submodules']) >= 2)
            for sub in pillar['submodules']:
                self.assertIn('name', sub)
                self.assertIn('details', sub)
                self.assertIn('standalone', sub)

    def test_06_category_d_features_presentation_validation(self):
        """Category D: Structured capability cards with inputs, outputs, and dependencies."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Show features and capabilities",
            requested_type='features'
        )

        feat = spec['tabs_data']['features']
        self.assertEqual(feat['type'], 'features')
        self.assertEqual(feat['format'], 'cards')

        groups = feat['feature_groups']
        self.assertTrue(len(groups) >= 2)

        total_features = 0
        for group in groups:
            self.assertTrue(len(group['category']) > 0)
            self.assertTrue(len(group['features']) >= 1)
            for f in group['features']:
                total_features += 1
                self.assertIn('name', f)
                self.assertIn('purpose', f)
                self.assertIn('module', f)
                self.assertIn('inputs', f)
                self.assertIn('outputs', f)

        self.assertTrue(total_features >= 4)

    def test_07_category_e_use_cases_validation(self):
        """Category E: Role-based scenarios with actors, problems, proposed solutions, and outcomes."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="What are the use cases?",
            requested_type='use_cases'
        )

        uc = spec['tabs_data']['use_cases']
        self.assertEqual(uc['type'], 'use_cases')
        self.assertEqual(uc['format'], 'scenarios')

        scenarios = uc['scenarios']
        self.assertTrue(len(scenarios) >= 2)
        for s in scenarios:
            self.assertIn('actor', s)
            self.assertIn('existing_problem', s)
            self.assertIn('proposed_process', s)
            self.assertIn('system_interaction', s)
            self.assertIn('expected_outcome', s)

    def test_08_category_f_roadmap_and_estimate_guard(self):
        """Category F: Phased implementation roadmap with strict estimate guarding (never marked completed)."""
        spec = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Show implementation roadmap",
            requested_type='roadmap'
        )

        rm = spec['tabs_data']['roadmap']
        self.assertEqual(rm['type'], 'roadmap')
        self.assertEqual(rm['format'], 'roadmap')

        phases = rm['phases']
        self.assertEqual(len(phases), 4)

        for phase in phases:
            self.assertIn('phase_number', phase)
            self.assertIn('name', phase)
            self.assertIn('duration', phase)
            # Duration must explicitly state Estimated
            self.assertIn('(Estimated)', phase['duration'])
            # Status must NEVER be completed on estimated roadmap
            self.assertNotEqual(phase.get('status'), 'completed')
            self.assertEqual(phase.get('status'), 'planned')
            # Check activities and deliverables
            self.assertTrue(len(phase['activities']) >= 2)
            self.assertTrue(len(phase['deliverables']) >= 2)

    def test_09_evidence_grounding_tags(self):
        """Verify strict evidence tagging between verified product vs proposed solution."""
        # General consultation -> Proposed Solution
        spec_consult = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Propose a custom logistics workflow",
            is_product_inquiry=False
        )
        self.assertEqual(spec_consult['evidence_badge'], 'Proposed Solution Architecture')
        self.assertFalse(spec_consult['is_verified'])

        # A product inquiry gets the same template, so it must not be labelled verified either.
        spec_product = VisualizationOrchestrator.orchestrate(
            self.visitor,
            self.conversation,
            user_message="Tell me about CAL Logistics capabilities",
            is_product_inquiry=True
        )
        self.assertEqual(spec_product['evidence_badge'], 'Proposed Solution Architecture')
        self.assertFalse(spec_product['is_verified'])
        self.assertNotIn('Official Documentation', str(spec_product))

    def test_09b_templates_carry_no_figures_or_product_recommendations(self):
        for domain_message in ('warehouse inventory', 'payroll attendance', 'machine maintenance', 'energy meters'):
            for requested in ('workflow', 'comparison', 'use_cases', 'modules', 'architecture', 'features'):
                spec = VisualizationOrchestrator.orchestrate(self.visitor, self.conversation,
                                                             user_message=domain_message, requested_type=requested)
                for key in ('metrics', 'key_highlights', 'recommended_approach'):
                    self.assertNotIn(key, spec)
                text = str(spec)
                self.assertNotRegex(text, r'\d+(\.\d+)?%|(?i:sub-?(milli)?(second|minute)|high-throughput)|(?i:guarantees|verified capabilit|realized performance|high-availability|24/7)|0\.3 ?s|CAL (Logistics|Workforce|Track|EMS)')

    def test_10_persistence_and_conversation_isolation(self):
        """Verify visualization specifications persist in GeneratedDiagram and do not leak."""
        conv_a = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Plant A")
        conv_b = Conversation.objects.create(visitor=self.visitor, session=self.session, title="Plant B")

        spec_a = VisualizationOrchestrator.orchestrate(self.visitor, conv_a, "Warehouse workflow")
        GeneratedDiagram.objects.create(
            conversation=conv_a,
            diagram_type='workflow',
            title=spec_a['title'],
            specification=spec_a
        )

        spec_b = VisualizationOrchestrator.orchestrate(self.visitor, conv_b, "HR attendance workflow")
        GeneratedDiagram.objects.create(
            conversation=conv_b,
            diagram_type='workflow',
            title=spec_b['title'],
            specification=spec_b
        )

        diags_a = GeneratedDiagram.objects.filter(conversation=conv_a)
        diags_b = GeneratedDiagram.objects.filter(conversation=conv_b)

        self.assertEqual(diags_a.count(), 1)
        self.assertEqual(diags_b.count(), 1)
        self.assertNotEqual(diags_a.first().title, diags_b.first().title)
