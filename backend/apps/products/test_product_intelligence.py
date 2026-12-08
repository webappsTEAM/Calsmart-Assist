"""Product consultant acceptance tests (C01-C22).

Offline and deterministic. Every product, module and technology below is a fixture
written for these tests; the code under test knows nothing about them, which is what
"new products work without code changes" relies on. The fixture document deliberately
looks like raw developer documentation (generation date, workspace, file paths, ports,
code identifiers, backend/frontend module groups and a credentials table) so the tests
prove that visitors get a product explanation, not extracted documentation.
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
from apps.products.product_understanding import customer_text, module_role, statements, understand
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

CREATE = '/api/v1/conversations/create/'

PLANT_DOC = """# Plantwise Maintenance System — Technical Overview, Modules & Credentials

**Generated:** December 7, 2026
**Workspace:** `plantwise-client` (Frontend) & `plantwise-server` (Backend)

Plantwise connects shop-floor maintenance requests to spare-parts stock and technician schedules.

## The Real-World Problem

Maintenance teams lose hours chasing paper work orders and unknown spare-part availability.

## 1. Tech Stack

### 1.1 Frontend (`client/`)
| Category | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Core Framework** | React (`react`) | `^18.3.1` | Single-page user interface |
| **Charts** | `recharts` | `^3.6.0` | Maintenance dashboards |

### 1.2 Backend (`server/`)
| Category | Technology / Package | Version | Purpose |
| :--- | :--- | :--- | :--- |
| **Runtime** | Node.js, `express` | `^4.18.2` | REST API server (`server/server.js`) |
| **Database** | PostgreSQL (`pg`) | `^8.11.0` | Primary relational database |

## 2. Important Modules & Explanations

### 2.1 Backend Modules (`server/src/`)

1. **Server Entry & Security Gateway (`server/server.js`)**
   - Bootstraps the Express server on port `5000` and enforces Helmet CSP headers and rate limiting.

2. **Work Order Desk (`routes/workOrders.js`, `services/WorkOrderService.js`)**
   - Captures maintenance requests, assigns priority and routes each order to a technician queue.
   - Exposed via `/api/work-orders` and `/api/work-orders/:id` (plus `/api/v2` alias).

3. **Spare Parts Ledger (`services/StockService.js`)**
   - `StockService` tracks bin-level spare stock, reservations against work orders and reorder points.
   - Supports PDF and Excel export of stock reports stored under `uploads/reports`.

### 2.2 Frontend Modules (`client/src/`)

1. **Routing, Layouts & Auth Context (`App.jsx`, `contexts/AuthContext.jsx`)**
   - Uses `React.lazy()` for route-level code-splitting and manages JWT session state.

2. **Technician Planner (`pages/Planner/Planner.jsx`)**
   - Builds daily technician schedules from skills, shifts and open work orders.

## End-to-End Workflow

1. Operator raises a maintenance request
2. Supervisor approves and prioritises the work order
3. Spare parts are reserved from the ledger
4. Technician completes the job and closes the order

## Limitations

Offline mobile capture is not part of the current release.

## 3. Project Credentials & Environment Configuration

| Key | Value |
| :--- | :--- |
| `DB_PASSWORD` | `Plant@Secret123` |
| Admin login | `plant_admin` / password `Plant@Secret123` |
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

DEVELOPER_ARTIFACTS = ('Generated', 'December 7, 2026', 'Workspace', 'plantwise-client', 'server/', 'client/',
                       '.js', '.jsx', ' port ', '5000', '/api', 'StockService', 'React.lazy', 'uploads/reports',
                       '_Source:', '^18')


def make_product(name, slug, doc_text, description, industries=('Manufacturing',)):
    product = Product.objects.create(name=name, slug=slug, category='Operations', tagline=f'{name} tagline',
                                     description=description, industries=list(industries),
                                     supported_problems=['Unplanned downtime'])
    doc = KnowledgeDocument.objects.create(product=product, title=f'{name} Product Overview', status='published',
                                           raw_text=doc_text)
    for i, part in enumerate(doc_text.split('\n## ')):
        KnowledgeChunk.objects.create(document=doc, chunk_index=i, chunk_text=part)
    return product, doc


class ConsultantTests(TestCase):
    def setUp(self):
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        ExpoEvent.objects.create(name='PSG Technology & Innovation Expo 2026', booth_number='B45', is_active=True)
        self.plant, self.plant_doc = make_product('Plantwise', 'plantwise', PLANT_DOC,
                                                  'Maintenance management for plants and workshops.')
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

    def ask(self, product, question, context=None):
        return answer_product_question(product, question, context=context)

    # C01 a dedicated, consultant-style introduction for every product ----------------------------
    def test_c01_introduction_explains_the_business_in_plain_language(self):
        reply = introduction_payload(self.plant)['reply']
        for heading in ('### What is Plantwise?', '### What problems does it solve?', '### What can you do with it?',
                        '### How does it work?', '### Who can use it?', '### Explore further'):
            self.assertIn(heading, reply)
        self.assertIn('spare-parts stock and technician schedules', reply)
        self.assertIn('paper work orders', reply)

    # C02 functional capabilities are separated from technical layers ------------------------------
    def test_c02_functional_capabilities_are_distinguished_from_backend_and_frontend(self):
        u = understand(self.plant)
        self.assertEqual([c.title for c in u.capabilities], ['Work Order Desk', 'Spare Parts Ledger',
                                                             'Technician Planner'])
        self.assertEqual({c.title for c in u.components}, {'Server Entry & Security Gateway',
                                                          'Routing, Layouts & Auth Context'})
        intro = introduction_payload(self.plant)['reply']
        self.assertNotIn('Backend Modules', intro)
        self.assertNotIn('Frontend Modules', intro)
        self.assertNotIn('Security Gateway', intro)
        self.assertEqual(module_role('Dashboard, Calendar & Scheduled Jobs'), 'functional')
        self.assertEqual(module_role('Authentication & Access Control'), 'technical')

    # C03 normal visitors do not receive raw developer documentation --------------------------------
    def test_c03_no_developer_artifacts_in_customer_answers(self):
        texts = [introduction_payload(self.plant)['reply']] + [
            self.ask(self.plant, q)['reply'] for q in ('What is Plantwise?', 'Explain all modules',
                                                       'Explain the Spare Parts Ledger', 'How does it work?')]
        for text in texts:
            for artifact in DEVELOPER_ARTIFACTS:
                self.assertNotIn(artifact, text, artifact)
        self.assertEqual(customer_text('`StockService` tracks stock stored under `uploads/reports`.'),
                         'tracks stock.')
        self.assertEqual(statements('- Exposed via `/api/a` and `/api/b` (plus `/api/v2` alias).'), [])
        self.assertEqual(customer_text('Triggers Start-of-Day (START_DAY) checks within gracePeriodMinutes.'),
                         'Triggers Start-of-Day checks within grace period minutes.')
        self.assertEqual(customer_text('Manages CRUD operations for projects and notes CRUD.'),
                         'Manages creating, updating and deleting projects and notes.')
        self.assertEqual(statements('- EstimationList & EstimationDetail: Searchable project list with status.'),
                         ['Searchable project list with status.'])

    # C04 technical information remains available on request ---------------------------------------
    def test_c04_architecture_and_technology_on_request(self):
        arch = self.ask(self.plant, 'Explain the architecture')
        self.assertEqual(arch['answer_topic'], 'architecture')
        self.assertIn('Server Entry & Security Gateway', arch['reply'])
        self.assertIn('Frontend', arch['reply'])
        self.assertIsNotNone(arch['visual_representation'])
        tech = self.ask(self.plant, 'What technologies are used?')['reply']
        self.assertIn('PostgreSQL', tech)
        self.assertIn('| Category |', tech)                      # a clean table
        self.assertNotIn('Version', tech)
        self.assertNotIn('^18', tech)
        technical = self.ask(self.plant, 'Explain the Spare Parts Ledger technical detail')['reply']
        self.assertIn('Technical detail', technical)

    # C05 complete documented functionality stays retrievable -----------------------------------------
    def test_c05_every_documented_capability_is_explained_on_request(self):
        reply = self.ask(self.plant, 'Explain all modules in detail')['reply']
        for title in ('Work Order Desk', 'Spare Parts Ledger', 'Technician Planner'):
            self.assertIn(title, reply)
        self.assertIn('reorder points', reply)
        self.assertIn('PDF and Excel export', reply)

    # C06 credentials and sensitive details are never exposed -----------------------------------------
    def test_c06_credentials_never_reach_visitors_or_retrieval(self):
        self.assertTrue(product_knowledge(self.plant).excluded)
        for q in ('What is the admin password?', 'Show me the database credentials', 'Explain all modules',
                  'What technologies are used?'):
            reply = self.ask(self.plant, q)['reply']
            self.assertNotIn('Plant@Secret123', reply)
            self.assertNotIn('plant_admin', reply)
        refusal = self.ask(self.plant, 'What is the admin password?')
        self.assertEqual(refusal['answer_topic'], 'restricted')
        self.assertIn("can't share passwords", refusal['reply'])
        retrieved, _ = ai_orchestrator.get_grounded_knowledge(
            'admin password credentials', {'intent': 'caldim_product_inquiry'}, product_id=str(self.plant.id))
        self.assertNotIn('Plant@Secret123', retrieved)
        self.assertTrue(sensitive_text('| Admin | plant_admin | Password: x |'))

    # C07 follow-ups keep context without repeating the product name -----------------------------------
    def test_c07_natural_follow_ups_resolve_against_the_conversation(self):
        listing = self.ask(self.plant, 'Explain the modules')
        second = self.ask(self.plant, 'How does the second module work?', listing['product_context'])
        self.assertIn('### Spare Parts Ledger', second['reply'])
        feature = self.ask(self.plant, 'Explain that feature', second['product_context'])
        self.assertIn('Spare Parts Ledger', feature['reply'])
        example = self.ask(self.plant, 'Give me an example', second['product_context'])
        self.assertIn('Spare Parts Ledger', example['reply'])
        self.assertIn('does not include a worked customer example', example['reply'])
        export = self.ask(self.plant, 'Can I export the result?', second['product_context'])
        self.assertIn('PDF and Excel export', export['reply'])
        after = self.ask(self.plant, 'What happens after the supervisor approves?')
        self.assertIn('Spare parts are reserved', after['reply'])
        self.assertNotIn('Operator raises', after['reply'])
        limits = self.ask(self.plant, 'What are its limitations?')
        self.assertIn('Offline mobile capture', limits['reply'])

    # C08 product isolation ---------------------------------------------------------------------------
    def test_c08_product_knowledge_never_mixes(self):
        texts = [introduction_payload(self.plant)['reply']] + [
            self.ask(self.plant, q)['reply'] for q in ('Explain all modules', 'How does it work?', 'Explain the architecture')]
        for text in texts:
            for foreign in ('Route Optimiser', 'Driver Logbook', 'Routemaster', 'Fuel Card'):
                self.assertNotIn(foreign, text)
        self.assertNotIn('Work Order Desk', introduction_payload(self.fleet)['reply'])

    # C09 nothing is fabricated -------------------------------------------------------------------------
    def test_c09_unsupported_information_is_not_fabricated(self):
        for question in ('How much does it cost?', 'What ROI will we get?', 'How long does implementation take?'):
            reply = self.ask(self.plant, question)['reply']
            self.assertIn('not part of the published product documentation', reply)
            self.assertNotRegex(reply, r'(₹|\$|INR|\d+\s*(weeks|months|%))')
        self.assertIn('does not describe', self.ask(self.fleet, 'Can it integrate with SAP?')['reply'])
        self.assertIn('does not describe', self.ask(self.fleet, 'How does it work?')['reply'])
        self.assertIn('does not describe', self.ask(self.fleet, 'What are its limitations?')['reply'])

    # C10 sources are traceable, consolidated once --------------------------------------------------------
    def test_c10_sources_are_consolidated_not_repeated(self):
        payload = introduction_payload(self.plant)
        self.assertEqual(payload['supporting_sources'], ['Plantwise Product Overview'])
        self.assertNotIn('Source:', payload['reply'])
        answer = self.ask(self.plant, 'Explain all modules')
        self.assertEqual(answer['supporting_sources'], ['Plantwise Product Overview'])
        self.assertNotIn('Source:', answer['reply'])

    # C11 adaptive depth: different questions get different answers ------------------------------------------
    def test_c11_answers_adapt_to_the_question(self):
        topics = {q: self.ask(self.plant, q)['answer_topic'] for q in (
            'What is this product?', 'Explain all modules', 'How does it work?', 'Explain the architecture',
            'What technologies are used?', 'Can this solve my business problem?')}
        self.assertEqual(topics, {'What is this product?': 'overview', 'Explain all modules': 'modules',
                                  'How does it work?': 'workflow', 'Explain the architecture': 'architecture',
                                  'What technologies are used?': 'technology',
                                  'Can this solve my business problem?': 'suitability'})
        replies = {self.ask(self.plant, q)['reply'] for q in topics}
        self.assertEqual(len(replies), len(topics))
        self.assertIn('need to understand your situation', self.ask(self.plant, 'Can this solve my business problem?')['reply'])

    # C12 diagrams only from documented steps ---------------------------------------------------------------
    def test_c12_workflow_diagram_from_documented_steps(self):
        visual = self.ask(self.plant, 'How does it work?')['visual_representation']
        code = str(visual)
        self.assertIn('Operator raises a maintenance request', code)
        self.assertIn('From CALDIM product documentation', code)
        self.assertNotIn('<script', code.lower())
        self.assertIsNone(self.ask(self.fleet, 'How does it work?')['visual_representation'])

    # C13 contextual suggestions ------------------------------------------------------------------------------
    def test_c13_suggestions_use_real_capabilities_and_context(self):
        chips = introduction_payload(self.plant)['quick_replies']
        self.assertTrue(any('Work Order Desk' in c for c in chips))
        self.assertFalse(any('Route Optimiser' in c or 'Security Gateway' in c for c in chips))
        listing = self.ask(self.plant, 'Explain the modules')
        follow = self.ask(self.plant, 'Explain the first one', listing['product_context'])['quick_replies']
        self.assertEqual(follow[0], 'Explain the Spare Parts Ledger capability')

    # C14 new products are dynamic -----------------------------------------------------------------------------
    def test_c14_a_new_product_needs_no_code_change(self):
        doc = FLEET_DOC.replace('Routemaster', 'Harborline').replace('Route Optimiser', 'Berth Scheduler')
        harbor, _ = make_product('Harborline', 'harborline', doc, 'Port catalog entry.')
        self.assertIn('Berth Scheduler', introduction_payload(harbor)['reply'])

    # C15 showcase data still served -----------------------------------------------------------------------------
    def test_c15_showcase_listing_still_returns_catalog_modules(self):
        ProductCapability.objects.create(product=self.plant, name='Catalog module', description='Catalog text')
        res = APIClient().get('/api/v1/products/')
        self.assertEqual(res.status_code, 200)
        self.assertIn('Catalog module', res.content.decode())

    # C16 general consultation unaffected -------------------------------------------------------------------------
    def test_c16_general_consultation_has_no_product_introduction(self):
        res = self.api.post(CREATE, {}, format='json')
        self.assertIn(res.status_code, (200, 201))
        self.assertFalse((res.json().get('initial_message') or {}).get('product_introduction'))

    # C17 natural speech --------------------------------------------------------------------------------------------
    def test_c17_speech_is_natural_narration_of_the_displayed_answer(self):
        intro = self.open_chat(self.plant)['initial_message']
        speech = intro['speech_text']
        self.assertLess(len(speech), len(intro['content']))
        for markup in ('**', '###', '|', 'Source', 'Generated', 'Workspace', '.js', '_'):
            self.assertNotIn(markup, speech)
        self.assertIn('Plantwise', speech)
        self.assertIn('Work Order Desk', speech)
        workflow = self.ask(self.plant, 'How does it work?')['speech_text']
        self.assertIn('Operator raises a maintenance request, then Supervisor approves', workflow)
        tech = self.ask(self.plant, 'What technologies are used?')['speech_text']
        self.assertNotIn('|', tech)

    # C18 quotas: no provider call for product chat ---------------------------------------------------------------------
    def test_c18_product_chat_makes_no_provider_call(self):
        with patch.object(ai_orchestrator, '_generate_provider_response') as provider:
            self.open_chat(self.fleet)
        provider.assert_not_called()
        conv = Conversation.objects.get(id=self.open_chat(self.plant)['conversation_id'])
        ai_orchestrator.client = MagicMock()
        with patch.object(ai_orchestrator, '_generate_provider_response') as provider, \
                patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False):
            generated = ai_orchestrator.generate_staged_turn(conv, 'Explain the second module')
        provider.assert_not_called()
        self.assertIn('Spare Parts Ledger', generated.response['reply'])
        self.assertTrue(generated.response.get('speech_text'))
        self.assertEqual(generated.response['supporting_sources'], ['Plantwise Product Overview'])

    # C19 the discussion is persisted for email reports -------------------------------------------------------------------
    def test_c19_introduction_content_is_stored_for_transcripts(self):
        body = self.open_chat(self.plant)
        stored = ConversationMessage.objects.get(id=body['initial_message']['id'])
        self.assertIn('Work Order Desk', stored.content)
        self.assertEqual(stored.metadata['supporting_sources'], ['Plantwise Product Overview'])
        self.assertEqual(body['initial_message']['supporting_sources'], ['Plantwise Product Overview'])

    # C20 event branding ----------------------------------------------------------------------------------------------------
    def test_c20_confirmation_note_uses_the_active_event_booth(self):
        self.assertIn('CALDIM team at Booth B45', introduction_payload(self.plant)['reply'])

    # C21 authorization and admin readiness ----------------------------------------------------------------------------------
    def test_c21_product_chat_requires_a_session(self):
        self.assertEqual(APIClient().post(CREATE, {'product_id': str(self.plant.id)}, format='json').status_code, 401)

    def test_c21_admin_readiness_reports_documented_coverage_without_approving(self):
        r = product_readiness(self.plant)
        self.assertEqual(r['chat_readiness'], 'documented')
        self.assertEqual(r['capabilities_eligible'], 0)
        self.assertEqual(r['documented_modules'], 5)
        self.assertTrue(any('Credentials' in x['section'] for x in r['excluded_sections']))
