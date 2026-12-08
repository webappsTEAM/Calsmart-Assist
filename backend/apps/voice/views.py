import math
import base64
import hashlib
import logging
import uuid
import requests
from django.conf import settings
from django.db import connection
from rest_framework.views import APIView
from rest_framework.response import Response
from apps.sessions_app.models import VisitorSession
from apps.conversations.models import Conversation, ConversationMessage
from .providers import (decode_audio, transcribe, synthesize, speech_text, split_speech, InvalidAudio, NoSpeech, ProviderUnavailable,
                        transcription_configured, speech_configured, STT_LANGUAGES, TTS_LANGUAGES)
from .vocabulary import build_vocabulary, build_prompt, is_prompt_echo, phrases
from .quota import reserve, admit_decode, stt_status, QuotaExceeded, DuplicateVoiceRequest, MIN_STT_SECONDS


logger = logging.getLogger(__name__)


def transcription_prompt(conversation, language, previous_text):
    """Vocabulary is an aid: transcription continues without it if it cannot be built."""
    try:
        return build_prompt(build_vocabulary(conversation, language), language, previous_text)
    except Exception:
        logger.exception('Speech vocabulary unavailable')
        return ''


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
        session = session_for(request)
        if not session:
            return Response({'error': 'Active session required.'}, status=401)
        on = enabled()
        # Provider readiness lets the UI avoid offering a server feature that cannot work.
        return Response({'enabled': on, 'browser_fallback_enabled': settings.VOICE_BROWSER_FALLBACK_ENABLED, 'max_seconds': settings.VOICE_MAX_RECORD_SECONDS,
                         'server_transcription_available': on and transcription_configured(),
                         'server_speech_available': on and speech_configured(),
                         'max_bytes': settings.VOICE_MAX_UPLOAD_BYTES,
                         'languages': list(STT_LANGUAGES),
                         'speech_languages': list(TTS_LANGUAGES),
                         'live_transcription': on and settings.VOICE_LIVE_TRANSCRIPTION,
                         'segment': {'min_seconds': settings.VOICE_SEGMENT_MIN_SECONDS,
                                     'max_seconds': settings.VOICE_SEGMENT_MAX_SECONDS,
                                     'overlap_ms': settings.VOICE_SEGMENT_OVERLAP_MS},
                         'vad': {'initial_silence_ms': settings.VOICE_VAD_INITIAL_SILENCE_MS,
                                 'end_silence_ms': settings.VOICE_VAD_END_SILENCE_MS,
                                 'pause_ms': settings.VOICE_VAD_PAUSE_MS,
                                 'min_rms': settings.VOICE_VAD_MIN_RMS,
                                 'onset_ms': settings.VOICE_VAD_ONSET_MS},
                         'stt_quota': stt_status(session.id) if on else None})


class VocabularyView(APIView):
    """Published names, correction rules and phrase hints for the visitor's recognizer."""
    authentication_classes = []
    permission_classes = []

    def get(self, request):
        session = session_for(request)
        if not session:
            return Response({'error': 'Active session required.'}, status=401)
        language = request.query_params.get('language', 'auto')
        if language not in STT_LANGUAGES:
            return Response({'error': 'Unsupported language.'}, status=400)
        conversation = None
        cid = request.query_params.get('conversation_id', '')
        if cid:
            try:
                conversation = Conversation.objects.filter(id=uuid.UUID(cid), session=session,
                                                           visitor=session.visitor).first()
            except ValueError:
                conversation = None
            if conversation is None:
                return Response({'error': 'Conversation unavailable.'}, status=403)
        vocabulary = build_vocabulary(conversation, language)
        response = Response({'company': vocabulary['company'], 'corrections': vocabulary['corrections'],
                             'phrases': phrases(vocabulary)})
        response['Cache-Control'] = 'private, no-store'
        return response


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
            if language not in STT_LANGUAGES:
                return Response({'error': 'Unsupported language.'}, status=400)
            # Optional live-dictation metadata, validated and echoed for client-side ordering.
            recording = request.data.get('recording_id')
            recording = str(uuid.UUID(str(recording))) if recording else None
            segment = request.data.get('segment_index')
            segment = int(segment) if segment not in (None, '') else None
            if segment is not None and not 0 <= segment <= 63:
                return Response({'error': 'Invalid segment index.'}, status=400)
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
            reserve(session.id, 'stt', max(MIN_STT_SECONDS, math.ceil(seconds)), rid, fingerprint)
            prompt = transcription_prompt(conversation, language, request.data.get('previous_text', ''))
            text, detected = transcribe(audio, language, prompt)
            if is_prompt_echo(text, prompt):
                text = ''
            quota = stt_status(session.id)
            if not text:
                return Response({'error': 'No speech detected.', 'stt_quota': quota}, status=422)
            # 'language' is what the provider reported (None when it reported nothing).
            return Response({'request_id': str(rid), 'transcript': text, 'language': detected,
                             'requested_language': language, 'recording_id': recording, 'segment_index': segment,
                             'duration_ms': round(seconds * 1000), 'stt_quota': quota})
        except (ValueError, TypeError):
            return Response({'error': 'Invalid request.'}, status=400)
        except NoSpeech:
            # Silence never reaches the provider and reserves no quota.
            return Response({'error': 'No speech detected.'}, status=422)
        except InvalidAudio as exc:
            return Response({'error': str(exc)}, status=400)
        except QuotaExceeded:
            return Response({'error': 'Voice transcription limit reached for now.', 'quota_exhausted': True,
                             'stt_quota': stt_status(session.id)}, status=429)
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
            if language not in TTS_LANGUAGES:
                return Response({'error': 'Unsupported language.'}, status=400)
            message = ConversationMessage.objects.filter(id=mid, conversation=conversation, role='assistant').first()
            if not message or message.metadata.get('is_error'):
                return Response({'error': 'Message unavailable.'}, status=404)
            # Product chat stores a concise narration composed with the answer (no extra model call).
            # It is spoken by default; 'full' speaks the whole answer. Text always comes from the
            # stored message, never from the client.
            variant = request.data.get('variant', 'summary')
            if variant not in ('summary', 'full'):
                return Response({'error': 'Invalid request.'}, status=400)
            narration = (message.metadata or {}).get('speech_text')
            source = narration if variant == 'summary' and isinstance(narration, str) and narration.strip() \
                else message.content
            text = speech_text(source)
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
