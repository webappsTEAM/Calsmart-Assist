"""Provider accounting and quota integrity (mocked client; no live provider)."""
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import threading

from django.db import close_old_connections, connection
from django.test import TestCase, TransactionTestCase, override_settings

from apps.ai.intent_service import IntentType
from apps.ai.service import ai_orchestrator
from apps.conversations.models import Conversation, QueuedMessage
from apps.conversations.queue_service import queue_service
from apps.sessions_app.models import VisitorSession
from apps.ai.provider_quota import (GLOBAL_LIMIT_MESSAGE, SESSION_LIMIT_MESSAGE, VISITOR_LIMIT_MESSAGE,
                                    provider_admission, reserve)
from apps.staff.models import AiQuotaReservation, ApiLimitConfig, ApiUsageLog
from apps.visitors.models import Visitor

REPLY = {'reply': 'Map the workflow, measure delays and agree outcomes before choosing tools.', 'stage': 'discovery',
         'context_state': {}, 'quick_replies': []}


def response(tokens=(10, 5)):
    usage = SimpleNamespace(prompt_token_count=tokens[0], candidates_token_count=tokens[1],
                            total_token_count=sum(tokens))
    return SimpleNamespace(text=json.dumps(REPLY), usage_metadata=usage)


class ProviderAccountingTests(TestCase):
    def setUp(self):
        visitor = Visitor.objects.create(full_name='Quota visitor', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=visitor)
        self.conv = Conversation.objects.create(visitor=visitor, session=self.session)
        self.gemini = ApiLimitConfig.objects.create(provider='gemini', total_quota=100, token_quota=1000)
        self.global_cfg = ApiLimitConfig.objects.create(provider='global', total_quota=1000, token_quota=0)
        self.client = MagicMock()

    def run_turn(self, text='How should we reduce dispatch delays?'):
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', self.client), \
             patch.object(ai_orchestrator, 'primary_model', 'gemini-3.5-flash-lite'), \
             patch('apps.ai.service.ResponseQualityValidator.detect_severe_quality_issue', return_value=''), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            return ai_orchestrator.process_turn(self.conv, text)

    def counters(self):
        self.gemini.refresh_from_db(); self.global_cfg.refresh_from_db()
        return (self.gemini.used_requests, self.gemini.used_tokens, self.global_cfg.used_requests)

    def test_q01_success_records_usage_requests_and_tokens(self):
        self.client.models.generate_content.return_value = response()
        result = self.run_turn()
        self.assertFalse(result.get('is_error'))
        log = ApiUsageLog.objects.get(provider='gemini')
        self.assertEqual((log.tokens_consumed, log.prompt_tokens, log.completion_tokens, log.is_error), (15, 10, 5, False))
        self.assertEqual(self.counters(), (1, 15, 1))

    def test_q02_cascade_failures_are_logged_but_not_counted_as_success(self):
        self.client.models.generate_content.side_effect = [RuntimeError('429 quota'), RuntimeError('boom'), response()]
        self.run_turn()
        logs = list(ApiUsageLog.objects.filter(provider='gemini').order_by('created_at'))
        self.assertEqual([l.is_error for l in logs].count(True), 2)
        self.assertTrue(any(l.is_rate_limited for l in logs))
        self.assertEqual(self.counters(), (1, 15, 1))

    def test_q03_all_models_fail_records_every_attempt_and_returns_error(self):
        self.client.models.generate_content.side_effect = RuntimeError('provider down')
        result = self.run_turn()
        self.assertTrue(result['is_error'])
        self.assertEqual(ApiUsageLog.objects.filter(provider='gemini', is_error=True).count(),
                         self.client.models.generate_content.call_count)
        self.assertEqual(self.counters(), (0, 0, 0))

    def test_q04_exhausted_request_quota_fails_closed_before_provider(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(used_requests=100)
        result = self.run_turn()
        self.assertTrue(result['is_error'])
        self.assertIn('quota', result['error_message'].lower())
        self.client.models.generate_content.assert_not_called()
        self.assertFalse(ApiUsageLog.objects.exists())

    def test_q05_exhausted_token_quota_and_global_quota_fail_closed(self):
        for cfg, field, value in ((self.gemini, 'used_tokens', 1000), (self.global_cfg, 'used_requests', 1000)):
            with self.subTest(provider=cfg.provider, field=field):
                ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(used_tokens=0, used_requests=0)
                ApiLimitConfig.objects.filter(pk=self.global_cfg.pk).update(used_requests=0)
                ApiLimitConfig.objects.filter(pk=cfg.pk).update(**{field: value})
                self.client.reset_mock()
                self.assertTrue(self.run_turn()['is_error'])
                self.client.models.generate_content.assert_not_called()

    def test_q06_zero_quota_means_unlimited(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(total_quota=0, token_quota=0, used_requests=10**6)
        self.client.models.generate_content.return_value = response()
        self.assertFalse(self.run_turn().get('is_error'))

    def test_q07_corrective_retry_calls_are_accounted_once_each(self):
        self.client.models.generate_content.side_effect = [response((10, 5)), response((20, 10)),
                                                           SimpleNamespace(text='not json', usage_metadata=None)]
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', self.client), \
             patch('apps.ai.service.ResponseQualityValidator.detect_severe_quality_issue', return_value='too brief'), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info):
            ai_orchestrator.process_turn(self.conv, 'Explain receiving')
        calls = self.client.models.generate_content.call_count
        self.assertEqual(ApiUsageLog.objects.filter(provider='gemini').count(), calls)
        self.assertEqual(ApiUsageLog.objects.filter(endpoint__endswith='#quality_retry').count(), calls - 1)

    @override_settings(QUEUE_EXECUTION_MODE='leased')
    def test_q08_usage_survives_business_rollback_in_queue(self):
        self.client.models.generate_content.return_value = response()
        item = queue_service.enqueue_message(self.conv, 'How should we reduce dispatch delays?', trigger_worker=False)
        info = {'intent': IntentType.GENERAL_KNOWLEDGE, 'domain': 'warehouse'}
        with patch.object(ai_orchestrator, 'client', self.client), \
             patch('apps.ai.service.ResponseQualityValidator.detect_severe_quality_issue', return_value=''), \
             patch('apps.ai.service.intent_classifier.classify', return_value=info), \
             patch('apps.conversations.queue_service.ConversationQueueService._complete_item',
                   side_effect=RuntimeError('business commit failed')):
            queue_service.process_conversation_queue(str(self.conv.id))
        item.refresh_from_db()
        self.assertNotEqual(item.status, 'completed')
        self.assertGreaterEqual(ApiUsageLog.objects.filter(provider='gemini', is_error=False).count(), 1)
        self.assertGreaterEqual(self.counters()[0], 1)

    def test_q09_per_session_limit_is_enforced_before_provider(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(per_session_limit=2)
        self.client.models.generate_content.return_value = response()
        self.assertFalse(self.run_turn('First question about receiving?').get('is_error'))
        self.assertFalse(self.run_turn('Second question about receiving?').get('is_error'))
        calls = self.client.models.generate_content.call_count
        result = self.run_turn('Third question about receiving?')
        self.assertTrue(result['is_error'])
        self.assertIn(SESSION_LIMIT_MESSAGE, result['error_message'])
        self.assertEqual(self.client.models.generate_content.call_count, calls)
        self.assertEqual(AiQuotaReservation.objects.filter(session_id=self.session.id, status='settled').count(), 2)

    def test_q10_per_visitor_limit_spans_sessions(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(per_visitor_limit=1, per_session_limit=0)
        self.client.models.generate_content.return_value = response()
        self.assertFalse(self.run_turn().get('is_error'))
        other_session = VisitorSession.objects.create(visitor=self.conv.visitor)
        self.conv = Conversation.objects.create(visitor=self.conv.visitor, session=other_session)
        result = self.run_turn()
        self.assertIn(VISITOR_LIMIT_MESSAGE, result['error_message'])

    def test_q11_reservation_released_only_without_provider_call_else_uncertain(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(per_session_limit=5)
        with patch.object(ai_orchestrator, '_provider_quota_exhausted', return_value=True):
            self.run_turn()  # admitted, then the defensive check prevents the call
        self.assertEqual(AiQuotaReservation.objects.get().status, 'released')
        with self.assertRaises(RuntimeError):
            with provider_admission(self.conv, True):
                raise RuntimeError('worker died during provider call')
        self.assertEqual(AiQuotaReservation.objects.filter(status='uncertain').count(), 1)
        # Uncertain outcomes keep counting against the session limit.
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(per_session_limit=1)
        self.assertEqual(reserve(self.conv).refusal, SESSION_LIMIT_MESSAGE)

    def test_q12_outstanding_reservations_count_against_global_quota(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(total_quota=2, per_session_limit=0, per_visitor_limit=0)
        self.assertIsNotNone(reserve(self.conv).reservation_id)
        self.assertIsNotNone(reserve(self.conv).reservation_id)
        self.assertEqual(reserve(self.conv).refusal, GLOBAL_LIMIT_MESSAGE)

    def test_q12b_uncertain_outcomes_keep_counting_against_global_quota(self):
        ApiLimitConfig.objects.filter(pk=self.gemini.pk).update(total_quota=1, per_session_limit=0, per_visitor_limit=0)
        with self.assertRaises(RuntimeError):
            with provider_admission(self.conv, True):
                raise RuntimeError('worker died during provider call')
        self.assertEqual(AiQuotaReservation.objects.get().status, 'uncertain')
        self.assertEqual(reserve(self.conv).refusal, GLOBAL_LIMIT_MESSAGE)

    def test_q13_no_live_client_makes_no_reservation(self):
        with provider_admission(self.conv, False) as admission:
            self.assertEqual(admission.refusal, '')
        self.assertFalse(AiQuotaReservation.objects.exists())


class PostgreSQLQuotaConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Requires PostgreSQL row locks and independent connections')
        self.visitor = Visitor.objects.create(full_name='Concurrent quota', company_name='Example')
        self.session = VisitorSession.objects.create(visitor=self.visitor)
        self.conv = Conversation.objects.create(visitor=self.visitor, session=self.session)

    def race(self, conversations):
        barrier = threading.Barrier(len(conversations))
        results, errors = [], []

        def worker(conv):
            close_old_connections()
            try:
                barrier.wait(timeout=10)
                results.append(reserve(conv))
            except BaseException as exc:  # noqa: B902
                errors.append(exc)
            finally:
                connection.close()
        threads = [threading.Thread(target=worker, args=(c,)) for c in conversations]
        for t in threads:
            t.start()
        for t in threads:
            t.join(30)
        self.assertEqual(errors, [])
        return [r for r in results if r.reservation_id]

    def test_pq01_simultaneous_requests_cannot_exceed_session_limit(self):
        ApiLimitConfig.objects.create(provider='gemini', per_session_limit=3, per_visitor_limit=0, total_quota=0)
        admitted = self.race([self.conv] * 12)
        self.assertEqual(len(admitted), 3)
        self.assertEqual(AiQuotaReservation.objects.filter(session_id=self.session.id).count(), 3)

    def test_pq02_simultaneous_requests_cannot_exceed_global_quota(self):
        ApiLimitConfig.objects.create(provider='gemini', per_session_limit=0, per_visitor_limit=0,
                                      total_quota=10, used_requests=6)
        conversations = []
        for i in range(10):
            visitor = Visitor.objects.create(full_name=f'V{i}', company_name='Example')
            session = VisitorSession.objects.create(visitor=visitor)
            conversations.append(Conversation.objects.create(visitor=visitor, session=session))
        self.assertEqual(len(self.race(conversations)), 4)

    def test_pq03_gemini_row_created_concurrently_without_errors(self):
        self.assertFalse(ApiLimitConfig.objects.filter(provider='gemini').exists())
        admitted = self.race([self.conv] * 6)  # defaults: per_session_limit 25
        self.assertEqual(len(admitted), 6)
        self.assertEqual(ApiLimitConfig.objects.filter(provider='gemini').count(), 1)
