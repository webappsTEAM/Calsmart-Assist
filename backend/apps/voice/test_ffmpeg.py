import io
import os
import shutil
import subprocess
import tempfile
import unittest
import wave
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, override_settings
from .providers import decode_audio, InvalidAudio


@unittest.skipUnless(shutil.which('ffmpeg'), 'ffmpeg is not on PATH')
class ActualDecodeTests(SimpleTestCase):
    def make_audio(self, suffix, codec, duration=1):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, 'clip' + suffix)
            args = ['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=48000',
                    '-t', str(duration), '-c:a', codec]
            if suffix == '.m4a':
                args += ['-movflags', 'frag_keyframe+empty_moov']
            subprocess.run(args + [path], check=True, timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
            with open(path, 'rb') as handle:
                return handle.read()

    def test_wav_webm_and_m4a_decode_to_mono_pcm(self):
        for suffix, codec in (('.wav', 'pcm_s16le'), ('.webm', 'libopus'), ('.m4a', 'aac')):
            with self.subTest(suffix=suffix):
                data = self.make_audio(suffix, codec)
                result, seconds = decode_audio(SimpleUploadedFile('clip' + suffix, data))
                self.assertGreater(seconds, 0.8)
                with wave.open(io.BytesIO(result), 'rb') as audio:
                    self.assertEqual((audio.getnchannels(), audio.getframerate(), audio.getsampwidth()), (1, 16000, 2))

    def test_bad_and_empty_audio_rejected(self):
        for data in (b'', b'not audio\x00'):
            with self.assertRaises(InvalidAudio):
                decode_audio(SimpleUploadedFile('bad', data))

    @override_settings(VOICE_MAX_RECORD_SECONDS=1)
    def test_excessive_duration_is_rejected(self):
        data = self.make_audio('.wav', 'pcm_s16le', duration=2)
        with self.assertRaises(InvalidAudio):
            decode_audio(SimpleUploadedFile('long.wav', data))

    def test_decoder_timeout_is_handled(self):
        with patch('apps.voice.providers.subprocess.run', side_effect=subprocess.TimeoutExpired('ffmpeg', 10)):
            with self.assertRaises(InvalidAudio):
                decode_audio(SimpleUploadedFile('clip', b'content'))

    def test_transient_file_is_closed_after_decode(self):
        data = self.make_audio('.wav', 'pcm_s16le')
        created = []
        original = tempfile.TemporaryFile
        def tracked():
            handle = original()
            created.append(handle)
            return handle
        with patch('apps.voice.providers.tempfile.TemporaryFile', side_effect=tracked):
            decode_audio(SimpleUploadedFile('clip.wav', data))
        self.assertEqual(len(created), 1)
        self.assertTrue(created[0].closed)
