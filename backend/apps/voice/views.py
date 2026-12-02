import math
import base64
import hashlib
import uuid
import requests
from django.conf import settings
from django.db import connection
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from .providers import decode_audio, transcribe, synthesize, speech_text, split_speech, InvalidAudio, ProviderUnavailable
from .quota import reserve, admit_decode, QuotaExceeded, DuplicateVoiceRequest


def session_for(request):
    try:
        token = uuid.UUID(request.headers.get('X-Session-Token', ''))
    except (ValueError, TypeError, AttributeError):
        return None
    return VisitorSession.objects.filter(session_token=token, is_active=True).first()


def enabled():
    # SQLite lacks SELECT FOR UPDATE and cannot safely enforce shared quotas.
    return settings.VOICE_ENABLED and connection.vendor == 'postgresql'


def owned(request):
    session = session_for(request)
    if not session:
        return None, None
    try:
        cid = uuid.UUID(str(request.data.get('conversation_id', '')))
    except (ValueError, TypeError, AttributeError):
        return session, None
    return session, Conversation.objects.filter(id=cid, session=session, visitor=session.visitor).first()


def request_id(request):
    return uuid.UUID(str(request.data.get('request_id', '')))


class ConfigView(APIView):
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        if not session_for(request):
            return Response({'error': 'Active session required.'}, status=401)
        return Response({'enabled': enabled(), 'browser_fallback_enabled': settings.VOICE_BROWSER_FALLBACK_ENABLED, 'max_seconds': settings.VOICE_MAX_RECORD_SECONDS,
                         'max_bytes': settings.VOICE_MAX_UPLOAD_BYTES,
                         'languages': ['auto', 'en', 'ta', 'hi']})


class TranscribeView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        if not enabled():
            return Response({'error': 'Voice is unavailable.'}, status=503)
        session, conversation = owned(request)
        if not session:
            return Response({'error': 'Active session required.'}, status=401)
        if not conversation:
            return Response({'error': 'Conversation unavailable.'}, status=403)
        try:
            rid = request_id(request)
            language = request.data.get('language', 'auto')
            if language not in ('auto', 'en', 'ta', 'hi'):
                return Response({'error': 'Unsupported language.'}, status=400)
            if not settings.GROQ_API_KEY:
                raise ProviderUnavailable()
            upload = request.FILES.get('audio')
            if not upload or upload.size <= 0:
                return Response({'error': 'Audio is required.'}, status=400)
            if upload.size > settings.VOICE_MAX_UPLOAD_BYTES:
                return Response({'error': 'Audio exceeds the upload limit.'}, status=413)
            admit_decode(session.id)
            audio, seconds = decode_audio(upload)
            fingerprint = hashlib.sha256(language.encode() + b'\0' + audio).hexdigest()
            reserve(session.id, 'stt', max(10, math.ceil(seconds)), rid, fingerprint)
            text, detected = transcribe(audio, language)
            if not text:
                return Response({'error': 'No speech detected.'}, status=422)
            return Response({'request_id': str(rid), 'transcript': text, 'language': detected,
                             'duration_ms': round(seconds * 1000)})
        except (ValueError, TypeError):
            return Response({'error': 'Invalid request.'}, status=400)
        except InvalidAudio as exc:
            return Response({'error': str(exc)}, status=400)
        except QuotaExceeded:
            return Response({'error': 'Voice quota exhausted or request already used.'}, status=429)
        except DuplicateVoiceRequest as exc:
            return Response({'error': str(exc)}, status=409)
        except ProviderUnavailable:
            return Response({'error': 'Speech provider unavailable.'}, status=503)
        except requests.Timeout:
            return Response({'error': 'Speech provider timed out.'}, status=504)
        except (requests.RequestException, KeyError):
            return Response({'error': 'Speech provider failed.'}, status=502)


class SynthesizeView(APIView):
    authentication_classes = []
    permission_classes = []

    def post(self, request):
        if not enabled():
            return Response({'error': 'Voice is unavailable.'}, status=503)
        session, conversation = owned(request)
        if not session:
            return Response({'error': 'Active session required.'}, status=401)
        if not conversation:
            return Response({'error': 'Conversation unavailable.'}, status=403)
        try:
            rid = request_id(request)
            mid = uuid.UUID(str(request.data.get('message_id', '')))
            language = request.data.get('language', 'en-IN')
            if language not in ('en-IN', 'ta-IN', 'hi-IN'):
                return Response({'error': 'Unsupported language.'}, status=400)
            message = ConversationMessage.objects.filter(id=mid, conversation=conversation, role='assistant').first()
            if not message or message.metadata.get('is_error'):
                return Response({'error': 'Message unavailable.'}, status=404)
            text = speech_text(message.content)
            if not text:
                return Response({'error': 'Message is empty or too long to speak.'}, status=400)
            chunks = split_speech(text, min(settings.VOICE_TTS_MAX_BYTES, 5000), settings.VOICE_TTS_MAX_CHUNKS)
            fingerprint = hashlib.sha256(f'{conversation.id}:{message.id}:{language}:'.encode() + text.encode('utf-8')).hexdigest()
            reserve(session.id, 'tts', len(text), rid, fingerprint)
            clips = []
            for chunk in chunks:
                if not VisitorSession.objects.filter(id=session.id, is_active=True).exists():
                    return Response({'error': 'Session ended during synthesis.'}, status=403)
                clips.append(base64.b64encode(synthesize(chunk, language)).decode('ascii'))
            response = Response({'audio_chunks': clips, 'mime_type': 'audio/mpeg'})
            response['Cache-Control'] = 'private, no-store'
            return response
        except (ValueError, TypeError):
            return Response({'error': 'Invalid request.'}, status=400)
        except QuotaExceeded:
            return Response({'error': 'Voice quota exhausted or request already used.'}, status=429)
        except DuplicateVoiceRequest as exc:
            return Response({'error': str(exc)}, status=409)
        except ProviderUnavailable:
            return Response({'error': 'Speech provider unavailable.'}, status=503)
        except requests.Timeout:
            return Response({'error': 'Speech provider timed out.'}, status=504)
        except (requests.RequestException, KeyError):
            return Response({'error': 'Speech provider failed.'}, status=502)
