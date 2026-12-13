# Peppy narrator voice: design previews

Voice Design from a text description only (ElevenLabs `POST /v1/text-to-voice/design`, model `eleven_multilingual_ttv_v2`). No voice cloning, no reference audio.

Exact description prompt:

> Upbeat, warm, playful cartoon narrator, mid-pitch, quick and bouncy delivery, friendly Southern-tinged folksy cadence, clear diction, kid-friendly science-show energy.

Preview script (original text, ~300 characters): see `previews/manifest.json`.

| File | generated_voice_id |
|---|---|
| previews/preview-1.mp3 | 9Zn9C6WpfeynqbgAIB4p |
| previews/preview-2.mp3 | 5isT0q4rrMug7PUYOZfV |
| previews/preview-3.mp3 | Pz07UrgK7JGQBNTrIJxf |

Regenerate with `scripts/voice-design-previews.py` (key from `ELEVENLABS_API_KEY` env only).
Character budget for this work: 30,000 total; previews used about 300 (one design call).

Next: Ian picks one; then the voice is created and its `voice_id` recorded in `VOICE.md`.
