import base64
import io
import json
import re
import subprocess
import tempfile
import wave
from array import array
import requests
from django.conf import settings


class InvalidAudio(Exception):
    pass


class ProviderUnavailable(Exception):
    pass


class NoSpeech(InvalidAudio):
    """Decoded audio holds no speech-level signal; never sent to the provider."""


# Languages offered for speech input (Whisper large-v3-turbo supports all of them).
STT_LANGUAGES = ('auto', 'en', 'ta', 'hi', 'te', 'kn', 'ml', 'mr', 'bn', 'gu', 'pa', 'ur')
# Google Cloud Standard TTS locales the application accepts; each still needs a
# verified voice in VOICE_TTS_VOICE_MAP before it can be used.
TTS_LANGUAGES = ('en-IN', 'ta-IN', 'hi-IN', 'te-IN', 'kn-IN', 'ml-IN')
_LANGUAGE_NAMES = {'english': 'en', 'tamil': 'ta', 'hindi': 'hi', 'telugu': 'te', 'kannada': 'kn', 'malayalam': 'ml',
                   'marathi': 'mr', 'bengali': 'bn', 'gujarati': 'gu', 'punjabi': 'pa', 'urdu': 'ur'}


def has_speech(pcm, frame_samples=480, min_frames=5):
    """True when at least min_frames 30 ms frames of 16 kHz s16le PCM reach speech level."""
    samples = array('h')
    samples.frombytes(pcm[:len(pcm) - len(pcm) % 2])
    threshold = settings.VOICE_SERVER_SPEECH_RMS ** 2 * frame_samples
    voiced = 0
    for start in range(0, len(samples) - frame_samples + 1, frame_samples):
        if sum(x * x for x in samples[start:start + frame_samples]) >= threshold:
            voiced += 1
            if voiced >= min_frames:
                return True
    return False


def reported_language(value):
    """Normalise the provider's language field; None when the provider reported none."""
    if not isinstance(value, str) or not value.strip():
        return None
    value = value.strip().lower()
    return _LANGUAGE_NAMES.get(value, value)


def decode_audio(upload):
    if not upload or upload.size <= 0 or upload.size > settings.VOICE_MAX_UPLOAD_BYTES:
        raise InvalidAudio('Audio is empty or exceeds the upload limit.')
    # Decode to bounded mono PCM, not merely a client-declared duration or MIME.
    try:
        with tempfile.TemporaryFile() as source:
            for chunk in upload.chunks():
                source.write(chunk)
            source.seek(0)
            result = subprocess.run(
                ['ffmpeg', '-nostdin', '-v', 'error', '-protocol_whitelist', 'pipe', '-i', 'pipe:0', '-t',
                 str(settings.VOICE_MAX_RECORD_SECONDS + 1), '-ac', '1', '-ar', '16000',
                 '-f', 's16le', 'pipe:1'], stdin=source, stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL, timeout=10, check=True,
            )
    except (OSError, subprocess.SubprocessError):
        raise InvalidAudio('Audio format could not be decoded.')
    pcm = result.stdout
    seconds = len(pcm) / 32000
    if seconds < 0.25 or seconds > settings.VOICE_MAX_RECORD_SECONDS:
        raise InvalidAudio('Audio duration is outside the allowed range.')
    if not has_speech(pcm):
        raise NoSpeech('No speech detected.')
    out = io.BytesIO()
    with wave.open(out, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm)
    return out.getvalue(), seconds


def _groq_keys():
    keys = []
    primary = (getattr(settings, 'GROQ_API_KEY', '') or '').strip()
    if primary:
        keys.append(primary)
    for k in (getattr(settings, 'GROQ_API_KEYS', []) or []):
        k = (k or '').strip()
        if k and k not in keys:
            keys.append(k)
    return keys


def transcribe(audio, language, prompt=''):
    keys = _groq_keys()
    if not keys or settings.GROQ_STT_MODEL != 'whisper-large-v3-turbo':
        raise ProviderUnavailable()
    data = {'model': settings.GROQ_STT_MODEL, 'response_format': 'verbose_json', 'temperature': '0'}
    if prompt:
        data['prompt'] = prompt  # spelling and domain context only
    if language != 'auto':
        data['language'] = language
    last_response = None
    for idx, key in enumerate(keys):
        response = requests.post('https://api.groq.com/openai/v1/audio/transcriptions',
                                 headers={'Authorization': f'Bearer {key}'},
                                 files={'file': ('voice.wav', audio, 'audio/wav')}, data=data,
                                 timeout=settings.VOICE_PROVIDER_TIMEOUT_SECONDS)
        if response.status_code in (401, 403, 429) and idx + 1 < len(keys):
            last_response = response
            continue
        response.raise_for_status()
        payload = response.json()
        # Report only what the provider returned; never substitute the requested hint.
        return str(payload.get('text', '')).strip(), reported_language(payload.get('language'))
    if last_response is not None:
        last_response.raise_for_status()
    raise ProviderUnavailable()


def speech_text(markdown):
    text = re.sub(r'```[\s\S]*?```', ' ', markdown)
    text = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', text)
    text = re.sub(r'https?://\S+', ' ', text)
    text = re.sub(r'[#*_`>|~]', ' ', text)
    return re.sub(r'\s+', ' ', text).strip()


def split_speech(text, byte_limit, max_chunks):
    """Split without dropping Unicode code points; prefer sentence and word breaks."""
    if byte_limit < 4 or max_chunks < 1:
        raise ValueError('Invalid speech limits.')
    chunks = []
    rest = text.strip()
    while rest:
        if len(chunks) >= max_chunks:
            raise ValueError('Message exceeds the speech limit.')
        if len(rest.encode('utf-8')) <= byte_limit:
            chunks.append(rest)
            break
        end = 0
        size = 0
        for char in rest:
            char_size = len(char.encode('utf-8'))
            if size + char_size > byte_limit:
                break
            size += char_size
            end += 1
        prefix = rest[:end]
        sentences = list(re.finditer(r'[.!?।]\s+', prefix))
        if sentences:
            end = sentences[-1].end()
        else:
            space = prefix.rfind(' ')
            if space > 0:
                end = space + 1
        chunks.append(rest[:end].strip())
        rest = rest[end:].lstrip()
    return chunks


def transcription_configured():
    return bool(_groq_keys()) and settings.GROQ_STT_MODEL == 'whisper-large-v3-turbo'


def speech_configured():
    """Offline check (no network) that Google Standard TTS can be attempted.

    Requires a voice map with at least one approved Standard voice and a credentials
    file Application Default Credentials would find (GOOGLE_APPLICATION_CREDENTIALS or
    the gcloud ADC file). Metadata-server credentials are not detected here.
    """
    import os
    try:
        voice_map = json.loads(settings.VOICE_TTS_VOICE_MAP or '{}')
    except ValueError:
        return False
    if not isinstance(voice_map, dict) or not any(
            isinstance(v, str) and v.startswith(f'{k}-Standard-') for k, v in voice_map.items()):
        return False
    path = os.environ.get('GOOGLE_APPLICATION_CREDENTIALS', '')
    if path:
        return os.path.isfile(path)
    try:
        from google.auth import _cloud_sdk
        return os.path.isfile(_cloud_sdk.get_application_default_credentials_path())
    except Exception:
        return False


def synthesize(text, language):
    try:
        voice_map = json.loads(settings.VOICE_TTS_VOICE_MAP)
        voice = voice_map[language]
        if not isinstance(voice, str) or not voice.startswith(language + '-Standard-'):
            raise ValueError()
        import google.auth
        import google.auth.transport.requests
        credentials, _ = google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
        auth_request = google.auth.transport.requests.Request()
        def timed_request(*args, **kwargs):
            kwargs['timeout'] = settings.VOICE_PROVIDER_TIMEOUT_SECONDS
            return auth_request(*args, **kwargs)
        credentials.refresh(timed_request)
    except Exception as exc:
        raise ProviderUnavailable() from exc
    response = requests.post('https://texttospeech.googleapis.com/v1/text:synthesize',
        headers={'Authorization': f'Bearer {credentials.token}'},
        json={'input': {'text': text}, 'voice': {'languageCode': language, 'name': voice},
              'audioConfig': {'audioEncoding': 'MP3'}}, timeout=settings.VOICE_PROVIDER_TIMEOUT_SECONDS)
    response.raise_for_status()
    return base64.b64decode(response.json()['audioContent'], validate=True)
