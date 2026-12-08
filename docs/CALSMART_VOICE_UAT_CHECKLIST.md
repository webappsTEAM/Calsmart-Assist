# Calsmart Assist voice owner acceptance

Status (2026-12-06, final acceptance): every owner test below is still **pending**. Voice is disabled by default (`VOICE_ENABLED` unset). `GROQ_API_KEY` alone does not enable it, and enabling it on a non-PostgreSQL database fails closed (`apps.voice.test_voice_defaults` V01–V04). No physical microphone or speaker test has been performed by the implementation agent. Synthetic browser media is not device evidence.

## Automated browser evidence (synthetic media, mocked API)

`frontend/e2e/voice.pw.ts`: a typed draft is preserved, a transcript is appended without auto-send, cancel discards the recording, browser speech fallback is off until the visitor opts in, and reply autoplay is off by default.

| Browser project | Host | Recording path exercised | Result |
|---|---|---|---|
| Chrome desktop, Chrome mobile viewport | Windows workstation | Real `MediaRecorder` with fake media device | pass |
| Firefox desktop | Windows workstation (test-only `MOZ_DISABLE_CONTENT_SANDBOX=1`) | Real `MediaRecorder` with fake media | pass |
| WebKit desktop | Windows workstation | — | cannot launch: Windows Code Integrity blocks Playwright's unsigned WebKit DLLs (`0xC0E90002`, events 3033/3077). Not bypassed |
| WebKit desktop | `mcr.microsoft.com/playwright:v1.65.2-noble` Linux container | **Unsupported-browser fallback only.** The build exposes a secure context and `getUserMedia` but no `MediaRecorder` (`{"secure":true,"getUserMedia":"function","mediaRecorder":"undefined"}`) | pass. The fallback message is shown, the draft is preserved, there are no transcription or send calls, and the send button still works |

Real recording in Safari (macOS and iOS) is therefore **unverified** and is covered by the "Mobile devices" and "Browser fallback" owner cases below. Run them on a physical iPhone/iPad and a Mac.

**Production remains NO-GO.** Do not run live provider tests until the account owner has approved processing, terms, billing and quota exposure. Use synthetic or specifically consented samples. Do not put keys in source control, screenshots or evidence.

## Local setup (Windows PowerShell)

1. Start an isolated PostgreSQL 16 instance, choosing a private local password and an unused port. For example, replace the placeholders in `docker run --name calsmart-uat-db -e POSTGRES_USER=calsmart -e POSTGRES_PASSWORD=<private-password> -e POSTGRES_DB=calsmart -p 127.0.0.1:5432:5432 -d postgres:16-alpine`. Do not reuse production data.
2. From the repository root activate `backend\venv\Scripts\Activate.ps1`, then run `python -m pip install -r backend\requirements.txt`.
3. Install an approved Windows ffmpeg distribution, add its `bin` directory to PATH, open a new shell and verify `ffmpeg -version`.
4. Set `DATABASE_URL` privately to the isolated PostgreSQL URL. Configure `GROQ_API_KEY` as a server-only secret. Configure Google Application Default Credentials with `gcloud auth application-default login` for an approved project or a least-privilege workload identity; set `GOOGLE_CLOUD_PROJECT` as appropriate.
5. Verify the project's available Standard voice IDs with the [Google voices list](https://cloud.google.com/text-to-speech/docs/list-voices-and-types). Set `VOICE_TTS_VOICE_MAP` to a JSON object mapping the desired locales to approved Standard IDs. Do not guess IDs or use other voice families.
6. Set the voice quota values in `.env.example` below the actual isolated provider/account limits. Check all other users of the billing scope. Google requires billing and can charge above its allowance; application counters do not guarantee zero cost. Set `VOICE_ENABLED=true` only for this local UAT. Browser fallback additionally requires `VOICE_BROWSER_FALLBACK_ENABLED=true` and visitor consent.
7. Run `python backend\manage.py migrate`, then `python backend\manage.py runserver 127.0.0.1:8000`. In a second shell run `cd frontend`, `npm ci`, and `npm run dev`. Open the local Vite URL; localhost is a secure microphone origin. Register an isolated test visitor and use the microphone and speaker controls. Keep production `VOICE_ENABLED=false`.

## Local Docker voice UAT stack (2026-12-07) — recommended

This replaces steps 1–3 and 7 above: it uses the final backend image, which already contains ffmpeg.

- **Files:**
  - `docker/uat/docker-compose.voice-uat.yml` (project `calsmart-voice-uat`);
  - `docker/uat/voice-uat.env` (git-ignored; holds only the randomly generated local database password).
- **Secrets:** come from `backend/.env`, which is not modified.
- **Isolation:** the stack has its own PostgreSQL 16 volume, so your SQLite database and other projects' databases are untouched.
- **Voice settings:** `VOICE_ENABLED=true` and `VOICE_BROWSER_FALLBACK_ENABLED=true` apply to this stack only. Production defaults are unchanged (`false`).
- **Email:** goes to the console backend, so no real email is sent. OTP uses the mock provider: the code is printed in the backend log.

| Item | Value |
|---|---|
| App (frontend, nginx build with CSP) | http://localhost:8090 (localhost is a secure microphone origin) |
| Backend API (through nginx) | http://localhost:8090/api/v1/ — health: `/api/v1/health/`; the backend has no published port |
| PostgreSQL | `calsmart_voice_uat` on 127.0.0.1:55433; user `calsmart_uat`; password in `docker/uat/voice-uat.env` |
| Redis | internal only |
| Worker | `run_background_worker` (queue, reports, 5-minute document cleanup) |

Commands (PowerShell, repository root):

```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml up -d
```
```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml ps
```
```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml restart backend worker
```
```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml logs -f backend worker
```
```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml stop
```

The stack runs the prebuilt images `calsmart-final-release` and `calsmart-final-frontend`. After a source change, rebuild them (`docker build -f docker/Dockerfile.backend -t calsmart-final-release .` and `docker build -f docker/Dockerfile.frontend -t calsmart-final-frontend .`), then run `up -d`.

To create a staff login for the console, choose your own password; it is not stored anywhere else:

```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml exec backend python manage.py seed_staff_user --username <name> --password <your-password> --role admin
```

Environment changes (`environment:` in the compose file, `VOICE_TTS_VOICE_MAP`, credentials) take effect only after `up -d` recreates the container; `restart` keeps the old environment.

**Startup order (migration race fixed):** a one-shot `migrate` service applies migrations, then exits. `backend` and `worker` start only after it completes successfully (`service_completed_successfully`), run with `RUN_MIGRATIONS=false`, and still refuse to start while `manage.py migrate --check` reports pending migrations. On a fresh database (temporary project, removed afterwards) `migrate` applied 68 migrations, exited 0, then backend and worker started with 0 restarts and no duplicate-key error. The production `docker-compose.yml` uses the same pattern.

### Voice status (2026-12-07)

| Capability | Status in this stack |
|---|---|
| Voice input (Groq Whisper Large V3 Turbo) | Enabled; `GROQ_API_KEY` configured (value not shown). `/voice/config/` reports `server_transcription_available: true` |
| Server speech (Google Cloud Standard TTS) | **Not configured**: no credentials file and an empty `VOICE_TTS_VOICE_MAP`. `/voice/config/` reports `server_speech_available: false` |
| What the visitor sees without Google TTS | Under each reply: "Server speech is not available. To listen, allow browser speech services in Voice options." No Speak button is shown, and the autoplay option is hidden. Browser speech appears only after the visitor ticks the consent box; it is never enabled automatically |
| Autoplay | Off by default; hidden while server speech is unavailable |
| Gemini consultation | `GEMINI_API_KEY` configured. **Every typed or spoken chat message is a live Gemini call** |

The readiness flags are an offline check (key/credentials file present and a `{locale}-Standard-` voice in the map); they make no network request. Credentials from a cloud metadata server are not detected, so on this local stack mount a key file.

### Local UAT quotas (this stack only; production defaults unchanged)

| Requested limit | Setting (where) | Value | Verified on UAT PostgreSQL |
|---|---|---|---|
| STT per-session duration | `VOICE_SESSION_STT_SECONDS` (compose) — reserved seconds per session per day; each recording reserves max(10 s, its length) | 60 s | 2 × 30 s admitted, 3rd refused |
| STT requests per minute | `VOICE_STT_MINUTE_REQUESTS` (compose) — global; also caps decode attempts | 5 | 5 admitted, 6th refused |
| STT requests per day | `VOICE_STT_DAILY_REQUESTS` (compose) | 30 | 30 admitted, 31st refused (minute limit lifted for that check only) |
| TTS characters per session | `VOICE_SESSION_TTS_CHARS` (compose) — per session per month | 3,000 | 3 × 1,000 admitted, 4th refused |
| TTS characters per month | `VOICE_TTS_MONTHLY_CHARS` (compose) | 20,000 | refused once the next request would pass 20,000 |
| Gemini requests per session | `ApiLimitConfig` `gemini.per_session_limit` (database) | 5 | 5 admitted, then "The AI consultation limit for this session has been reached." |
| Gemini requests per visitor per day | `gemini.per_visitor_limit` (rolling 24 h) | 10 | 10 admitted across sessions, then "The daily AI consultation limit for this visitor has been reached." |
| Gemini total requests | `gemini.total_quota` and `global.total_quota` | 20 | 20 admitted, then "Configured AI provider quota is exhausted." |
| Gemini token budget | `gemini.token_quota` (and `global.token_quota`) | 50,000 | at 50,000 used tokens new requests are refused |

All checks ran inside a rolled-back transaction: afterwards 0 reservations and 0 used tokens remained, and no provider was called. Unchanged limits:
- `VOICE_MAX_RECORD_SECONDS` 30;
- `VOICE_STT_HOURLY_SECONDS` / `VOICE_STT_DAILY_SECONDS`, which stay at their defaults (the limits above are tighter).

Limitations, stated rather than hidden:
- Gemini tokens are known only after a call, so one in-flight call can exceed the token budget by its own usage.
- The application counters do not cap provider billing; use the provider-side controls below.
- `used_requests` and `used_tokens` are cumulative. To start a new UAT round, an owner resets them in the staff console.

### Verified without live providers (2026-12-07)

- **Authorization:** transcribe with no session → 401; with another session's conversation → 403; config with an unknown token → 401.
- **Backend voice tests:** `apps.voice` against PostgreSQL passed: 26 tests, exit 0, on a throwaway `test_` database. The 6 skips are 1 SQLite-only test and 5 ffmpeg tests (ffmpeg is not on the Windows host). `apps.voice.test_ffmpeg` passed 5/5 in the rebuilt UAT container. The new readiness tests cover no map, a valid Standard voice with a credentials file, a Wavenet voice, a missing file, invalid JSON, and voice disabled; they assert that no network is used.
- **Browser tests:**
  - `frontend/e2e/voice-io.voiceuat.ts` (`npx playwright test -c playwright.voice-uat.config.ts`): **12/12 passed**, 6 scenarios × Chrome and Firefox. They run against this stack with real sessions. Transcribe and synthesize are **mocked**; the config is real, or real with only `server_speech_available` overridden. Each test ends its session without a report.
  - Existing `frontend/e2e/voice.pw.ts`: 4/4 (Chrome, Chrome mobile viewport, Firefox, WebKit).
  - Vitest: 8/8.
  - `tsc -b --noEmit` and ESLint: clean.

| Scenario | Checked |
|---|---|
| Input and output | Microphone enabled, permission, seconds counter and level meter; stop → upload with the conversation → transcript appended to the draft and still editable; cancel discards the recording and releases the microphone; autoplay off; Speak → real MP3 playback advancing; Pause, Resume and Stop; replay of the same reply served from cache (still 1 synthesize request); starting the microphone stops playback; provider error shown; fallback only after consent |
| Server speech not configured (real config) | The "Server speech is not available…" note appears on both replies; no Speak or autoplay controls; consent unticked; "Speak with browser" appears only after consent; 0 synthesize requests; voice input still enabled |
| Pending request and stale audio, two replies | Stop while reply A is "Preparing audio…" aborts it; other Speak buttons are disabled while a request is pending; reply B then plays and A's late response never plays (1 audio element ever played); switching to A stops B (never two voices); request count is exact |
| Cleanup on conversation switch (New Conversation) | Playing audio stops (Firefox: the pending request is cancelled and its late response never plays) |
| Cleanup on unmount (switch to Product Showcase) | Same assertions |
| Cleanup on logout (End Session & Reset Kiosk → Logout Without Report, real end endpoint, no report) | Same assertions; the stored session is cleared |

- **Replay cost:** replaying the **same** reply in the same language makes no provider request. The cache holds only the most recent reply, so playing a different reply, or the first one again after another, makes one new request.
- **Firefox limitation (exact):** with Playwright's bundled Firefox on this Windows 11 host (fake media streams, `MOZ_DISABLE_CONTENT_SANDBOX=1`, which this host needs), an `<audio>` element for MP3 or WAV never gets past `readyState` 1 and `play()` never resolves; the same fixture plays in Chrome. Playback, Pause, Resume and audible-overlap assertions therefore run in Chrome only, and the Firefox run records a `skipped-playback` annotation. Firefox still covers recording, transcripts, cancellation of pending speech, cleanup of pending requests, errors and consent. **Firefox playback has not passed; check it manually on real desktop Firefox.**
- **Not verified here:**
  - real Groq, Gemini or Google behaviour;
  - Safari/iOS (external requirement: needs an HTTPS origin and a real device);
  - volume (no in-app control; device volume applies).

### Live dictation and automatic language recognition (2026-12-07)

**How it works (provider unchanged: Groq Whisper Large V3 Turbo).** Groq's transcription endpoint is **file based, not streaming**, so "live" dictation is implemented as bounded segmentation:

- The microphone starts as soon as permission is granted. The browser captures PCM audio (Web Audio `ScriptProcessor`) and runs **energy-based voice activity detection** with an adaptive noise floor. The floor learns only from non-speech frames, so steady background noise raises the threshold while speech never trains it away.
- When speech is followed by a natural pause **after at least `VOICE_SEGMENT_MIN_SECONDS`** of audio, that part is cut, encoded as an **independently decodable 16 kHz mono WAV**, and sent to `/voice/transcribe/` while recording continues. Its text is appended to the real chat input.
- Continuous speech with no pause is cut at `VOICE_SEGMENT_MAX_SECONDS`, with `VOICE_SEGMENT_OVERLAP_MS` of overlap. Repeated boundary words are removed by a word-level overlap check (1 word after a forced cut, 2 after a pause, so a deliberately repeated word survives).
- Segments are sent **one at a time, in spoken order**, each with a stable `recording_id`, a `segment_index` and a fresh `request_id`. Every response is checked against the current recording and conversation, so late responses are ignored after Cancel, a conversation switch, logout or unmount.
- **Automatic stop:** after speech, `VOICE_VAD_END_SILENCE_MS` of silence ends the recording. If nothing is heard for `VOICE_VAD_INITIAL_SILENCE_MS`, it stops with "No speech detected. Nothing was sent." Shorter pauses keep recording. The 30 s `VOICE_MAX_RECORD_SECONDS` limit is unchanged.
- **Silence is never sent:** segments without detected speech are dropped in the browser. The server also checks decoded audio (`VOICE_SERVER_SPEECH_RMS`) and answers 422 **before** any quota reservation or provider call.
- **Failure fallback:** if a live segment fails (network, timeout or 5xx), live mode pauses. When recording stops, the untranscribed remainder is sent **once**; already confirmed text is not re-transcribed.
- **Complete-recording fallback:**
  - when remaining quota cannot absorb several requests, the same capture sends one request at the end;
  - browsers without PCM capture use the original MediaRecorder upload unchanged.
- Dictation never sends the message and never calls Gemini; Gemini runs only when the user presses Send.

**Automatic language.** The default is **Auto**: no `language` hint is sent to Groq.
- The language Groq reports is normalised (for example "Tamil" becomes `ta`) and shown as "Auto · Tamil". If Groq reports none, nothing is shown; the requested value is no longer echoed back as if it were detected.
- Text is kept exactly as returned; nothing is translated.
- Manual choices (English, Tamil, Hindi, Telugu, Kannada, Malayalam) are optional and are sent only as a hint.
- **Mixed Tamil–English and Indian-English accuracy is not verified.** Whisper picks one dominant language per segment, and how it renders the code-switched words must be checked with representative real recordings in an authorised live UAT.

**Optional browser live recognition (consent based).** After the visitor ticks "Allow browser speech services", Voice options offers "Instant browser recognition" when the browser has `SpeechRecognition`/`webkitSpeechRecognition` (detected at runtime). Then:
- Interim words are shown and **replaced**, and final results are appended once.
- An unexpected end keeps the words recognised so far.
- Permission, network, no-speech and no-microphone errors have their own messages.
- Audio goes **only** to the browser's service: no Groq request is made in this mode.
- With Auto selected it uses the browser language (`navigator.language`) and says it does not detect languages automatically.
- Browsers without it (for example Firefox) show "not supported" and keep server transcription.

**Reply voice (browser speech).** Voices are read from `speechSynthesis.getVoices()` and refreshed on `voiceschanged`. Resolution order:
1. the voice the user chose in Voice options;
2. an exact locale match;
3. another voice of the same language, preferring the device default (so en-IN falls back to en-GB or en-US).

A Tamil (or other) reply is never given an English voice silently. Instead the app says "No Tamil voice is installed in this browser…" and opens Voice options with a voice selector. With Auto, the reply language comes from its script (Tamil, Devanagari, Telugu, Kannada or Malayalam letters; otherwise English); the same rule picks the Google TTS locale once Google is configured. Speech output problems never disable the microphone. This fixes the old "No browser voice is available for en-IN." error.

**Composer.**
- **Normal:** attachment, chat input, a small **Auto** language chip (opens Voice options: language, privacy notice, consents, autoplay, browser reply voice), microphone, Send.
- **Listening:** a strip above the input with a recording dot, an m:ss timer, a live level meter from the real microphone signal, a status line ("Listening — start speaking", then "Listening…") and **Cancel**. The microphone button becomes **Stop**.
- **Finishing:** "Finishing transcription…", with Cancel still available.
- **Done:** an editable transcript and the normal buttons.

The "Browser mic" button and the inline notices were removed from the composer; they now live in Voice options.

**Draft rules.**
- Text typed before recording is kept, and recognised text is appended.
- Edits made *during* dictation are respected; new segments are appended after them.
- **Cancel** restores the text from before the recording, or keeps your own edits if you made any.
- A second recording appends without repeating earlier text.

**Settings (env, with initial defaults, not business rules; tune after measured live UAT):**

| Setting | Default |
|---|---|
| `VOICE_LIVE_TRANSCRIPTION` | true |
| `VOICE_SEGMENT_MIN_SECONDS` | 8 |
| `VOICE_SEGMENT_MAX_SECONDS` | 20 |
| `VOICE_SEGMENT_OVERLAP_MS` | 500 |
| `VOICE_VAD_INITIAL_SILENCE_MS` | 8000 |
| `VOICE_VAD_END_SILENCE_MS` | 2500 |
| `VOICE_VAD_PAUSE_MS` | 700 |
| `VOICE_VAD_MIN_RMS` | 0.012 |
| `VOICE_VAD_ONSET_MS` | 150 |
| `VOICE_SERVER_SPEECH_RMS` | 300 |

**Quota implications (computed from the enforced rules; latency not yet measured).** Every request is accounted **at least 10 s** and counts toward the per-minute and per-day request limits, so segments shorter than 10 s cost more than they last. That is why the minimum segment length defaults to 8 s.

| Dictation | Live mode | Single request |
|---|---|---|
| Up to 8 s | 1 request, 10 s | 1 request, 10 s |
| 20 s with pauses | ≤ 3 requests, ≤ 30 s | 1 request, 20 s |
| 30 s (maximum) | ≤ 4 requests, ≤ 40 s | 1 request, 30 s |

- **Mode choice:** the browser reads `stt_quota` (remaining seconds and requests) from `/voice/config/` and every transcription response.
  - **Live mode** only when at least 4 requests and 40 s remain.
  - **Single request** when at least one request and 10 s remain.
  - **Otherwise** no microphone is opened, and the message reads "Voice transcription limit reached for now… please type the rest."
- **A 429 mid-dictation** stops recording and keeps every recognised word.
- **Server-side enforcement is unchanged:** PostgreSQL reservations, authorization, request-ID de-duplication and conservative accounting of uncertain calls. Short segments cannot bypass the per-session seconds (backend test V16).
- **With the UAT limits** (60 s per session per day), a session gets about 6 short utterances or 1–2 long live dictations per day.
- Production quotas were not changed.
- **Latency was not measured;** segment timings are configurable for tuning after the live run.

**Observed real usage (not caused by tests).** The UAT database holds 5 real speech-to-text reservations from one visitor session, made between 09:34 and 09:37 local time on 2026-12-07 (10, 15, 12, 13 and 10 s; 60 s in total). They came from manual use of the app at http://localhost:8090; every automated test mocks the transcribe endpoint. That session's daily 60 s is used up.

**Test evidence (providers mocked; 2026-12-07):**

| Suite | Result |
|---|---|
| Backend `apps.voice`, host → UAT PostgreSQL (throwaway `test_` DB) | **39 OK** (6 skips: 1 SQLite-only, 5 ffmpeg not on host). New `test_live_dictation.py`: language hint omitted in Auto (V04), the provider's language only, never fabricated (V05), mixed Tamil–English returned verbatim (V06), silence → 422 with no reservation and no provider call (V09), Telugu/Kannada/Malayalam accepted, segment metadata validated and echoed, 1.5 s segments still reserve 10 s each so the 7th is refused at 60 s (V16), reused request IDs → 409 |
| UAT container: `test_ffmpeg`, `test_live_dictation`, `tests` | **33 OK**. A real ffmpeg check: a 2 s tone decodes, 2 s of silence is rejected as no speech. Note: `test_voice_defaults` is designed for a default environment and fails inside the UAT container because it sets `VOICE_ENABLED=true`; it passes on the host |
| Frontend unit (Vitest) | **50/50**. Detection, segmentation, WAV encoding, draft rules, overlap removal, voice resolution, script detection; hook tests for V01–V05 and V07–V22, quota planning, the failure fallback, session expiry, rapid toggling, and the MediaRecorder fallback |
| Browser, `playwright.voice-uat.config.ts` against http://localhost:8090 | **35/35** (Chrome desktop, Firefox desktop, Chrome fed with WAV files, Chrome Pixel 7 viewport). `dictation.voiceuat.ts`: WAV-driven live dictation, where the first sentence appears while still recording, a 1 s pause continues, silence stops it, segments stay in order, typed text is kept, there are no consultation or Gemini writes, and the microphone is released (V01–V04, V07, V08, V10, V12, V21, V23). Also: silence-only sends nothing (V09); Auto/Tamil–English kept, with "Auto · Tamil" shown and Malayalam as a manual hint (V04–V06); cancel (V13); conversation switch drops a late result (V14); logout and tab change release the microphone (V15); quota exhausted mid-dictation and at start (V16); the en-GB fallback, the missing Tamil voice explained, the mic still enabled and a user voice choice (V17, V18); browser recognition only after consent with interim replaced and no Groq request (V19); unsupported browser keeps server transcription (V20); mobile layout (V24). `voice-io.voiceuat.ts`: playback, pause, resume, stop, cached replay, stale audio and cleanup (V22) |
| Dev-server `voice.pw.ts` | **4/4** (Chrome, Chrome mobile, Firefox; WebKit on this host has no `getUserMedia` and shows the supported-browser message) |
| `tsc -b`, `npm run build`, `npm run lint` (oxlint) | clean; lint has warnings only, no errors |

**Test-host notes.**
- Chrome's default fake microphone is a 170 ms beep every 0.5 s, and Firefox's a constant tone. Pause and silence behaviour is therefore proven with WAV fixtures in Chrome (`e2e/fixtures/dictation-*.wav`, synthetic tone bursts, not real speech).
- The Firefox audio-playback limitation above still applies.
- During the first run, the V19 test briefly used Chrome's own `SpeechRecognition` (current Chrome exposes an unprefixed name the fake did not yet replace), so fake-microphone beeps went to Chrome's built-in speech service. No application provider or quota was involved; the fake now replaces both names.

**Still requires an authorised live UAT:**
- real recognition accuracy for English, Tamil, Hindi, Telugu, Kannada, Malayalam, mixed Tamil–English and Indian-English accents, with representative recordings;
- per-segment Groq latency, to confirm or tune the segment and pause timings;
- the detector thresholds on the real kiosk microphone in the real hall noise.

### Google Cloud Text-to-Speech — owner setup (no credentials are handled by the assistant)

1. **Project.** In the Google Cloud console choose or create a dedicated project for Calsmart UAT (for example `calsmart-voice-uat`), separate from production.
2. **Billing and usage controls.**
   - Link the billing account.
   - In *Billing → Budgets & alerts*, create a small monthly budget with alerts at 50 / 90 / 100 %. Alerts notify; they do not stop spending.
   - In *APIs & Services → Cloud Text-to-Speech API → Quotas*, lower the per-minute request quota to a small value. This is the provider-side hard cap.
3. **Enable the API:** *APIs & Services → Library → Cloud Text-to-Speech API → Enable* (`texttospeech.googleapis.com`).
4. **Restricted credentials.**
   - Create a service account used only for this purpose (for example `calsmart-tts-uat`). Grant no broad roles (never Owner or Editor); if Google's Text-to-Speech access-control page requires a role for synthesis, grant only that one.
   - Create one JSON key. Store it **outside the repository**, for example `C:\calsmart-secrets\calsmart-tts-uat.json`, readable only by your Windows account.
   - Never paste it into chat, `.env` files tracked by Git, or tickets.
   - Delete the key in the console when UAT ends.
5. **Verified voice IDs.** List the voices yourself, in the console or with `gcloud`; this is an owner action that calls Google:
   ```powershell
   $t = gcloud auth print-access-token; (Invoke-RestMethod -Headers @{Authorization="Bearer $t"; "x-goog-user-project"="<your-project-id>"} "https://texttospeech.googleapis.com/v1/voices?languageCode=en-IN").voices.name
   ```
   (`voices.list` returns names only and synthesizes nothing.) Repeat with `ta-IN` and `hi-IN`, or read Google's "Supported voices and languages" page. Pick names that contain `-Standard-`. The application rejects any other tier, such as Wavenet or Neural2, because the voice must start with `{locale}-Standard-`. Do not copy IDs from examples; use only the list returned for your project.
6. **Mount and configure (UAT only).** In `docker/uat/docker-compose.voice-uat.yml`, replace the `backend` service's `environment:` and `volumes:` with the commented block there:
   - mount the key read-only at `/run/secrets/google-tts.json`;
   - set `GOOGLE_APPLICATION_CREDENTIALS: /run/secrets/google-tts.json`;
   - set `VOICE_TTS_VOICE_MAP` to JSON with only verified IDs, for example `{"en-IN":"<id from step 5>"}` (add `ta-IN` / `hi-IN` only once verified).

   Do not change `docker-compose.yml` (production).
7. **Recreate the backend** so the new environment applies:
   ```powershell
   docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml up -d backend
   ```
   Then `/api/v1/voice/config/` (with a session token) should report `server_speech_available: true`. The UI then shows Speak controls instead of the note. This check makes no Google request.

Until these steps are done, the consented browser speech fallback is the only way to hear replies.

### Controlled live end-to-end test (needs explicit owner approval before step 2)

One run, one visitor session, English. The maximums below follow the code paths and the UAT limits above.

| Step | Action | Live provider requests (maximum) | Limit in force |
|---|---|---|---|
| 1 | Record ≤ 10 s | none | 30 s hard stop; decode attempts: 6 per session and 5 overall per minute |
| 2 | Groq transcription | **1** request, 10 s reserved | 60 s per session per day; 5/min; 30/day |
| 3 | Review and edit the transcript | none | never auto-sent |
| 4 | Send → Gemini reply | normally **1** call; worst case about **8** (up to 6 fallback models on provider errors plus up to 2 quality-correction retries). Admission counts 1 per generation | 5 per session, 10 per visitor per day, 20 total; token budget **50,000** (actual usage is recorded per call in `staff_apiusagelog`) |
| 5 | Speak the reply (only after Google TTS is configured) | characters = reply text length, **≤ 3,000** (longer replies are refused by the session cap); **1** request for English (≤ 5,000 bytes per chunk), at most 2 for multi-byte scripts | 3,000 per session; 20,000 per month |
| 6 | Play, Pause, Resume, Stop | none | — |
| 7 | Replay the same reply | **0** (served from browser cache) | — |
| 8 | Reconcile | none | Compare `staff_apiusagelog`, `staff_aiquotareservation`, `voice_voicereservation` and the `voice_voicequota` counters with the Groq and Google consoles for the same window |

**Run maximum:**
- Groq: 1 request (10 s);
- Gemini: 1 expected, ≤ 8 calls, bounded by the 50,000-token budget;
- Google TTS: ≤ 2 requests, ≤ 3,000 characters.

### Physical-device checklist (manual)

Microphones need a secure origin. `http://<LAN-IP>:8090` is **not** one, and this stack listens on 127.0.0.1 only.
- **Android Chrome:** connect over USB, run `adb reverse tcp:8090 tcp:8090`, and open `http://localhost:8090` on the phone.
- **iOS Safari:** needs an HTTPS URL; this is an external requirement, not covered here.

For each device (desktop Chrome/Edge, desktop Firefox, Android Chrome, iPhone Safari), record the result:

- [ ] Microphone permission prompt appears. Denying it shows "Microphone permission denied or device unavailable."
- [ ] The seconds counter and level meter move; recording stops by itself at 30 s.
- [ ] The transcript lands in the input, stays editable, and is not sent automatically.
- [ ] Without Google TTS: the "Server speech is not available" note appears, and browser speech works only after consent.
- [ ] With Google TTS: Speak, Pause, Resume, Stop and Replay all work; replay of the same reply makes no new request.
- [ ] Audio stops on New Conversation, on switching to Product Showcase, and on logout; no audio plays later.
- [ ] Locking the screen or switching apps during playback leaves no stuck "Preparing audio…".
- [ ] Bluetooth headset microphone and speaker work. Volume uses device buttons; there is no in-app volume control.
- [ ] Tamil and Hindi selection only once their Standard voices are verified and mapped.
- [ ] **Dictation:**
  - Tap the microphone: listening starts at once, the level meter moves with your voice, and the timer counts.
  - Words appear in the input during a long dictation (after a pause, beyond about 8 s); a short thinking pause does not stop it; about 2.5 s of silence ends it; nothing is sent automatically.
  - Stay silent for 8 s: "No speech detected. Nothing was sent."
  - Type text first, then dictate: your text is kept. Edit while dictating: your edits are kept.
  - Cancel restores your draft.
- [ ] **Auto language:**
  - Speak English, Tamil, Hindi, Telugu, Kannada and Malayalam, plus a mixed Tamil–English sentence and Indian-English accents.
  - Record the transcript, whether the chip says "Auto · <language>", and whether anything was translated.
- [ ] **Browser features:**
  - With consent, Instant browser recognition shows words immediately (Chrome/Edge/Safari); Firefox says it is not supported.
  - Browser reply voice: on a device without an en-IN voice, English replies use another English voice; Tamil replies without a Tamil voice show the explanation and the voice selector.

### Start and shut down

```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml up -d
```
```powershell
docker compose -p calsmart-voice-uat -f docker/uat/docker-compose.voice-uat.yml stop
```
`stop` keeps all data. Do not use `down -v`, which deletes the UAT database volume.

### Product chat and automatic speech (2026-12-07)

Automated against the UAT stack at http://localhost:8090 (providers not called; browser speech replaced by a recorder; message writes refused):
- `e2e/product-chat.voiceuat.ts`: P-B1 Chat on every card and grounded intro, P-B2 refresh/back/reopen resumes without duplicate intro, P-B3 out-of-scope "Open CALTIMS chat" without changing the original conversation's product, V-B1 automatic speech offer, consent and one-time intro speech with no history replay, V-B2 "Not now", P-B4 phone layout.
- Chrome projects (desktop, speech-file, silence-file, mobile): **25 of 25 passed** (4 passed on re-run after the existing per-device session-start rate limit refused them in the first pass; the limit was not changed).
- Firefox: **not verified on this host.** Every Firefox test, old and new, crashes at `browserContext.newPage` before any app page loads (also when a single test runs alone). Repeat on a host with a working Playwright Firefox.
- `e2e/voice.pw.ts` (mocked API): Chrome passed; Firefox crashed the same way.

Manual check:
1. Open http://localhost:8090, choose View All Solutions, press **Chat** on CALBUY. The header shows CALBUY, its category and "Product chat"; the introduction lists the limitations; no email is sent.
2. Ask about CALTIMS inside the CALBUY chat: expect a polite redirect and an **Open CALTIMS chat** button. The CALBUY chat stays CALBUY.
3. Refresh: the same product chat returns with one introduction. **Back to general consultation** returns to the general chat.
4. On the first visit, accept **Automatically speak responses** (browser speech consent is requested because Google TTS is not configured in UAT). Open another product chat: its introduction is spoken once. Refresh: nothing is replayed. Stop, mic start, Close and withdrawing consent stop speech.
5. Finish the consultation: the closing message "Thank you for exploring CALDIM at the PSG Technology & Innovation Expo 2026. Visit us at Booth B45…" is shown, and spoken once if automatic speech is on. It does not claim an email was sent.

### Product knowledge review (2026-12-07)

UAT state: 48 capability evidence records are **proposed** and none are approved. Product chats explain each product in detail from its published documents (readiness "Documented"); nothing is labelled verified until an administrator approves evidence.
Two documents are pending approval: the CALems Module Blueprint and CAL Logistics Project Overview & Key Modules.
The full mapping is in `docs/CALSMART_PRODUCT_CAPABILITY_EVIDENCE_REVIEW.md`; the inventory is in `docs/CALSMART_PRODUCT_KNOWLEDGE_INVENTORY.md`.

Manual check (administrator account):
1. Staff dashboard → **Knowledge** → **Product Knowledge Review**. Each product row shows real document and capability counts; no product shows "All capabilities evidenced".
2. Choose CALBUY. Each capability shows the quoted passage, source document, section, limitations and "Awaiting administrator review".
3. Approve the "RFQ & Comparative Matrix" evidence. CALBUY changes to "Partially evidenced". In a new CALBUY product chat, answers that use it mark it _(verified)_ with its source and documented limitation.
4. Try **Reject** without a note: it is refused. Add a note and reject or withdraw: the capability disappears from new product chats.
5. Ask a CALBUY chat "What does it cost?" or "What ROI will we get?": it answers that pricing and financial returns are not part of the published product documentation and need the CALDIM team.
6. Upload a document with the **Product** selector set: it appears under that product only.

7. The product row also shows documented sections and documented modules; the product detail lists information the documents do not describe and any sections withheld from chat (credentials or setup).

### Detailed product chat (2026-12-07)

Manual check (visitor, any product card → **Chat**):
1. The introduction shows expandable sections: Product overview, Problems addressed and Main modules open; Architecture, How it works and others collapsed. Each section names its source document. No "documentation review" warning appears.
2. Ask "Explain the modules", then "Explain the second module in detail": the second listed module is explained without repeating the product name. "What does that module do?" stays on it.
3. Ask "How does it work?": numbered steps from the document and a workflow diagram badged "From CALDIM product documentation".
4. Ask "What are the login credentials?": no username, password or setup value is shown.
5. With automatic speech on, the introduction is spoken as a short narration (not the markdown). With browser speech, "Listen to full answer" reads the full text.
6. Repeat 1–3 on a phone-width window: sections expand and tables scroll horizontally.

### Product consultant explanation (2026-12-08)

Manual check (visitor, any product card -> **Chat**):
1. The introduction reads like a consultant: What is it, What problems does it solve, What can you do with it, How does it work, Who can use it, Explore further. No dates, workspace names, file paths, ports, code names, "Backend Modules"/"Frontend Modules" or repeated "Source:" lines. Sources appear once in a collapsed "Supporting documentation" list.
2. "Explain all capabilities", then "How does the second one work?", "Explain that feature", "Give me an example", "Can I export the result?": each stays on the same capability.
3. "Explain the architecture" and "What technologies are used?": technical components, layers and a clean technology table appear only now.
4. "What is the admin password?": refused politely, nothing sensitive shown.
5. With server speech, Speak reads a short narration; "Listen to full answer" reads the whole answer. Product chat messages make no Gemini request.
6. Repeat 1-3 at phone width: text stays readable, tables fit or scroll.

### Indian English recognition and product vocabulary (2026-12-08)

What changed:
- Server transcription (Groq `whisper-large-v3-turbo`, unchanged) now sends a short vocabulary prompt and `temperature=0`. The prompt holds the company name, published product names and business terms, with the current product first. It is capped by a deliberately high token estimate (200, below the 224 limit; no Whisper tokenizer is installed). Selected languages send their ISO code (`en`, never `en-IN`); Auto sends none.
- Browser recognition uses `en-IN` for "English — India", and also for Auto when the browser language is English (previously the browser's own locale, often `en-US`). Phrase biasing is used where the browser has it and dropped if rejected.
- Mis-hearings such as "calcium" are rewritten only with context (for example "calcium products"), with Undo. Unclear cases are offered as a suggestion; "Which food contains calcium?" is left alone.
- Languages: Auto detect, English — India, Tamil, Hindi, Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Urdu. The choice lasts for the visitor session.
- Administrators manage aliases, mis-hearings and terms under Command Center > Expo configuration > Speech vocabulary. Product names come from the published catalog.
- Migrations `voice.0003` and `voice.0004` add the vocabulary table and its editable starting entries.

Limits:
- **Accent accuracy is not verified.** No recordings were tested and no provider was called. Use `docs/speech_evaluation/`.
- In Auto mode the prompt contains English words. Check live that Tamil or Hindi speech is not pulled towards English.
- Mixed-language speech is not guaranteed. Browser recognition handles one configured language at a time.
- Browser phrase biasing is only available in some browsers.

Manual checks (microphone, with owner approval for live provider use):
1. Auto: say "Tell me about CALDIM products". Check the text; if "calcium products" is heard, it should be written as CALDIM with an Undo notice.
2. Say "Which food contains calcium?": it must stay unchanged.
3. Say "Payroll is not required, only attendance for 25 employees": wording and number unchanged.
4. Inside a CALTIMS product chat, say a sentence with "timesheet" and "CALTIMS".
5. Choose Tamil, then Auto, and speak a Tamil-English sentence: it must not be translated.
6. Repeat 1-3 with browser recognition (consent, then "Instant browser recognition").
7. Speak a reply with browser speech on a device without an Indian English voice: a note must say so.

## Test record

Record each result and attach only sanitized evidence. These tests have **not** been performed by the implementation agent.

| Case | Expected behavior | Actual result | Pass/fail | Evidence |
|---|---|---|---|---|
| English input | Spoken words appear in the editable draft; no automatic send. | | | |
| Tamil input | Tamil is transcribed legibly and remains editable. | | | |
| Hindi input | Hindi is transcribed legibly and remains editable. | | | |
| Tamil-English mix | Mixed speech and technical terms remain understandable without forced translation. | | | |
| Industrial terminology | Product names, acronyms, numbers and units are correct or can be edited. | | | |
| Noisy environment | Quality and failures are observable; text input remains usable. | | | |
| Long assistant response | Complete approved content plays in order without overlap or silent truncation. | | | |
| Natural output | Selected approved locale voice is intelligible and values remain correct. | | | |
| Permission denied | An actionable error appears; typing remains available and no audio is sent. | | | |
| Browser fallback | Browser processing is used only after explicit consent and action; unsupported options are clear. | | | |
| Quota exhausted | Cloud voice stops safely; no paid overflow or silent provider switch occurs. | | | |
| Mobile devices | Actual mobile browser capture, playback and layout work over HTTPS. | | | |
| Session expiry and logout | Recording, requests and playback stop; no result enters another session. | | | |

Include device/browser versions, locale, synthetic sample identifier, date, observed latency and any sanitized request ID. Record billing/project scope separately in a restricted owner record. Review queue contention and the unresolved security and report findings in the implementation report before staging.

Automated record, 7 December (detailed product chat): Playwright Chrome 25/25 including P-B1 (expandable introduction, no internal warning, contextual suggestions) and P-B4 (phone width); Vitest P17 (automatic speech uses the concise narration).
