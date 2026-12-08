"""P01-P22 (product intelligence): detailed, document-derived product explanations.

Offline and deterministic. Every product, module, workflow and technology below is a
fixture written for these tests; the code under test knows nothing about them, which
is what P14 (new products work without code changes) relies on. The Gemini client is
disabled, or the provider boundary is mocked where a turn must run end to end.
"""
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.ai.service import ai_orchestrator
from apps.conversations.models import Conversation, ConversationMessage
from apps.expo.models import ExpoEvent
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.products.evidence import product_readiness
from apps.products.knowledge_structure import product_knowledge, sensitive_text
from apps.products.models import Product, ProductCapability
from apps.products.product_chat import answer_product_question, introduction_payload
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

CREATE = '/api/v1/conversations/create/'

PLANT_DOC = """# Plantwise Operations Suite — Product Overview

Plantwise connects shop-floor maintenance requests to spare-parts stock and technician schedules.

## The Real-World Problem

Maintenance teams lose hours chasing paper work orders and unknown spare-part availability.

## Modules

### Work Order Desk
Captures maintenance requests, assigns priority and routes each order to a technician queue.

### Spare Parts Ledger
Tracks bin-level spare stock, reservations against work orders and reorder points.

### Technician Planner
Builds daily technician schedules from skills, shifts and open work orders.

## End-to-End Workflow

1. Operator raises a maintenance request
2. Supervisor approves and prioritises the work order
3. Spare parts are reserved from the ledger
4. Technician completes the job and closes the order

## System Architecture

- **Presentation layer:** React web console for supervisors
- **Service layer:** Django REST services for work orders and stock
- **Data layer:** PostgreSQL with nightly backups

## Tech Stack

- Python, Django REST Framework
- React, TypeScript
- PostgreSQL

## Limitations

Offline mobile capture is not part of the current release.

## Demo Credentials

| Role | Username | Password |
| --- | --- | --- |
| Admin | plant_admin | Plant@Secret123 |
"""

FLEET_DOC = """# Routemaster Fleet Desk — Overview

Routemaster plans delivery routes for regional trucking fleets.

## Modules

### Route Optimiser
Computes delivery sequences from depot, time windows and vehicle capacity.

### Driver Logbook
Records duty hours and rest breaks for each driver.

### Fuel Card Reconciler
Matches fuel card transactions to trips.
"""


def make_product(name, slug, doc_text, description):
    product = Product.objects.create(name=name, slug=slug, category='Operations', tagline=f'{name} tagline',
                                     description=description, industries=['Manufacturing'],
                                     supported_problems=['Unplanned downtime'])
    doc = KnowledgeDocument.objects.create(product=product, title=f'{name} Product Overview', status='published',
                                           raw_text=doc_text)
    for i, part in enumerate(doc_text.split('\n## ')):
        KnowledgeChunk.objects.create(document=doc, chunk_index=i, chunk_text=part)
    return product, doc


class ProductIntelligenceTests(TestCase):
    def setUp(self):
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        ExpoEvent.objects.create(name='PSG Technology & Innovation Expo 2026', booth_number='B45', is_active=True)
        self.plant, self.plant_doc = make_product('Plantwise', 'plantwise', PLANT_DOC,
                                                  'Maintenance catalog entry.')
        self.fleet, _ = make_product('Routemaster', 'routemaster', FLEET_DOC, 'Fleet catalog entry.')
        self.visitor = Visitor.objects.create(full_name='Priya Raman', company_name='Acme Gears')
        self.session = VisitorSession.objects.create(visitor=self.visitor, is_active=True)
        self.api = APIClient()
        self.api.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))

    def tearDown(self):
        ai_orchestrator.client = self._client

    def open_chat(self, product):
        res = self.api.post(CREATE, {'product_id': str(product.id)}, format='json')
        self.assertIn(res.status_code, (200, 201))
        return res.json()

    def intro_sections(self, product):
        return {s['key']: s for s in introduction_payload(product)['product_introduction']['sections']}

    # P01 dedicated chat for every product ----------------------------------
    def test_p01_every_product_gets_its_own_structured_introduction(self):
        for product in (self.plant, self.fleet):
            body = self.open_chat(product)
            intro = body['initial_message']
            self.assertEqual(intro['product_scope']['id'], str(product.id))
            self.assertTrue(intro['product_introduction']['sections'])
            self.assertIn(product.name, intro['product_introduction']['title'])

    # P02 introduction goes beyond the catalog --------------------------------
    def test_p02_introduction_uses_published_documentation_not_only_the_catalog(self):
        sections = self.intro_sections(self.plant)
        overview = sections['overview']['summary'] + sections['overview'].get('detail', '')
        self.assertIn('Maintenance catalog entry.', overview)
        self.assertIn('spare-parts stock and technician schedules', overview)
        self.assertIn('paper work orders', sections['problems']['summary'] + sections['problems'].get('detail', ''))

    # P03 modules ------------------------------------------------------------
    def test_p03_all_documented_modules_are_listed_and_explained(self):
        modules = self.intro_sections(self.plant)['modules']['summary']
        for title in ('Work Order Desk', 'Spare Parts Ledger', 'Technician Planner'):
            self.assertIn(title, modules)
        answer = answer_product_question(self.plant, 'Explain all modules')
        self.assertIn('documentation describes 3 modules', answer['reply'])
        self.assertIn('reorder points', answer['reply'])

    # P04 architecture ----------------------------------------------------------
    def test_p04_architecture_comes_from_the_document(self):
        answer = answer_product_question(self.plant, 'What is the architecture?')
        self.assertEqual(answer['answer_topic'], 'architecture')
        self.assertIn('Django REST services', answer['reply'])
        self.assertIn('Source: Plantwise Product Overview', answer['reply'])

    # P05 workflows --------------------------------------------------------------
    def test_p05_workflow_steps_are_listed_in_documented_order(self):
        reply = answer_product_question(self.plant, 'How does it work?')['reply']
        positions = [reply.index(step) for step in ('Operator raises', 'Supervisor approves',
                                                    'Spare parts are reserved', 'Technician completes')]
        self.assertEqual(positions, sorted(positions))

    # P06 technologies ------------------------------------------------------------
    def test_p06_technologies_are_documented_not_invented(self):
        reply = answer_product_question(self.plant, 'What technology is used?')['reply']
        self.assertIn('PostgreSQL', reply)
        self.assertNotIn('Kubernetes', reply)

    # P07 follow-up context ----------------------------------------------------------
    def test_p07_follow_ups_resolve_modules_without_repeating_the_product_name(self):
        listing = answer_product_question(self.plant, 'Explain the modules')
        second = answer_product_question(self.plant, 'Explain the second module in detail',
                                         context=listing['product_context'])
        self.assertIn('### Spare Parts Ledger', second['reply'])
        that = answer_product_question(self.plant, 'What does that module do?', context=second['product_context'])
        self.assertIn('Spare Parts Ledger', that['reply'])

    # P08 no leaks between products ----------------------------------------------------
    def test_p08_product_knowledge_never_mixes(self):
        intro = introduction_payload(self.plant)['reply']
        answers = [answer_product_question(self.plant, q)['reply']
                   for q in ('Explain all modules', 'How does it work?', 'What technology is used?')]
        for text in [intro] + answers:
            for foreign in ('Route Optimiser', 'Driver Logbook', 'Routemaster', 'Fuel Card'):
                self.assertNotIn(foreign, text)
        self.assertNotIn('Work Order Desk', introduction_payload(self.fleet)['reply'])

    # P09 no fabrication ------------------------------------------------------------------
    def test_p09_missing_information_is_never_fabricated(self):
        for question in ('How much does it cost?', 'What ROI will we get?', 'How long does implementation take?'):
            reply = answer_product_question(self.plant, question)['reply']
            self.assertIn('not part of the published product documentation', reply)
            self.assertNotRegex(reply, r'(₹|\$|INR|\d+\s*(weeks|months|%))')
        integration = answer_product_question(self.fleet, 'Can it integrate with SAP?')['reply']
        self.assertIn('does not describe integrations', integration)
        self.assertIn('feasibility review by CALDIM engineering', integration)

    # P10 internal review messages stay in admin ------------------------------------------
    def test_p10_internal_evidence_review_state_is_not_shown_to_visitors(self):
        payload = introduction_payload(self.plant)
        visible = payload['reply'] + payload['product_introduction']['note']
        for internal in ('completed documentation review', 'capability records', 'awaiting review', 'DATA-01'):
            self.assertNotIn(internal, visible)

    # P11 limitations are transparent ----------------------------------------------------------
    def test_p11_documented_limitations_and_confirmation_note(self):
        payload = introduction_payload(self.plant)
        sections = {s['key']: s for s in payload['product_introduction']['sections']}
        self.assertIn('Offline mobile capture', sections['limitations']['summary'])
        self.assertIn('need confirmation from the CALDIM team', payload['product_introduction']['note'])

    # P12 diagrams only from documented knowledge ------------------------------------------------
    def test_p12_workflow_diagram_is_built_from_documented_steps(self):
        visual = answer_product_question(self.plant, 'How does it work?')['visual_representation']
        self.assertIsNotNone(visual)
        code = str(visual)
        self.assertIn('Operator raises a maintenance request', code)
        self.assertIn('From CALDIM product documentation', code)
        self.assertNotIn('<script', code.lower())
        self.assertIsNone(answer_product_question(self.fleet, 'How does it work?')['visual_representation'])

    # P13 contextual suggestions -------------------------------------------------------------------
    def test_p13_suggested_questions_use_real_modules(self):
        chips = introduction_payload(self.plant)['quick_replies']
        self.assertTrue(any('Work Order Desk' in c or 'Spare Parts Ledger' in c for c in chips))
        self.assertFalse(any('Route Optimiser' in c for c in chips))

    # P14 new products are dynamic --------------------------------------------------------------------
    def test_p14_a_new_product_with_a_new_document_needs_no_code_change(self):
        doc = FLEET_DOC.replace('Routemaster', 'Harborline').replace('Route Optimiser', 'Berth Scheduler')
        harbor, _ = make_product('Harborline', 'harborline', doc, 'Port catalog entry.')
        self.assertIn('Berth Scheduler', self.intro_sections(harbor)['modules']['summary'])

    # P15 showcase data still served ------------------------------------------------------------------
    def test_p15_showcase_product_listing_still_returns_catalog_modules(self):
        ProductCapability.objects.create(product=self.plant, name='Catalog module', description='Catalog text')
        res = APIClient().get('/api/v1/products/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Catalog module', res.content.decode())

    # P16 general consultation unaffected ----------------------------------------------------------------
    def test_p16_general_consultation_has_no_product_introduction(self):
        res = self.api.post(CREATE, {}, format='json')
        self.assertIn(res.status_code, (200, 201))
        initial = res.json().get('initial_message') or {}
        self.assertFalse(initial.get('product_introduction'))

    # P17 voice narration ------------------------------------------------------------------------------
    def test_p17_speech_text_is_concise_plain_narration(self):
        body = self.open_chat(self.plant)
        intro = body['initial_message']
        speech = intro['speech_text']
        self.assertTrue(speech)
        self.assertLess(len(speech), len(intro['content']))
        for markup in ('**', '###', '|', '_Source'):
            self.assertNotIn(markup, speech)
        self.assertIn('Plantwise', speech)

    # P18 quotas: no extra provider call ---------------------------------------------------------------------
    def test_p18_introduction_and_narration_make_no_provider_call(self):
        with patch.object(ai_orchestrator, '_generate_provider_response') as provider:
            self.open_chat(self.fleet)
        provider.assert_not_called()

    def test_p18_product_turn_makes_one_provider_call_and_keeps_document_answer(self):
        conv = Conversation.objects.get(id=self.open_chat(self.plant)['conversation_id'])
        provider_reply = {'reply': 'Provider prose claiming Plantwise has drone inspection.', 'stage': 'discovery',
                          'context_state': {}, 'quick_replies': [],
                          'product_fit': {'status': 'evaluating', 'matched_products': []}}
        ai_orchestrator.client = MagicMock()
        with patch.object(ai_orchestrator, '_generate_provider_response',
                          return_value=(provider_reply, '', [])) as provider, \
                patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False):
            generated = ai_orchestrator.generate_staged_turn(conv, 'Explain the second module')
        self.assertEqual(provider.call_count, 1)
        self.assertIn('Spare Parts Ledger', generated.response['reply'])
        self.assertNotIn('drone', generated.response['reply'])
        self.assertTrue(generated.response.get('speech_text'))

    # P19 the discussion is persisted for email reports --------------------------------------------------------
    def test_p19_introduction_content_is_stored_for_transcripts(self):
        body = self.open_chat(self.plant)
        stored = ConversationMessage.objects.get(id=body['initial_message']['id'])
        self.assertIn('Work Order Desk', stored.content)
        self.assertIn('product_introduction', stored.metadata)

    # P20 event branding ------------------------------------------------------------------------------------
    def test_p20_confirmation_note_uses_the_active_event_booth(self):
        self.assertIn('Booth B45', introduction_payload(self.plant)['product_introduction']['note'])

    # P21 credentials, authorization and admin readiness -------------------------------------------------------
    def test_p21_credential_sections_never_reach_visitors_or_retrieval(self):
        knowledge = product_knowledge(self.plant)
        self.assertTrue(knowledge.excluded)
        texts = [introduction_payload(self.plant)['reply']] + [
            answer_product_question(self.plant, q)['reply']
            for q in ('What are the demo credentials?', 'What is the admin password?', 'Explain all modules')]
        for text in texts:
            self.assertNotIn('Plant@Secret123', text)
            self.assertNotIn('plant_admin', text)
        retrieved, _ = ai_orchestrator.get_grounded_knowledge(
            'admin password credentials', {'intent': 'caldim_product_inquiry'}, product_id=str(self.plant.id))
        self.assertNotIn('Plant@Secret123', retrieved)
        self.assertTrue(sensitive_text('| Admin | plant_admin | Password: x |'))

    def test_p21_product_chat_requires_a_session(self):
        self.assertEqual(APIClient().post(CREATE, {'product_id': str(self.plant.id)}, format='json').status_code, 401)

    def test_p21_admin_readiness_reports_documented_coverage_without_approving(self):
        r = product_readiness(self.plant)
        self.assertEqual(r['chat_readiness'], 'documented')
        self.assertEqual(r['capabilities_eligible'], 0)
        self.assertEqual(r['documented_modules'], 3)
        self.assertTrue(any(x['section'] == 'Demo Credentials' for x in r['excluded_sections']))
        self.assertIn(r['missing_information'].__class__, (list,))
