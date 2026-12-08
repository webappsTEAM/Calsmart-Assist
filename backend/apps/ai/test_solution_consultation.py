"""General consultation intelligence and evidence-based product recommendation (S01–S15).

Products, documents and evidence are synthetic and deliberately carry invented
names so the acceptance criteria are about the pipeline (requirement →
retrieval → evidence → classification → staged result → persistence → API),
not about any real catalog entry. The provider is never called: scenarios run
either offline (no client) or with a mocked provider response.
"""
import re
from unittest.mock import patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.ai.business_requirements import understand_message
from apps.ai.service import ai_orchestrator
from apps.ai.solution_recommendation import evaluate, speech
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.products.evidence import document_checksum, extract_passage, validate_proposal
from apps.products.models import CapabilityEvidence, Product, ProductCapability
from apps.recommendations.models import ProductRecommendation
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

PEOPLE_DOC = (
    '# PeopleDesk\n\n## Overview\nPeopleDesk is a workforce platform for growing companies.\n\n## Key Modules\n'
    '### Employee Master\n'
    '* Maintains employee records with department, designation and reporting manager.\n'
    '### Timesheet Entry\n'
    '* Employees log daily timesheet hours against projects and submit them for manager approval.\n'
    '### Leave Requests\n'
    '* Leave applications are routed to the reporting manager and balances are updated on approval.\n'
    '### Attendance Register\n'
    '* Daily attendance is recorded with check-in and check-out times.\n')
STOCK_DOC = (
    '# StockFlow\n\n## Overview\nStockFlow is an inventory platform for growing companies.\n\n## Key Modules\n'
    '### Stock Register\n'
    '* Tracks inventory stock levels for every item and warehouse location.\n'
    '### Warehouse Transfers\n'
    '* Moves stock between warehouse locations with goods receipt and issue records.\n')
STEEL_DOC = (
    '# BeamCount\n\n## Overview\nBeamCount is a steel estimation tool for fabricators.\n\n## Key Modules\n'
    '### Steel Weight Calculation\n'
    '* Calculates steel weight from section sizes and member lengths for structural estimates.\n'
    '### Estimate Reports\n'
    '* Produces estimate reports for steel quantities.\n')
ASSET_DOC = (
    '# KeepTrack\n\n## Overview\nKeepTrack is an asset platform for growing companies.\n\n## Key Modules\n'
    '### Asset Register\n'
    '* Records every asset with location, custodian and purchase details.\n'
    '### Preventive Maintenance\n'
    '* Schedules preventive maintenance and records breakdown repairs as work orders.\n')

MARKDOWN = re.compile(r'(^#|\|\s*-|\*\*|^\s*[-*] )', re.M)
PRODUCT_NAMES = ('PeopleDesk', 'StockFlow', 'TenderBuy', 'BeamCount', 'KeepTrack')


class SolutionFixture(TestCase):
    def setUp(self):
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        self.people = self.product('PeopleDesk', 'Workforce Management', PEOPLE_DOC,
                                   'Employee administration and workforce tracking for growing teams.',
                                   ['Scattered employee records'])
        # Approved evidence: employee, timesheet, leave, attendance (no payroll anywhere).
        for name, anchor in (('Employee Master', '* Maintains employee records'),
                             ('Timesheet Entry', '* Employees log daily timesheet'),
                             ('Leave Requests', '* Leave applications are routed'),
                             ('Attendance Register', '* Daily attendance is recorded')):
            self.approve(self.people, self.people_doc, name, anchor)
        # Documented only (published document, no approved evidence).
        self.stock = self.product('StockFlow', 'Inventory Management', STOCK_DOC,
                                  'Inventory and warehouse stock control.', ['Stock mismatches'])
        ProductCapability.objects.create(product=self.stock, name='Stock Register', description='Unreviewed.')
        self.steel = self.product('BeamCount', 'Engineering Estimation', STEEL_DOC,
                                  'Steel estimation for fabricators.', ['Slow steel estimates'])
        self.asset = self.product('KeepTrack', 'Asset Management', ASSET_DOC,
                                  'Asset lifecycle and maintenance tracking.', ['Untracked assets'])
        # Catalog only: no published document at all.
        self.buy = Product.objects.create(
            name='TenderBuy', slug='tenderbuy', category='Procurement',
            description='Purchase order and supplier management for manufacturers.',
            supported_problems=['Manual purchase order approvals', 'Supplier follow-up'])
        ProductCapability.objects.create(product=self.buy, name='Purchase Order Approval', description='Catalog text.')
        ProductCapability.objects.create(product=self.buy, name='Supplier Register', description='Catalog text.')
        self.visitor = Visitor.objects.create(full_name='Synthetic Visitor', company_name='Example Co')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conversation = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def tearDown(self):
        ai_orchestrator.client = self._client

    def product(self, name, category, doc_text, description, problems):
        product = Product.objects.create(name=name, slug=name.lower(), category=category, description=description,
                                         supported_problems=problems)
        doc = KnowledgeDocument.objects.create(product=product, title=f'{name} Overview', status='published',
                                               raw_text=doc_text)
        KnowledgeChunk.objects.create(document=doc, chunk_index=0, chunk_text=doc_text)
        setattr(self, f'{name.lower()}_doc', doc)
        if name == 'PeopleDesk':
            self.people_doc = doc
        return product

    def approve(self, product, doc, name, anchor):
        cap = ProductCapability.objects.create(product=product, name=name, description='Seed paraphrase.',
                                               is_verified=True)
        excerpt = extract_passage(doc.raw_text, anchor)
        validate_proposal(cap, doc, excerpt)
        CapabilityEvidence.objects.create(capability=cap, document=doc, excerpt=excerpt, section='Module',
                                          document_checksum=document_checksum(doc.raw_text), status='approved',
                                          prepared_by='synthetic_test')
        return cap

    # -- real queue path ------------------------------------------------------------------------
    def ask(self, text):
        queue_service.enqueue_message(self.conversation, text, trigger_worker=False)
        queue_service.process_conversation_queue(str(self.conversation.id))
        return ConversationMessage.objects.filter(conversation=self.conversation, role='assistant').latest('created_at')

    @staticmethod
    def cards(message):
        return {c['product_name']: c for c in (message.metadata or {}).get('solution_recommendations') or []}

    @staticmethod
    def requirements(message):
        plan = (message.metadata or {}).get('solution_plan') or {}
        return [r['id'] for r in plan.get('requirements') or []]


class ScenarioTests(SolutionFixture):
    def test_s01_employee_and_timesheet_with_typos_recommends_confirmed_fit(self):
        reply = self.ask('i want to knw abt timesheet and also i want to maintan employee')
        cards = self.cards(reply)
        self.assertIn('PeopleDesk', cards)
        self.assertEqual(cards['PeopleDesk']['suitability'], 'confirmed_fit')
        self.assertEqual({r['id'] for r in cards['PeopleDesk']['requirements']}, {'employee_management', 'timesheet'})
        self.assertTrue(all(r['level'] == 'approved' for r in cards['PeopleDesk']['requirements']))
        self.assertNotIn('StockFlow', cards)
        self.assertNotIn('BeamCount', cards)
        for part in ('you need help with', 'What would help is', '**For example**', 'CALDIM solution'):
            self.assertIn(part, reply.content)
        self.assertNotIn('|', reply.content)                                 # no table unless comparing
        self.assertNotIn('payroll', ' '.join(self.requirements(reply)))      # never assumed
        self.assertNotRegex(reply.content, r'\d+\s?%')                       # no match percentages / ROI
        rec = ProductRecommendation.objects.get(conversation=self.conversation, product=self.people)
        self.assertEqual(rec.fit_classification, 'direct_fit')

    def test_s02_attendance_leave_payroll_is_partial_with_payroll_missing(self):
        reply = self.ask('We need attendance, leave and payroll for our employees')
        card = self.cards(reply)['PeopleDesk']
        self.assertEqual(card['suitability'], 'partial_fit')
        self.assertTrue(any('Payroll' in m for m in card['missing']))
        self.assertIn('payroll', self.requirements(reply))

    def test_s03_stock_and_warehouse_is_candidate_from_documentation(self):
        reply = self.ask('We struggle to manage stock across our warehouse')
        cards = self.cards(reply)
        self.assertEqual(list(cards), ['StockFlow'])
        self.assertEqual(cards['StockFlow']['suitability'], 'candidate')
        self.assertTrue(any('not yet been reviewed' in m for m in cards['StockFlow']['missing']))
        self.assertIn('Our team can confirm', reply.content)                  # uncertainty stays visible
        self.assertNotIn('Candidate for evaluation', reply.content)           # internal label stays internal
        rec = ProductRecommendation.objects.get(conversation=self.conversation, product=self.stock)
        self.assertEqual(rec.fit_classification, 'insufficient_documentation')
        self.assertTrue(rec.requires_staff_review)

    def test_s04_purchase_orders_and_suppliers_uses_catalog_only_candidate(self):
        cards = self.cards(self.ask('Our purchase orders and supplier follow-ups are all manual'))
        self.assertIn('TenderBuy', cards)
        self.assertEqual(cards['TenderBuy']['suitability'], 'candidate')
        self.assertNotIn('PeopleDesk', cards)

    def test_s05_assets_and_maintenance(self):
        cards = self.cards(self.ask('I need to track company assets and their maintenance'))
        self.assertIn('KeepTrack', cards)
        self.assertEqual({r['id'] for r in cards['KeepTrack']['requirements']}, {'asset_management', 'maintenance'})

    def test_s06_steel_weight_estimates(self):
        cards = self.cards(self.ask('We need software to calculate steel weight for our estimates'))
        self.assertIn('BeamCount', cards)
        self.assertNotIn('KeepTrack', cards)

    def test_s07_ai_for_salon_recommends_nothing_irrelevant(self):
        reply = self.ask('I want AI for my salon to manage appointments')
        self.assertEqual(self.cards(reply), {})
        for name in PRODUCT_NAMES:
            self.assertNotIn(name, reply.content)
        self.assertIn('I do not see one in our published information', reply.content)

    def test_s08_multiple_requirements_compose_products(self):
        reply = self.ask('We need employee timesheets and also warehouse stock control')
        cards = self.cards(reply)
        self.assertIn('PeopleDesk', cards)
        self.assertIn('StockFlow', cards)
        self.assertIn('different parts of your workflow', reply.content)

    def test_s09_unsupported_requirement_says_so(self):
        reply = self.ask('We need a solution for our hospital patient appointments')
        self.assertEqual(self.cards(reply), {})
        self.assertIn('I do not see one in our published information', reply.content)

    def test_s10_simple_informational_question_stays_concise(self):
        reply = self.ask('What is a timesheet?')
        self.assertEqual(self.cards(reply), {})
        self.assertNotIn('Relevant CALDIM products', reply.content)
        self.assertNotIn('Required modules', reply.content)
        self.assertLess(len(reply.content), 900)

    def test_s11_explicit_comparison_keeps_named_products(self):
        reply = self.ask('Compare PeopleDesk and StockFlow for managing employee timesheets')
        cards = self.cards(reply)
        self.assertIn('PeopleDesk', cards)
        self.assertIn('StockFlow', cards)
        self.assertEqual(cards['StockFlow']['requirements'], [])
        self.assertTrue(any('Timesheet' in m for m in cards['StockFlow']['missing']))

    def test_s12_follow_up_keeps_requirements_without_repeating(self):
        self.ask('i want to maintain employee and timesheet')
        follow = self.ask('How would the approval work?')
        self.assertEqual(set(self.requirements(follow)), {'employee_management', 'timesheet'})
        self.assertEqual(self.cards(follow), {})                         # no repeated product block
        self.assertNotIn('Understanding your requirement', follow.content)
        self.assertEqual(ProductRecommendation.objects.filter(conversation=self.conversation).count(), 1)

    def test_s13_correction_updates_requirements_and_explains_change(self):
        self.ask('We need attendance, leave and payroll for our employees')
        corrected = self.ask("Actually we don't need payroll, but add timesheets")
        reqs = self.requirements(corrected)
        self.assertNotIn('payroll', reqs)
        self.assertIn('timesheet', reqs)
        self.assertEqual(self.cards(corrected)['PeopleDesk']['suitability'], 'confirmed_fit')
        self.assertIn('payroll', ' '.join(corrected.metadata['solution_plan']['removed']).lower())

    def test_s14_unsupported_integration_prevents_confirmed_fit(self):
        reply = self.ask('We need employee records and timesheets, integrated with SAP')
        card = self.cards(reply)['PeopleDesk']
        self.assertEqual(card['suitability'], 'partial_fit')
        self.assertTrue(any('Integration with SAP' in m for m in card['missing']))

    def test_s15_tamil_and_mixed_language(self):
        cards = self.cards(self.ask('ஊழியர் விவரங்கள் மற்றும் timesheet manage பண்ண வேண்டும்'))
        self.assertIn('PeopleDesk', cards)
        self.assertIn('timesheet', {r['id'] for r in cards['PeopleDesk']['requirements']})


class PipelineTests(SolutionFixture):
    def provider(self, reply):
        captured = {}

        def respond(gemini_contents, system_prompt, *args, **kwargs):
            captured['prompt'] = system_prompt
            return ({'reply': reply, 'stage': 'discovery', 'context_state': {}, 'quick_replies': ['Tell me more'],
                     'product_fit': {'status': 'fit_found', 'matched_products': [
                         {'product_name': 'StockFlow', 'fit_classification': 'direct_fit'}]}}, None, [])
        return captured, respond

    def test_p01_provider_prose_is_kept_grounded_and_products_come_from_evidence(self):
        captured, respond = self.provider(
            '### Understanding your requirement\nYou want to maintain employee records and track timesheets so that '
            'every hour worked is captured against a project, approved by a manager and kept with the employee '
            'master data your HR team already maintains.\n\n'
            'StockFlow handles payroll and biometric attendance perfectly.')
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=respond):
            reply = self.ask('I want to maintain employees and timesheets')
        self.assertIn('HOW TO ANSWER THIS TURN', captured['prompt'])
        self.assertNotIn('Maintains employee records with department', captured['prompt'])   # no catalog dump
        self.assertIn('You want to maintain employee records', reply.content)
        self.assertNotIn('handles payroll and biometric', reply.content)                     # STG-02B kept
        self.assertNotIn('Ask about a specific product to receive', reply.content)
        self.assertEqual(list(self.cards(reply)), ['PeopleDesk'])                             # provider fit ignored
        self.assertFalse(ProductRecommendation.objects.filter(product=self.stock).exists())

    def test_p01b_fully_removed_provider_prose_is_replaced_by_the_solution_not_generic_text(self):
        _, respond = self.provider('PeopleDesk is perfect and includes payroll.')
        with patch.object(ai_orchestrator, 'client', object()), \
             patch.object(ai_orchestrator, '_generate_provider_response', side_effect=respond):
            reply = self.ask('I want to maintain employees and timesheets')
        self.assertNotIn('includes payroll', reply.content)
        self.assertNotIn('To assess the operational requirement', reply.content)
        self.assertIn('What would help is', reply.content)
        self.assertIn('PeopleDesk', self.cards(reply))

    def test_p02_unapproved_evidence_is_never_confirmed(self):
        CapabilityEvidence.objects.update(status='proposed')
        card = self.cards(self.ask('i want to maintain employee and timesheet'))['PeopleDesk']
        self.assertEqual(card['suitability'], 'candidate')
        self.assertFalse(card['approved_evidence'])

    def test_p03_api_serializes_cards_and_plan(self):
        self.ask('i want to maintain employee and timesheet')
        client = APIClient()
        client.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))
        response = client.get(f'/api/v1/conversations/{self.conversation.id}/messages/')
        self.assertEqual(response.status_code, 200, response.content[:300])
        body = response.json()
        messages = body.get('results', body) if isinstance(body, dict) else body
        assistant = [m for m in messages if m['role'] == 'assistant'][-1]
        self.assertEqual(assistant['solution_recommendations'][0]['product_name'], 'PeopleDesk')
        self.assertIn('requirements', assistant['solution_plan'])

    def test_p04_regeneration_keeps_recommendations(self):
        first = self.ask('i want to maintain employee and timesheet')
        message, error, status = queue_service.regenerate_assistant_message(self.conversation, first)
        self.assertEqual((error, status), (None, 200))
        self.assertIn('PeopleDesk', self.cards(message))

    def test_p05_speech_is_natural_and_mentions_products_and_limits(self):
        reply = self.ask('We need attendance, leave and payroll for our employees')
        text = reply.metadata.get('speech_text') or ''
        self.assertIn('PeopleDesk', text)
        self.assertIn('payroll', text.lower())
        self.assertIsNone(MARKDOWN.search(text))

    def test_p06_suggestions_and_visual_are_contextual(self):
        reply = self.ask('i want to maintain employee and timesheet')
        quick = reply.metadata.get('quick_replies') or []
        self.assertTrue(quick)
        self.assertTrue(any('PeopleDesk' in q or 'timesheet' in q.lower() or 'employee' in q.lower() for q in quick))
        self.assertFalse(reply.metadata.get('visual_representation'))       # visuals only on request
        visual = self.ask('Visualize the workflow').metadata.get('visual_representation') or {}
        self.assertEqual(visual.get('evidence_badge'), 'Proposed business workflow')
        self.assertIn('flowchart', visual.get('mermaid_code', ''))
        self.assertNotIn('PeopleDesk', str(visual))

    def test_p07_evaluation_is_dynamic_not_name_based(self):
        self.people.name = 'Renamed Workforce Suite'
        self.people.save()
        plan = evaluate(understand_message('maintain employee and timesheet'), 'maintain employee and timesheet')
        self.assertEqual([p.name for p in plan.products], ['Renamed Workforce Suite'])
        self.people.is_active = False
        self.people.save()
        plan = evaluate(understand_message('maintain employee and timesheet'), 'maintain employee and timesheet')
        self.assertNotIn('Renamed Workforce Suite', [p.name for p in plan.products])
        self.assertIsNone(MARKDOWN.search(speech(plan)))


class ReportTests(SolutionFixture):
    def test_r01_report_distinguishes_confirmed_from_candidate_and_lists_missing_items(self):
        from types import SimpleNamespace
        from apps.notifications.email_content import build_email_blocks
        from apps.notifications.report_ai_service import generate_structured_consultation_report
        self.ask('We need attendance, leave and payroll for our employees')
        self.ask('Also we struggle to manage stock in our warehouse')
        status, report, _ = generate_structured_consultation_report(self.conversation, self.visitor)
        self.assertEqual(status, 'fallback_generated')
        solution = report['solution_consultation']
        for label in ('Attendance tracking', 'Leave management', 'Payroll processing'):
            self.assertIn(label, solution['requirements'])
        self.assertTrue(solution['modules'])
        products = {p['product_name']: p for p in report['recommended_products']}
        self.assertEqual(products['PeopleDesk']['suitability'], 'Covers part of what you need')
        self.assertTrue(any('payroll' in m for m in products['PeopleDesk']['missing']))
        self.assertEqual(products['StockFlow']['suitability'], 'Worth reviewing with our team')
        self.assertTrue(any('confirm the suggested solutions' in s for s in report['recommended_next_steps']))
        branding = SimpleNamespace(event_name='Synthetic Expo', booth_number='Z99', company_name='CALDIM')
        blocks = build_email_blocks(report, self.visitor, branding, 'https://example.test/')
        self.assertIn('Your requirements', blocks['solutions_html'])
        self.assertIn('PeopleDesk — Covers part of what you need', blocks['solutions_html'])
        self.assertIn('will confirm how well', blocks['solutions_html'])
        self.assertIn('Proposed modules', blocks['summary_text'])

    def test_r02_report_follows_the_corrected_requirement_set(self):
        from apps.notifications.report_ai_service import generate_structured_consultation_report
        self.ask('We need attendance, leave and payroll for our employees')
        self.ask("Actually we don't need payroll, but add timesheets")
        _, report, _ = generate_structured_consultation_report(self.conversation, self.visitor)
        self.assertNotIn('Payroll processing', report['solution_consultation']['requirements'])
        self.assertIn('Timesheet management', report['solution_consultation']['requirements'])
