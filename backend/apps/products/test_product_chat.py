"""P01-P14: product-specific chat scope, introduction and knowledge isolation.

Offline and deterministic: the Gemini client is replaced or disabled, and the
provider boundary is mocked where the prompt must be inspected.
"""
import json
from unittest.mock import MagicMock, patch

from django.test import TestCase
from rest_framework.test import APIClient

from apps.ai.service import ai_orchestrator
from apps.ai.staged_generation import StaleContext, StaleTurn
from apps.conversations.models import Conversation, ConversationMessage
from apps.conversations.queue_service import queue_service
from apps.knowledge.models import KnowledgeChunk, KnowledgeDocument
from apps.notifications.models import TranscriptEmailJob
from apps.products.models import Product, ProductCapability
from apps.products.product_chat import other_product_mentioned, scope_of
from apps.sessions_app.models import VisitorSession
from apps.visitors.models import Visitor

CREATE = '/api/v1/conversations/create/'


def make_product(name, slug, category, doc_text, capability, limitation=''):
    product = Product.objects.create(name=name, slug=slug, category=category, tagline=f'{name} tagline',
                                     description=f'{name} catalog description.', industries=['Manufacturing'])
    doc = KnowledgeDocument.objects.create(product=product, title=f'{name} Specification', status='published',
                                           raw_text=doc_text)
    KnowledgeChunk.objects.create(document=doc, chunk_index=0, chunk_text=doc_text)
    ProductCapability.objects.create(product=product, name=f'{name} capability', description=capability,
                                     limitations=limitation, source_reference=doc.title, is_verified=True)
    return product, doc


class ProductChatTests(TestCase):
    def setUp(self):
        self._client = ai_orchestrator.client
        ai_orchestrator.client = None
        self.buy, self.buy_doc = make_product(
            'CALBUY', 'calbuy', 'Procurement & Vendor Management',
            'CALBUY routes purchase requisitions through configurable approval chains. Vendor quotation comparison.',
            'CALBUY routes purchase requisitions through configurable approval chains.',
            'Approval chains are configured per plant.')
        self.tims, self.tims_doc = make_product(
            'CALTIMS', 'caltims', 'Workforce Operations',
            'CALTIMS records shift attendance with palmvein terminals.',
            'CALTIMS records shift attendance with palmvein terminals.')
        self.visitor = Visitor.objects.create(full_name='Priya Raman', company_name='Acme Gears')
        self.session = VisitorSession.objects.create(visitor=self.visitor, is_active=True)
        self.api = APIClient()
        self.api.credentials(HTTP_X_SESSION_TOKEN=str(self.session.session_token))

    def tearDown(self):
        ai_orchestrator.client = self._client

    def open_chat(self, product, api=None):
        return (api or self.api).post(CREATE, {'product_id': str(product.id)}, format='json')

    # P01 ------------------------------------------------------------------
    def test_p01_product_chat_creates_scoped_conversation_with_introduction(self):
        res = self.open_chat(self.buy)
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['product']['id'], str(self.buy.id))
        self.assertEqual(body['product']['name'], 'CALBUY')
        self.assertFalse(body['resumed'])
        conv = Conversation.objects.get(id=body['conversation_id'])
        self.assertEqual(conv.product_id, self.buy.id)
        intro = body['initial_message']
        self.assertTrue(intro['is_product_introduction'])
        self.assertEqual(intro['product_scope']['id'], str(self.buy.id))
        self.assertIn('CALBUY', intro['content'])
        self.assertTrue(intro['quick_replies'])
        # Contextual suggestions name this product's own capabilities, never another product.
        self.assertTrue(intro['quick_replies'])
        self.assertFalse(any('CALTIMS' in q or 'palmvein' in q for q in intro['quick_replies']))

    # P02 ------------------------------------------------------------------
    def test_p02_reopen_resumes_without_duplicate_introduction(self):
        first = self.open_chat(self.buy).json()
        second = self.open_chat(self.buy)
        self.assertEqual(second.status_code, 200)
        self.assertTrue(second.json()['resumed'])
        self.assertEqual(second.json()['conversation_id'], first['conversation_id'])
        conv = Conversation.objects.get(id=first['conversation_id'])
        self.assertEqual(conv.messages.filter(role='assistant').count(), 1)
        self.assertEqual(Conversation.objects.filter(product=self.buy, session=self.session).count(), 1)

    # P03 ------------------------------------------------------------------
    def test_p03_unapproved_unknown_or_malformed_product_is_refused(self):
        draft = Product.objects.create(name='Draft Thing', slug='draft-thing', description='x', status='draft')
        for product_id in (str(draft.id), '00000000-0000-0000-0000-000000000000', 'not-a-uuid'):
            res = self.api.post(CREATE, {'product_id': product_id}, format='json')
            self.assertEqual(res.status_code, 404, product_id)
        self.assertFalse(Conversation.objects.filter(visitor=self.visitor).exists())
        self.assertEqual(APIClient().post(CREATE, {'product_id': str(self.buy.id)}, format='json').status_code, 401)

    # P04 ------------------------------------------------------------------
    def test_p04_introduction_uses_only_validated_evidence_and_states_limitations(self):
        intro = self.open_chat(self.buy).json()['initial_message']['content']
        self.assertIn('configurable approval chains', intro)
        self.assertIn('Approval chains are configured per plant.', intro)
        self.assertNotIn('palmvein', intro)
        # An unvalidated record (description not in the approved document) is never shown.
        bare = Product.objects.create(name='CALRIMS', slug='calrims', description='Recruitment catalog entry.')
        ProductCapability.objects.create(product=bare, name='x', description='Invented AI hiring oracle',
                                         source_reference='Nothing', is_verified=True)
        text = self.open_chat(bare).json()['initial_message']['content']
        self.assertNotIn('Invented AI hiring oracle', text)
        self.assertNotIn('completed documentation review', text)
        self.assertIn('Detailed CALRIMS documentation has not been published yet', text)
        self.assertFalse(ProductCapability.objects.filter(product=bare, is_verified=False).exists())

    # P05 ------------------------------------------------------------------
    def test_p05_retrieval_is_isolated_by_product_foreign_key(self):
        knowledge, sources = ai_orchestrator.get_grounded_knowledge(
            'palmvein shift attendance approval chains', {'intent': 'caldim_product_inquiry'},
            product_id=str(self.buy.id))
        self.assertIn('CALBUY', knowledge)
        self.assertNotIn('CALTIMS', knowledge)
        self.assertNotIn('palmvein', knowledge)
        self.assertFalse(any('CALTIMS' in s for s in sources))

    def _provider(self, captured, reply):
        def fake(contents, system_prompt, *args, **kwargs):
            captured.append(system_prompt)
            return reply, '', []
        return fake

    # P06 ------------------------------------------------------------------
    def test_p06_prompt_and_evidence_contain_only_the_scoped_product(self):
        conv = Conversation.objects.get(id=self.open_chat(self.buy).json()['conversation_id'])
        captured = []
        reply = {'reply': 'ok', 'stage': 'discovery', 'context_state': {}, 'quick_replies': [],
                 'product_fit': {'status': 'evaluating', 'matched_products': []}}
        ai_orchestrator.client = MagicMock()
        with patch.object(ai_orchestrator, '_generate_provider_response', side_effect=self._provider(captured, reply)), \
                patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False):
            generated = ai_orchestrator.generate_staged_turn(conv, 'How are approvals handled?')
        self.assertEqual(captured, [])                    # product chat sends nothing to the provider
        reply = generated.response['reply']
        self.assertIn('configurable approval chains', reply)
        self.assertNotIn('palmvein', reply)
        self.assertNotIn(str(self.tims_doc.id), reply)
        self.assertEqual([p.name for p in generated.approved_catalog], ['CALBUY'])
        self.assertEqual(generated.product_id, str(self.buy.id))
        self.assertEqual(generated.response['product_scope']['id'], str(self.buy.id))

    # P07 ------------------------------------------------------------------
    def test_p07_other_product_question_is_redirected_without_provider_call(self):
        conv = Conversation.objects.get(id=self.open_chat(self.buy).json()['conversation_id'])
        ai_orchestrator.client = MagicMock()
        with patch.object(ai_orchestrator, '_generate_provider_response') as provider:
            generated = ai_orchestrator.generate_staged_turn(conv, 'Does CALTIMS support palmvein attendance?')
        provider.assert_not_called()
        response = generated.response
        self.assertIn('This conversation is focused on CALBUY', response['reply'])
        self.assertIn('open its dedicated product chat', response['reply'])
        self.assertEqual(response['product_switch']['id'], str(self.tims.id))
        self.assertNotIn('palmvein', response['reply'])
        conv.refresh_from_db()
        self.assertEqual(conv.product_id, self.buy.id)

    def test_p07b_alias_detection_ignores_generic_words_and_scoped_product(self):
        scope = scope_of(self.buy)
        products = Product.objects.all()
        self.assertIsNone(other_product_mentioned('How does CALBUY manage vendors?', scope, products))
        self.assertIsNone(other_product_mentioned('We track time in spreadsheets', scope, products))
        self.assertEqual(other_product_mentioned('compare with caltims', scope, products).id, str(self.tims.id))

    # P08 ------------------------------------------------------------------
    def test_p08_snapshot_carries_scope_and_commit_rejects_scope_change(self):
        from apps.ai.staged_generation import revalidate_snapshot_for_commit
        from apps.ai.turn_contracts import prepare_turn_snapshot
        conv = Conversation.objects.get(id=self.open_chat(self.buy).json()['conversation_id'])
        msg = ConversationMessage.objects.create(conversation=conv, role='user', content='Approval workflow?')
        snapshot = prepare_turn_snapshot(session_token=self.session.session_token, conversation_id=conv.id,
                                         message_id=msg.id)
        self.assertEqual(dict(snapshot.conversation.values)['product'], str(self.buy.id))
        generated = ai_orchestrator.generate_staged_turn(conv, msg.content, turn_snapshot=snapshot)
        self.assertEqual(generated.product_id, str(self.buy.id))
        Conversation.objects.filter(id=conv.id).update(product=self.tims)
        conv.refresh_from_db()
        with self.assertRaises(StaleTurn):
            ai_orchestrator.persist_generated_turn(generated, conv)
        with self.assertRaises(StaleContext):
            revalidate_snapshot_for_commit(snapshot, conv)

    # P09 ------------------------------------------------------------------
    def test_p09_queued_turn_persists_product_metadata(self):
        conv = Conversation.objects.get(id=self.open_chat(self.buy).json()['conversation_id'])
        queue_service.enqueue_message(conv, 'Tell me about approval routing', trigger_worker=False)
        queue_service.process_conversation_queue(str(conv.id))
        reply = conv.messages.filter(role='assistant').order_by('-created_at').first()
        self.assertFalse(reply.metadata.get('is_product_introduction'))
        self.assertEqual(reply.metadata['product_scope']['id'], str(self.buy.id))
        self.assertNotIn('CALTIMS', reply.content)
        listed = self.api.get(f'/api/v1/conversations/{conv.id}/messages/').json()
        self.assertEqual(listed[-1]['product_scope']['name'], 'CALBUY')

    # P10 ------------------------------------------------------------------
    def test_p10_regeneration_keeps_product_scope(self):
        conv = Conversation.objects.get(id=self.open_chat(self.buy).json()['conversation_id'])
        queue_service.enqueue_message(conv, 'Tell me about approval routing', trigger_worker=False)
        queue_service.process_conversation_queue(str(conv.id))
        target = conv.messages.filter(role='assistant').order_by('-created_at').first()
        res = self.api.post(f'/api/v1/conversations/{conv.id}/messages/{target.id}/regenerate/', {}, format='json')
        self.assertIn(res.status_code, (200, 202))
        target.refresh_from_db()
        self.assertEqual(target.metadata['product_scope']['id'], str(self.buy.id))

    # P11 ------------------------------------------------------------------
    def test_p11_general_consultation_is_unchanged(self):
        res = self.api.post(CREATE, {'session_id': str(self.session.id)}, format='json')
        self.assertEqual(res.status_code, 201)
        conv = Conversation.objects.get(id=res.json()['conversation_id'])
        self.assertIsNone(conv.product_id)
        self.assertNotIn('product', res.json())
        listing = self.api.get('/api/v1/conversations/').json()['results']
        self.assertIsNone(next(r for r in listing if r['id'] == str(conv.id))['product'])
        captured = []
        ai_orchestrator.client = MagicMock()
        reply = {'reply': 'General guidance.', 'stage': 'discovery', 'context_state': {}, 'quick_replies': []}
        with patch.object(ai_orchestrator, '_generate_provider_response', side_effect=self._provider(captured, reply)), \
                patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=False):
            generated = ai_orchestrator.generate_staged_turn(conv, 'How should we plan inventory audits?')
        self.assertNotIn('PRODUCT-SPECIFIC CHAT', captured[0])
        self.assertIsNone(generated.product_id)
        self.assertNotIn('product_scope', generated.response)

    # P12 ------------------------------------------------------------------
    def test_p12_product_of_existing_conversation_cannot_be_changed(self):
        conv_id = self.open_chat(self.buy).json()['conversation_id']
        res = self.api.patch(f'/api/v1/conversations/{conv_id}/', {'product_id': str(self.tims.id), 'title': 'Renamed'},
                             format='json')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(Conversation.objects.get(id=conv_id).product_id, self.buy.id)
        # Opening another product creates its own conversation instead of switching this one.
        other = self.open_chat(self.tims).json()
        self.assertNotEqual(other['conversation_id'], conv_id)
        self.assertEqual(self.api.get(f'/api/v1/conversations/{conv_id}/').json()['product']['id'], str(self.buy.id))

    # P13 ------------------------------------------------------------------
    def test_p13_other_visitor_cannot_read_or_resume_product_chat(self):
        conv_id = self.open_chat(self.buy).json()['conversation_id']
        other_visitor = Visitor.objects.create(full_name='Other')
        other_session = VisitorSession.objects.create(visitor=other_visitor, is_active=True)
        other = APIClient()
        other.credentials(HTTP_X_SESSION_TOKEN=str(other_session.session_token))
        self.assertEqual(other.get(f'/api/v1/conversations/{conv_id}/').status_code, 403)
        self.assertEqual(other.get(f'/api/v1/conversations/{conv_id}/messages/').status_code, 403)
        self.assertNotEqual(self.open_chat(self.buy, api=other).json()['conversation_id'], conv_id)

    # P14 ------------------------------------------------------------------
    def test_p14_opening_product_chat_sends_no_email_and_calls_no_provider(self):
        ai_orchestrator.client = MagicMock()
        ai_orchestrator.client.models.generate_content.side_effect = AssertionError('provider called')
        from django.core import mail
        mail.outbox.clear()
        self.open_chat(self.buy)
        self.open_chat(self.buy)
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(TranscriptEmailJob.objects.exists())
        ai_orchestrator.client.models.generate_content.assert_not_called()
        self.assertTrue(json.dumps(self.open_chat(self.buy).json()))
