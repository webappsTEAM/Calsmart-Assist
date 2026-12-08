"""Staff management of speech vocabulary (aliases, mis-hearings, business terms)."""
import re
import uuid
from rest_framework.views import APIView
from rest_framework.response import Response

from apps.core.models import ActivityAuditLog
from apps.core.permissions import IsStaffAdmin, IsStaffManagerOrAdmin
from .models import SpeechVocabularyTerm
from .providers import STT_LANGUAGES
from .vocabulary import build_vocabulary

LIST_FIELDS = ('aliases', 'alternatives', 'ordinary_cues')
_PRIVATE = re.compile(r'@|://|\d{5,}')


def _serialize(row):
    return {'id': str(row.id), 'canonical': row.canonical, 'kind': row.kind, 'aliases': row.aliases,
            'alternatives': row.alternatives, 'ordinary_cues': row.ordinary_cues,
            'product_name': row.product_name, 'language': row.language, 'enabled': row.enabled}


def _text(value, limit, label, required=True):
    value = ' '.join(str(value or '').split())
    if (required and len(value) < 2) or len(value) > limit or _PRIVATE.search(value):
        raise ValueError(f'{label} is missing, too long, or looks like contact or account data.')
    return value


def _clean(data, row):
    if 'canonical' in data or row.canonical == '':
        row.canonical = _text(data.get('canonical'), 80, 'Name')
    if 'kind' in data:
        if data['kind'] not in dict(SpeechVocabularyTerm.KIND_CHOICES):
            raise ValueError('Unknown kind.')
        row.kind = data['kind']
    if 'language' in data:
        if data['language'] != 'any' and (data['language'] == 'auto' or data['language'] not in STT_LANGUAGES):
            raise ValueError('Unknown language.')
        row.language = data['language']
    if 'product_name' in data:
        row.product_name = _text(data['product_name'], 255, 'Product', required=False)
    for field in LIST_FIELDS:
        if field in data:
            values = data[field]
            if not isinstance(values, list) or len(values) > 20:
                raise ValueError('Provide at most 20 entries per list.')
            setattr(row, field, [_text(v, 60, 'Entry') for v in values if str(v).strip()])
    if 'enabled' in data:
        row.enabled = bool(data['enabled'])
    clash = SpeechVocabularyTerm.objects.filter(canonical__iexact=row.canonical, language=row.language).exclude(id=row.id)
    if clash.exists():
        raise ValueError('An entry for this name and language already exists.')


def _audit(request, action, row):
    ActivityAuditLog.objects.create(actor_type='staff', actor_id=str(request.user.pk), action=action,
                                    resource_type='speech_vocabulary', resource_id=str(row.id),
                                    details={'canonical': row.canonical, 'enabled': row.enabled})


class SpeechVocabularyView(APIView):
    def get_permissions(self):
        if self.request.method in ('POST', 'PATCH'):
            return [IsStaffAdmin()]
        return [IsStaffManagerOrAdmin()]

    def get(self, request):
        return Response({'entries': [_serialize(r) for r in SpeechVocabularyTerm.objects.all()],
                         'published_names': build_vocabulary()['names'],
                         'languages': ['any'] + [c for c in STT_LANGUAGES if c != 'auto']})

    def post(self, request):
        return self._save(request, SpeechVocabularyTerm(canonical=''), 'speech_vocabulary_create', 201)

    def patch(self, request, entry_id=None):
        try:
            row = SpeechVocabularyTerm.objects.filter(id=uuid.UUID(str(entry_id))).first()
        except ValueError:
            row = None
        if row is None:
            return Response({'error': 'Entry not found.'}, status=404)
        return self._save(request, row, 'speech_vocabulary_update', 200)

    def _save(self, request, row, action, status):
        try:
            _clean(request.data, row)
        except (ValueError, TypeError) as exc:
            return Response({'error': str(exc)}, status=400)
        row.save()
        _audit(request, action, row)
        return Response(_serialize(row), status=status)
