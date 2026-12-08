"""Unit tests for GeminiKeyPool round-robin assignment, failover, and full-pool reset."""
import json
from types import SimpleNamespace
from django.test import SimpleTestCase, override_settings

from apps.ai.key_pool import GeminiKeyPool, is_key_switchable_error
from apps.ai.service import AIOrchestrator


class _FakeModels:
    def __init__(self, key, behavior):
        self.key = key
        self.behavior = behavior

    def generate_content(self, **kwargs):
        return self.behavior(self.key, kwargs.get('model'))


class _FakeClient:
    def __init__(self, key, behavior):
        self.models = _FakeModels(key, behavior)


class GeminiKeyPoolTests(SimpleTestCase):
    def test_round_robin_wraps_across_keys(self):
        pool = GeminiKeyPool(['k1', 'k2', 'k3'])
        self.assertEqual([o[0][1] for o in (pool.acquire_key_order(), pool.acquire_key_order(), pool.acquire_key_order(), pool.acquire_key_order())],
                         ['k1', 'k2', 'k3', 'k1'])

    def test_failed_key_is_skipped_and_all_expired_resets_to_key_1(self):
        now = [100.0]
        pool = GeminiKeyPool(['k1', 'k2', 'k3'], time_fn=lambda: now[0], default_cooldown=60.0)
        order1 = pool.acquire_key_order()
        self.assertEqual(order1[0], (1, 'k1'))
        pool.mark_failed(1, Exception('429 RESOURCE_EXHAUSTED'))
        order2 = pool.acquire_key_order()
        self.assertEqual(order2[0], (2, 'k2'))
        pool.mark_failed(2, Exception('402 prepayment credits depleted'))
        order3 = pool.acquire_key_order()
        self.assertEqual(order3[0], (3, 'k3'))
        pool.mark_failed(3, Exception('429 quota exceeded'))
        # All 3 keys exhausted -> resets cooldowns and restarts from key #1
        order4 = pool.acquire_key_order()
        self.assertEqual(order4[0], (1, 'k1'))

    def test_orchestrator_failover_switches_to_next_key_on_quota_error(self):
        calls = []

        def behavior(key, model):
            calls.append((key, model))
            if key == 'k1':
                raise RuntimeError('429 RESOURCE_EXHAUSTED: quota exceeded')
            payload = {
                'reply': 'Hello! Here is a complete practical overview for your business.',
                'quick_replies': ['How does stock tracking work?', 'Show an example', 'What affects cost?'],
            }
            return SimpleNamespace(
                text=json.dumps(payload),
                usage_metadata=SimpleNamespace(prompt_token_count=10, candidates_token_count=20, total_token_count=30),
            )

        with override_settings(GEMINI_API_KEYS=['k1', 'k2'], GEMINI_API_KEY='k1', GEMINI_MODEL='gemini-3.5-flash-lite'):
            orch = AIOrchestrator()
            orch.key_pool = GeminiKeyPool(['k1', 'k2'], client_factory=lambda k: _FakeClient(k, behavior))
            orch.client = orch.key_pool.get_client('k1')
            parsed, err, telemetry = orch._generate_provider_response(
                ['prompt'], 'sys', 'Hi, I need stock tracking', {}, {}, 'prompt', 1
            )
        self.assertIsNotNone(parsed)
        self.assertIn('complete practical overview', parsed['reply'])
        self.assertEqual([c[0] for c in calls], ['k1', 'k2'])
        self.assertTrue(telemetry[0]['is_error'])
        self.assertFalse(telemetry[1]['is_error'])

    def test_switchable_error_detection(self):
        self.assertTrue(is_key_switchable_error(Exception('429 RESOURCE_EXHAUSTED')))
        self.assertTrue(is_key_switchable_error(Exception('402 Your prepayment credits are depleted')))
        self.assertTrue(is_key_switchable_error(Exception('503 UNAVAILABLE')))
        self.assertFalse(is_key_switchable_error(Exception('404 NOT_FOUND model does not exist')))
