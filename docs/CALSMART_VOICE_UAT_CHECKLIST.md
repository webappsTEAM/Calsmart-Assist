# Calsmart Assist voice owner acceptance

Critical-path continuation: these owner tests remain pending; discovery-planner changes do not close the queue, provider, device or staging gates.

**Production remains NO-GO.** Do not run live provider tests until the account owner has approved processing, terms, billing and quota exposure. Use synthetic or specifically consented samples. Do not put keys in source control, screenshots or evidence.

## Local setup (Windows PowerShell)

1. Start an isolated PostgreSQL 16 instance, choosing a private local password and an unused port. For example, replace the placeholders in `docker run --name calsmart-uat-db -e POSTGRES_USER=calsmart -e POSTGRES_PASSWORD=<private-password> -e POSTGRES_DB=calsmart -p 127.0.0.1:5432:5432 -d postgres:16-alpine`. Do not reuse production data.
2. From the repository root activate `backend\venv\Scripts\Activate.ps1`, then run `python -m pip install -r backend\requirements.txt`.
3. Install an approved Windows ffmpeg distribution, add its `bin` directory to PATH, open a new shell and verify `ffmpeg -version`.
4. Set `DATABASE_URL` privately to the isolated PostgreSQL URL. Configure `GROQ_API_KEY` as a server-only secret. Configure Google Application Default Credentials with `gcloud auth application-default login` for an approved project or a least-privilege workload identity; set `GOOGLE_CLOUD_PROJECT` as appropriate.
5. Verify the project's available Standard voice IDs with the [Google voices list](https://cloud.google.com/text-to-speech/docs/list-voices-and-types). Set `VOICE_TTS_VOICE_MAP` to a JSON object mapping the desired locales to approved Standard IDs. Do not guess IDs or use other voice families.
6. Set the voice quota values in `.env.example` below the actual isolated provider/account limits. Check all other users of the billing scope. Google requires billing and can charge above its allowance; application counters do not guarantee zero cost. Set `VOICE_ENABLED=true` only for this local UAT. Browser fallback additionally requires `VOICE_BROWSER_FALLBACK_ENABLED=true` and visitor consent.
7. Run `python backend\manage.py migrate`, then `python backend\manage.py runserver 127.0.0.1:8000`. In a second shell run `cd frontend`, `npm ci`, and `npm run dev`. Open the local Vite URL; localhost is a secure microphone origin. Register an isolated test visitor and use the microphone and speaker controls. Keep production `VOICE_ENABLED=false`.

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
