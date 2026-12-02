import base64
import io
import json
import re
import subprocess
import tempfile
import wave
import requests
from django.conf import settings


class InvalidAudio(Exception):
    pass


class ProviderUnavailable(Exception):
    pass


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
    out = io.BytesIO()
    with wave.open(out, 'wb') as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(16000)
        wav.writeframes(pcm)
    return out.getvalue(), seconds


def transcribe(audio, language):
    if not settings.GROQ_API_KEY or settings.GROQ_STT_MODEL != 'whisper-large-v3-turbo':
        raise ProviderUnavailable()
    data = {'model': settings.GROQ_STT_MODEL, 'response_format': 'verbose_json'}
    if language != 'auto':
        data['language'] = language
    response = requests.post('https://api.groq.com/openai/v1/audio/transcriptions',
                             headers={'Authorization': f'Bearer {settings.GROQ_API_KEY}'},
                             files={'file': ('voice.wav', audio, 'audio/wav')}, data=data,
                             timeout=settings.VOICE_PROVIDER_TIMEOUT_SECONDS)
    response.raise_for_status()
    payload = response.json()
    return str(payload.get('text', '')).strip(), str(payload.get('language', language))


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
