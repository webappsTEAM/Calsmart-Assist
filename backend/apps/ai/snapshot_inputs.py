"""Adapters from immutable snapshots to the existing prompt and fallback logic.

Adapters are transient generation inputs, not ORM objects or authorization to
persist. The caller must still validate the snapshot at the commit boundary.
"""
import json
from types import SimpleNamespace
from django.core.files.storage import default_storage


class _SnapshotFile:
    def __init__(self, name):
        self.name = name

    @property
    def path(self):
        return default_storage.path(self.name)


class _SnapshotDocuments:
    def __init__(self, documents):
        self.documents = documents

    def filter(self, **criteria):
        return _SnapshotDocuments(tuple(d for d in self.documents if all(getattr(d, k, None) == v for k, v in criteria.items())))

    def exists(self):
        return bool(self.documents)

    def __iter__(self):
        return iter(self.documents)


class _SnapshotMessages:
    def __init__(self, messages):
        self.messages = messages

    def order_by(self, field):
        if field not in ('created_at', '-created_at'):
            raise ValueError('Unsupported snapshot message ordering')
        return tuple(reversed(self.messages)) if field.startswith('-') else self.messages


def _document(snapshot):
    values = dict(snapshot.values)
    extension = (values.get('file_extension') or '').lower()
    values['is_image'] = extension in ('.png', '.jpg', '.jpeg', '.webp')
    values['normalized_mime_type'] = {'.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.webp': 'image/webp', '.pdf': 'application/pdf'}.get(extension, values.get('file_type') or 'application/octet-stream')
    values['file'] = _SnapshotFile(values.get('file') or '')
    return SimpleNamespace(**values)


def snapshot_generation_inputs(snapshot):
    visitor = SimpleNamespace(**dict(snapshot.visitor.values))
    defaults = dict(facts=[], business_domain='', primary_problem='', proposed_solution='', functional_modules=[],
                    discovered_industry='', current_focus='', known_so_far='', still_to_clarify='',
                    implementation_roadmap=[], active_roadmap_phase=None)
    defaults.update(dict(snapshot.consultation.values))
    defaults.update((key, json.loads(value)) for key, value in snapshot.consultation.json_fields)
    state = SimpleNamespace(**defaults)
    documents = tuple(_document(d) for d in snapshot.implicit_attachments)
    conversation_values = dict(snapshot.conversation.values)
    history = tuple(SimpleNamespace(id=m.id, role=m.role, content=m.content, metadata=dict(m.metadata or ()))
                    for m in snapshot.history)
    conversation_values.update(visitor=visitor, consultation_state=state, uploaded_documents=_SnapshotDocuments(documents),
                               messages=_SnapshotMessages(history), _snapshot_only=True)
    conversation = SimpleNamespace(**conversation_values)
    return visitor, state, conversation, documents
