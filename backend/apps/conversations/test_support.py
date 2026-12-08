"""Test seam for leased-mode queue execution.

Leased mode calls `generate_staged_turn` (outside any transaction) and then
`persist_generated_turn` (inside the fenced commit). `mocked_turns` replaces the
pair with a provider-like hook that runs during generation and a result hook
that runs during persistence, mirroring how older tests mocked `process_turn`.
"""
import json
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import patch

from apps.ai.service import ai_orchestrator


@contextmanager
def mocked_turns(result=None, on_generate=None, on_persist=None, telemetry=()):
    """result: dict or callable(conv, text, **kwargs) -> dict, evaluated at persistence.
    on_generate(conv, text, **kwargs): runs during generation (no transaction held).
    on_persist(conv, text): runs inside the fenced commit before the result is returned."""
    calls = []

    def generate(conv, text, **kwargs):
        calls.append(text)
        if on_generate:
            on_generate(conv, text, **kwargs)
        return SimpleNamespace(conversation_id=str(conv.id), text=text, kwargs=kwargs,
                               telemetry_json=json.dumps(list(telemetry)))

    def persist(generated, conv, telemetry_recorded=False):
        if on_persist:
            on_persist(conv, generated.text)
        value = result(conv, generated.text, **generated.kwargs) if callable(result) else result
        return dict(value or {'reply': 'Reply ' + generated.text, 'stage': 'discovery',
                              'context_state': {}, 'quick_replies': []})

    with patch.object(ai_orchestrator, 'generate_staged_turn', side_effect=generate), \
         patch.object(ai_orchestrator, 'persist_generated_turn', side_effect=persist):
        yield calls
