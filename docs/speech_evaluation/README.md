# Indian-accent speech evaluation

Status: **not yet run**. No accent accuracy has been measured or verified.

## Before recording
- Get each speaker's written consent: what is recorded, that audio goes to Groq or to the
  browser's speech service, how long it is kept, and who deletes it.
- Do not record names, phone numbers or other personal details. Keep recordings outside the
  repository.
- Live provider calls spend quota. Run them only with the project owner's authorization.

## Dataset
Use the sentences in `results_template.csv`. Have at least several speakers with different
Indian English accents, and repeat S01-S10 in each condition: `normal`, `fast`, `soft`,
`expo-noise`. S09 and S10 check that ordinary words are not turned into names.

## Method
1. Copy the template to `results.csv`, one row per speaker, sentence and condition.
2. "before": the build without these changes. "after": this build. Use the same audio for
   both where possible (play the recording into the microphone), and the same recognizer.
3. Paste the text exactly as it appeared in the chat input. Note the time from stopping to
   text appearing in `before_ms` / `after_ms`.
4. Record server usage before and after each run: `python manage.py voice_quota_status`.
5. Score: `python score.py results.csv`. Report the server (Groq) and browser recognizers
   separately.

Also try Tamil, Hindi and other languages with Auto: the English word list sent in Auto
mode must not turn them into English. If it does, report it.
