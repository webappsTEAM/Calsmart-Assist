"""K01-K16: DATA-01 evidence review, product knowledge readiness, evidence-only
product answers and product-specific prompt isolation.

Offline and deterministic: no provider call is made (the client is disabled or
the provider boundary is mocked) and no email is sent.
"""
import hashlib
import json
import tempfile
from datetime import timedelta
from io import StringIO
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from apps.ai.recommendation_planning import load_approved_catalog
from apps.ai.service import ai_orchestrator
from apps.conversations.models import Conversation
from apps.core.models import ActivityAuditLog
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.products.evidence import (document_checksum, eligible_evidence, extract_passage, product_readiness,
                                    validate_proposal)
from apps.products.models import CapabilityEvidence, Product, ProductCapability, ProductDocumentApplicability
from apps.products.product_chat import answer_product_question, build_introduction
from apps.sessions_app.models import VisitorSession
from apps.staff.models import StaffAssignment, StaffSession
from apps.visitors.models import Visitor

CREATE = '/api/v1/conversations/create/'
BUY_DOC = ('CALBUY Procurement overview.\n\n### Module 11: Comparison Matrix\n'
           '* Builds side-by-side vendor evaluations with landed cost and normalized scoring weights across price and delivery.\n'
           '### Module 12: Approvals\n'
           '* Purchase orders move through tiered approval stages: Draft → Manager review → Finance approval → Released.\n'
           '### Module 13: Integration\n'
           '* Inbound email webhooks ingest supplier quotation attachments through an API integration layer.\n')
TIMS_DOC = 'CALTIMS records shift attendance with palmvein terminals and quarterly gratuity ledgers for every employee.\n'


def staff_client(role, username):
    user = User.objects.create_user(username=username, password='Synthetic!Pass987')
    assignment = StaffAssignment.objects.create(user=user, role=role, is_active=True)
    token = f'{username}-token'
    StaffSession.objects.create(staff_assignment=assignment, is_active=True,
                                token_hash=hashlib.sha256(token.encode()).hexdigest(),
                                expires_at=timezone.now() + timedelta(hours=1))
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
    return client


class EvidenceFixture(TestCase):
    def setUp(self):
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        self.buy = Product.objects.create(name='CALBUY', slug='calbuy', category='Procurement',
                                          description='CALBUY is a procurement platform for manufacturers.',
                                          supported_problems=['Slow vendor quotation comparison'], industries=['Manufacturing'])
        self.buy_doc = KnowledgeDocument.objects.create(product=self.buy, title='CALBUY Architecture', status='published',
                                                        raw_text=BUY_DOC)
        KnowledgeChunk.objects.create(document=self.buy_doc, chunk_index=0, chunk_text=BUY_DOC)
        self.compare = ProductCapability.objects.create(product=self.buy, name='RFQ & Comparative Matrix',
                                                        description='Seed paraphrase not in the document.')
        self.approvals = ProductCapability.objects.create(product=self.buy, name='Tiered PO Approvals',
                                                          description='Another seed paraphrase.')
        self.scorecard = ProductCapability.objects.create(product=self.buy, name='Supplier Scorecard',
                                                          description='Unreviewed supplier scorecard paraphrase.')
        self.tims = Product.objects.create(name='CALTIMS', slug='caltims', category='Workforce',
                                           description='CALTIMS workforce platform.')
        self.tims_doc = KnowledgeDocument.objects.create(product=self.tims, title='CALTIMS Report', status='published',
                                                         raw_text=TIMS_DOC)
        KnowledgeChunk.objects.create(document=self.tims_doc, chunk_index=0, chunk_text=TIMS_DOC)
        self.gratuity = ProductCapability.objects.create(product=self.tims, name='Gratuity Ledger Engine',
                                                         description='Quarterly gratuity ledgers.')

    def tearDown(self):
        ai_orchestrator.client = self._client

    def propose(self, cap, doc, start, end=None, status='proposed', limitations=''):
        excerpt = extract_passage(doc.raw_text, start, end)
        validate_proposal(cap, doc, excerpt)
        return CapabilityEvidence.objects.create(capability=cap, document=doc, excerpt=excerpt, section='Module',
                                                 document_checksum=document_checksum(doc.raw_text), status=status,
                                                 limitations=limitations, prepared_by='prepare_capability_evidence')


class EvidenceRuleTests(EvidenceFixture):
    def test_k01_proposal_must_be_verbatim_and_from_the_products_own_document(self):
        with self.assertRaises(ValueError):
            validate_proposal(self.compare, self.buy_doc, 'Builds side-by-side vendor evaluations with invented AI magic.')
        with self.assertRaises(ValueError):   # another product's document
            validate_proposal(self.compare, self.tims_doc, TIMS_DOC.strip())
        with self.assertRaises(ValueError):   # too short to establish anything
            validate_proposal(self.compare, self.buy_doc, 'Builds side-by-side')
        with self.assertRaises(ValueError):   # ambiguous anchor
            extract_passage('a * b * c', '*')

    def test_k02_proposed_evidence_is_never_eligible_and_intro_states_limitation(self):
        self.propose(self.compare, self.buy_doc, '* Builds side-by-side')
        self.assertEqual(eligible_evidence([self.buy.id]), {})
        entry = load_approved_catalog(product_ids=[self.buy.id])[0]
        self.assertEqual(entry.capabilities, ())
        reply, chips, _ = build_introduction(self.buy, entry)
        self.assertNotIn('completed documentation review', reply)     # internal review state stays in admin
        self.assertIn('need confirmation from the CALDIM team', reply)  # limitation stated professionally
        # Published document text may explain the product, but proposed evidence is never presented as verified.
        self.assertNotIn('(verified)', reply)
        self.assertNotIn('Verified capabilities', reply)
        self.assertNotIn('Seed paraphrase', reply)
        self.assertTrue(chips and not any('CALTIMS' in q for q in chips))   # contextual, never another product

    def test_k03_approved_evidence_feeds_catalog_and_introduction_verbatim(self):
        self.propose(self.compare, self.buy_doc, '* Builds side-by-side', status='approved',
                     limitations='Freight factors require configuration.')
        self.propose(self.approvals, self.buy_doc, '* Purchase orders move through tiered', status='approved')
        entry = load_approved_catalog(product_ids=[self.buy.id])[0]
        descriptions = {c.description for c in entry.capabilities}
        self.assertEqual(len(descriptions), 2)
        self.assertTrue(all(d in BUY_DOC for d in descriptions))          # claim text is quotable
        reply, chips, sources = build_introduction(self.buy, entry)
        self.assertIn('CALBUY is a procurement platform', reply)
        self.assertIn('Slow vendor quotation comparison', reply)
        self.assertIn('RFQ & Comparative Matrix', reply)
        for description in descriptions:                                     # approved excerpts, verbatim
            self.assertIn(description.lstrip('* ')[:60], reply)
        self.assertNotIn('awaiting', reply)                                  # review backlog is admin-only
        self.assertNotIn('Unreviewed supplier scorecard', reply)
        self.assertNotIn('Seed paraphrase', reply)
        self.assertIn('Doc: CALBUY Architecture', sources)
        self.assertIn('Explain all CALBUY capabilities', chips)

    def test_k04_evidence_stops_counting_when_document_changes_or_is_unpublished(self):
        ev = self.propose(self.compare, self.buy_doc, '* Builds side-by-side', status='approved')
        self.assertIn(self.compare.id, eligible_evidence([self.buy.id]))
        self.buy_doc.raw_text = BUY_DOC + '\nRevised text.'
        self.buy_doc.save()
        self.assertEqual(eligible_evidence([self.buy.id]), {})           # checksum no longer matches
        self.buy_doc.raw_text = BUY_DOC
        self.buy_doc.status = 'pending_approval'
        self.buy_doc.save()
        self.assertEqual(eligible_evidence([self.buy.id]), {})           # document not approved/published
        self.buy_doc.status = 'published'
        self.buy_doc.save()
        ev.capability.product.status = 'draft'
        ev.capability.product.save()
        self.assertEqual(eligible_evidence([self.buy.id]), {})

    def test_k05_readiness_uses_real_counts_and_never_overstates(self):
        r = product_readiness(self.buy)
        self.assertEqual((r['documents_total'], r['documents_published'], r['capabilities_total']), (1, 1, 3))
        self.assertEqual((r['capabilities_eligible'], r['capabilities_missing_evidence']), (0, 3))
        # Published documentation explains the product, but nothing is counted as approved.
        self.assertEqual(r['chat_readiness'], 'documented')
        self.assertGreater(r['documented_section_count'], 0)
        self.propose(self.compare, self.buy_doc, '* Builds side-by-side')
        r = product_readiness(self.buy)
        self.assertEqual((r['capabilities_awaiting_review'], r['capabilities_reviewed'], r['capabilities_eligible']), (1, 0, 0))
        self.assertEqual(r['chat_readiness'], 'documented')
        CapabilityEvidence.objects.update(status='approved')
        r = product_readiness(self.buy)
        self.assertEqual((r['capabilities_reviewed'], r['capabilities_eligible']), (1, 1))
        self.assertEqual(r['chat_readiness'], 'partial')                     # 1 of 3 is not "ready"
        empty = Product.objects.create(name='Empty Product', slug='empty-product', description='x')
        self.assertEqual(product_readiness(empty)['chat_readiness'], 'no_published_documents')


class EvidenceAnswerTests(EvidenceFixture):
    def setUp(self):
        super().setUp()
        self.propose(self.compare, self.buy_doc, '* Builds side-by-side', status='approved')
        self.propose(self.approvals, self.buy_doc, '* Purchase orders move through tiered', status='approved')
        self.propose(self.gratuity, self.tims_doc, 'CALTIMS records shift attendance', status='approved')

    def test_k06_follow_up_questions_resolve_to_the_selected_product_evidence(self):
        workflow = answer_product_question(self.buy, 'How does it work?')
        self.assertIn('Purchase orders move through tiered approval stages', workflow['reply'])
        self.assertEqual(workflow['answer_topic'], 'workflow')
        approval = answer_product_question(self.buy, 'Explain the approval process.')
        self.assertIn('Finance approval', approval['reply'])
        modules = answer_product_question(self.buy, 'What modules are available?')
        self.assertIn('RFQ & Comparative Matrix', modules['reply'])
        self.assertIn('CALBUY Architecture', modules['supporting_sources'])   # consolidated, not repeated inline
        self.assertNotIn('Source:', modules['reply'])
        integration = answer_product_question(self.buy, 'Can I integrate this with my existing system?')
        self.assertIn('CALBUY Architecture', integration['supporting_sources'])   # the published document, traceable
        self.assertIn('feasibility review by CALDIM engineering', integration['reply'])
        fit = answer_product_question(self.buy, 'Will this solve my business problem?')
        self.assertIn("A final fit assessment needs CALDIM's team", fit['reply'])
        for answer in (workflow, approval, modules, integration, fit):
            self.assertNotIn('palmvein', answer['reply'])
            self.assertNotIn('CALTIMS', answer['reply'])
            self.assertNotIn('Unreviewed supplier scorecard', answer['reply'])

    def test_k07_pricing_timelines_and_financial_benefits_are_never_invented(self):
        for question in ('How much does it cost?', 'What ROI can we expect?', 'How long is implementation?'):
            reply = answer_product_question(self.buy, question)['reply']
            self.assertIn('not part of the published product documentation', reply)
            self.assertNotRegex(reply, r'(₹|\$|INR|\d+\s*(weeks|months|%))')

    def test_k08_without_evidence_the_answer_says_so(self):
        CapabilityEvidence.objects.update(status='rejected')
        reply = answer_product_question(self.buy, 'What modules are available?')['reply']
        self.assertIn('RFQ & Comparative Matrix', reply)                  # catalog module names only
        self.assertNotIn('side-by-side', reply)                           # rejected evidence text never shown
        self.assertNotIn('Seed paraphrase', reply)

    def test_k09_staged_product_turn_shows_only_evidence_answer(self):
        visitor = Visitor.objects.create(full_name='Priya Raman', company_name='Acme Gears')
        session = VisitorSession.objects.create(visitor=visitor, is_active=True)
        api = APIClient()
        api.credentials(HTTP_X_SESSION_TOKEN=str(session.session_token))
        conv = Conversation.objects.get(id=api.post(CREATE, {'product_id': str(self.buy.id)}, format='json').json()['conversation_id'])
        provider_reply = {'reply': 'Provider prose claiming CALBUY has blockchain escrow.', 'stage': 'discovery',
                          'context_state': {}, 'quick_replies': [], 'product_fit': {'status': 'evaluating', 'matched_products': []}}
        ai_orchestrator.client = MagicMock()
        with patch.object(ai_orchestrator, '_generate_provider_response', return_value=(provider_reply, '', [])), \
                patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False):
            generated = ai_orchestrator.generate_staged_turn(conv, 'Show me the workflow.')
        reply = generated.response['reply']
        self.assertIn('Purchase orders move through tiered approval stages', reply)
        self.assertNotIn('blockchain', reply)
        self.assertNotIn('palmvein', reply)
        self.assertEqual(generated.response['product_scope']['id'], str(self.buy.id))


class IsolationTests(EvidenceFixture):
    def open_conv(self):
        visitor = Visitor.objects.create(full_name='Isolation Visitor', company_name='Acme')
        session = VisitorSession.objects.create(visitor=visitor, is_active=True)
        api = APIClient()
        api.credentials(HTTP_X_SESSION_TOKEN=str(session.session_token))
        return Conversation.objects.get(id=api.post(CREATE, {'product_id': str(self.buy.id)}, format='json').json()['conversation_id'])

    def capture(self, conv, question, build=None):
        captured = []
        reply = {'reply': 'ok', 'stage': 'discovery', 'context_state': {}, 'quick_replies': [],
                 'product_fit': {'status': 'evaluating', 'matched_products': []}}

        def provider(contents, system_prompt, *args, **kwargs):
            captured.append(system_prompt + '\n' + '\n'.join(str(c) for c in contents))
            return reply, '', []
        ai_orchestrator.client = MagicMock()
        patches = [patch.object(ai_orchestrator, '_generate_provider_response', side_effect=provider),
                   patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False)]
        if build is not None:
            patches.append(patch.object(ai_orchestrator, 'build_system_prompt', side_effect=build))
        for p in patches:
            p.start()
        try:
            generated = ai_orchestrator.generate_staged_turn(conv, question)
        finally:
            for p in patches:
                p.stop()
        return captured, generated

    def test_k10_scoped_prompt_has_no_other_product_catalog_examples_or_unreviewed_claims(self):
        for name in ('CALRIMS', 'Cal Cart', 'CALems', 'CAL Logistics', 'AI Beauty Consultant', 'CAL Asset Management'):
            Product.objects.create(name=name, slug=name.lower().replace(' ', '-'), description='x')
        self.propose(self.compare, self.buy_doc, '* Builds side-by-side', status='approved')
        captured, generated = self.capture(self.open_conv(), 'How does the comparison work?')
        # Product chat answers are composed from documents and approved evidence: nothing is sent to
        # the provider, so no other product's catalog or examples can reach a prompt.
        self.assertEqual(captured, [])
        prompt = generated.response['reply']
        for leaked in ('CALRIMS', 'Cal Cart', 'CALems', 'CAL Logistics', 'AI Beauty Consultant', 'CAL Asset Management',
                       'CALTIMS', 'palmvein', 'Gratuity Ledger Engine', 'biometric device integration',
                       'Goods Receipt', 'Directed putaway', 'pharmacy dispensing engine',
                       'Unreviewed supplier scorecard', 'Seed paraphrase'):
            self.assertNotIn(leaked, prompt, leaked)
        self.assertIn('Builds side-by-side vendor evaluations', prompt)

    def test_k11_adversarial_global_prompt_leak_fails_closed_without_provider_call(self):
        original = ai_orchestrator.build_system_prompt
        for injected in ('Example benchmark: CALTIMS handles palmvein attendance.',
                         'Few-shot example: Gratuity Ledger Engine computes payouts.'):
            def build(*args, **kwargs):
                return original(*args, **kwargs) + '\n' + injected
            with self.subTest(injected=injected):
                captured, generated = self.capture(self.open_conv(), 'What modules are available?', build=build)
                self.assertEqual(captured, [])                                 # prompt never sent
                self.assertNotIn('palmvein', generated.response['reply'])
                self.assertNotIn('Gratuity', generated.response['reply'])
                self.assertEqual(generated.response['product_scope']['id'], str(self.buy.id))

    def test_k12_retrieval_excludes_other_and_shared_documents_until_applicability_is_approved(self):
        shared = KnowledgeDocument.objects.create(title='Shared Integration Guide', status='published',
                                                  raw_text='Shared guide: palmvein procurement approvals integration.')
        KnowledgeChunk.objects.create(document=shared, chunk_index=0, chunk_text=shared.raw_text)
        knowledge, _ = ai_orchestrator.get_grounded_knowledge('procurement approvals integration palmvein',
                                                              {'intent': 'caldim_product_inquiry'}, product_id=str(self.buy.id))
        self.assertNotIn('palmvein', knowledge)
        self.assertNotIn('Unreviewed supplier scorecard', knowledge)          # unreviewed records excluded
        ProductDocumentApplicability.objects.create(product=self.buy, document=shared, approved_by='admin',
                                                    approved_at=timezone.now(), notes='Applies to CALBUY.')
        knowledge, _ = ai_orchestrator.get_grounded_knowledge('procurement approvals integration palmvein',
                                                              {'intent': 'caldim_product_inquiry'}, product_id=str(self.buy.id))
        self.assertIn('Shared guide', knowledge)
        self.assertNotIn(TIMS_DOC.strip(), knowledge)


class CommandTests(EvidenceFixture):
    def test_k13_prepare_command_proposes_only_is_idempotent_and_fails_closed(self):
        spec = {'documents': {'buy': 'CALBUY Architecture'}, 'missing': [
                    {'product': 'calbuy', 'capability': 'Supplier Scorecard', 'required': 'Scorecard criteria document.'}],
                'proposals': [{'product': 'calbuy', 'capability': 'RFQ & Comparative Matrix', 'document': 'buy',
                               'start': '* Builds side-by-side', 'end': None, 'assessment': 'supported', 'limitations': ''}]}
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'spec.json'
            path.write_text(json.dumps(spec), encoding='utf-8')
            out = StringIO()
            call_command('prepare_capability_evidence', spec=str(path), stdout=out)
            call_command('prepare_capability_evidence', spec=str(path), stdout=StringIO())
            self.assertEqual(CapabilityEvidence.objects.count(), 1)
            ev = CapabilityEvidence.objects.get()
            self.assertEqual(ev.status, 'proposed')
            self.assertIn(ev.excerpt, BUY_DOC)
            self.assertIn('MISSING EVIDENCE calbuy / Supplier Scorecard', out.getvalue())
            self.assertEqual(eligible_evidence([self.buy.id]), {})
            spec['proposals'][0]['start'] = 'This anchor does not exist'
            path.write_text(json.dumps(spec), encoding='utf-8')
            with self.assertRaises(CommandError):
                call_command('prepare_capability_evidence', spec=str(path), stdout=StringIO())

    def test_k14_register_documents_refuses_credentials_and_never_publishes_or_overwrites(self):
        from apps.products.management.commands import register_product_documents as reg
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            (base / 'buy.md').write_text('# CALBUY Procurement AI\nModules and workflows.', encoding='utf-8')
            (base / 'leak.md').write_text('# CALBUY Procurement AI\n| Role | Email | Password |\n| admin | a@b.c | x |', encoding='utf-8')
            (base / 'other.md').write_text('# Some other system\nNo declaration.', encoding='utf-8')
            manifest = (('buy.md', 'calbuy', 'CALBUY Procurement AI', 'CALBUY Reference'),)
            with patch.object(reg, 'MANIFEST', manifest):
                call_command('register_product_documents', source_dir=tmp, stdout=StringIO())
                call_command('register_product_documents', source_dir=tmp, stdout=StringIO())
            doc = KnowledgeDocument.objects.get(title='CALBUY Reference')
            self.assertEqual((doc.status, doc.product_id), ('pending_approval', self.buy.id))
            self.assertEqual(KnowledgeDocument.objects.filter(title='CALBUY Reference').count(), 1)
            for name, declared in (('leak.md', 'CALBUY Procurement AI'), ('other.md', 'CALBUY Procurement AI')):
                with patch.object(reg, 'MANIFEST', ((name, 'calbuy', declared, f'Bad {name}'),)):
                    with self.assertRaises(CommandError):
                        call_command('register_product_documents', source_dir=tmp, stdout=StringIO())
                self.assertFalse(KnowledgeDocument.objects.filter(title=f'Bad {name}').exists())

    def test_k17_same_source_is_not_duplicated_and_alternative_titles_and_missing_products_are_handled(self):
        from apps.products.management.commands import register_product_documents as reg
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'buy.md').write_text(BUY_DOC, encoding='utf-8')
            out = StringIO()
            with patch.object(reg, 'MANIFEST', (('buy.md', 'calbuy', 'CALBUY', 'CALBUY Renamed Reference'),)):
                call_command('register_product_documents', source_dir=tmp, stdout=out)
            self.assertIn('ALREADY PRESENT', out.getvalue())
            self.assertFalse(KnowledgeDocument.objects.filter(title='CALBUY Renamed Reference').exists())
            spec = {'documents': {'buy': ['Not Registered Title', 'CALBUY Architecture']}, 'missing': [],
                    'proposals': [{'product': 'calbuy', 'capability': 'RFQ & Comparative Matrix', 'document': 'buy',
                                   'start': '* Builds side-by-side', 'end': None, 'assessment': 'supported', 'limitations': ''},
                                  {'product': 'not-in-catalog', 'capability': 'Anything', 'document': 'buy',
                                   'start': '* Builds side-by-side', 'end': None, 'assessment': 'supported', 'limitations': ''}]}
            path = Path(tmp) / 'spec.json'
            path.write_text(json.dumps(spec), encoding='utf-8')
            out = StringIO()
            call_command('prepare_capability_evidence', spec=str(path), stdout=out)
            self.assertIn('UNAVAILABLE not-in-catalog / Anything: product is not in the catalog', out.getvalue())
            self.assertEqual(list(CapabilityEvidence.objects.values_list('status', 'document__title')),
                             [('proposed', 'CALBUY Architecture')])


class AdminReviewTests(EvidenceFixture):
    def setUp(self):
        super().setUp()
        self.admin = staff_client('admin', 'review_admin')
        self.manager = staff_client('manager', 'review_manager')
        self.ev = self.propose(self.compare, self.buy_doc, '* Builds side-by-side')

    def review(self, client, decision, notes=''):
        return client.post(f'/api/v1/admin/capability-evidence/{self.ev.id}/review/',
                           {'decision': decision, 'notes': notes}, format='json')

    def test_k15_only_an_administrator_decides_and_every_decision_is_audited(self):
        self.assertEqual(APIClient().get('/api/v1/admin/product-knowledge/').status_code in (401, 403), True)
        self.assertEqual(self.review(self.manager, 'approve').status_code, 403)
        self.assertEqual(self.review(self.admin, 'reject').status_code, 400)             # note required
        res = self.review(self.admin, 'approve', 'Matches module 11.')
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.json()['evidence']['eligible'])
        self.assertEqual(res.json()['readiness']['capabilities_eligible'], 1)
        self.ev.refresh_from_db()
        self.assertEqual(self.ev.status, 'approved')
        self.assertTrue(self.ev.reviewed_by.startswith('review_admin'))
        self.assertTrue(ActivityAuditLog.objects.filter(action='capability_evidence_approved',
                                                        resource_id=str(self.ev.id)).exists())
        # A changed document blocks approval of stale evidence.
        stale = self.propose(self.approvals, self.buy_doc, '* Purchase orders move through tiered')
        self.buy_doc.raw_text = BUY_DOC + '\nEdited.'
        self.buy_doc.save()
        res = self.admin.post(f'/api/v1/admin/capability-evidence/{stale.id}/review/', {'decision': 'approve'}, format='json')
        self.assertEqual(res.status_code, 409)

    def test_k16_admin_views_documents_evidence_missing_information_and_updates_product(self):
        readiness = self.manager.get('/api/v1/admin/product-knowledge/').json()['products']
        buy = next(p for p in readiness if p['slug'] == 'calbuy')
        self.assertEqual((buy['capabilities_total'], buy['capabilities_awaiting_review'], buy['chat_readiness']),
                         (3, 1, 'documented'))
        detail = self.manager.get(f'/api/v1/admin/product-knowledge/{self.buy.id}/').json()
        self.assertEqual([d['title'] for d in detail['documents']], ['CALBUY Architecture'])
        cap = next(c for c in detail['capabilities'] if c['name'] == 'RFQ & Comparative Matrix')
        self.assertEqual(cap['evidence'][0]['status'], 'proposed')
        self.assertIn('Builds side-by-side', cap['evidence'][0]['excerpt'])
        missing = next(c for c in detail['capabilities'] if c['name'] == 'Tiered PO Approvals')
        self.assertTrue(missing['missing_information'])
        self.assertEqual(self.manager.patch(f'/api/v1/admin/product-knowledge/{self.buy.id}/',
                                            {'tagline': 'x'}, format='json').status_code, 403)
        res = self.admin.patch(f'/api/v1/admin/product-knowledge/{self.buy.id}/',
                               {'tagline': 'Source-to-PO procurement', 'supported_problems': ['Manual RFQs']}, format='json')
        self.assertEqual(res.status_code, 200)
        self.buy.refresh_from_db()
        self.assertEqual((self.buy.tagline, self.buy.supported_problems), ('Source-to-PO procurement', ['Manual RFQs']))
        self.assertEqual(self.ev.__class__.objects.get(id=self.ev.id).status, 'proposed')   # nothing auto-approved
