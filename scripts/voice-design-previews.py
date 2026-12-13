#!/usr/bin/env python3
"""Generate ElevenLabs Voice Design previews for Peppy (text description only, no cloning).

Usage: ELEVENLABS_API_KEY=... python3 scripts/voice-design-previews.py
Writes docs/voice/previews/preview-N.mp3 and docs/voice/previews/manifest.json.
The key is read from the environment only and never written anywhere.
"""
import base64
import json
import os
import pathlib
import urllib.request

DESCRIPTION = (
    "Upbeat, warm, playful cartoon narrator, mid-pitch, quick and bouncy delivery, "
    "friendly Southern-tinged folksy cadence, clear diction, kid-friendly science-show energy."
)
# Original script, 100-1000 chars as the API requires.
TEXT = (
    "Howdy, science friends! I'm Peppy the Peptide, and today we're going to snap together "
    "tiny building blocks called amino acids, one little bead at a time. Link them up in a "
    "chain, give it a twist and a fold, and ta-da! You've got yourself a protein. "
    "Ready? Let's go build something wonderful!"
)
OUT = pathlib.Path(__file__).resolve().parent.parent / "docs" / "voice" / "previews"


def main():
    key = os.environ["ELEVENLABS_API_KEY"]
    body = json.dumps({
        "voice_description": DESCRIPTION,
        "text": TEXT,
        "model_id": "eleven_multilingual_ttv_v2",
    }).encode()
    req = urllib.request.Request(
        "https://api.elevenlabs.io/v1/text-to-voice/design?output_format=mp3_44100_128",
        data=body,
        headers={"xi-api-key": key, "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    OUT.mkdir(parents=True, exist_ok=True)
    manifest = {"voice_description": DESCRIPTION, "text": TEXT, "previews": []}
    for i, p in enumerate(data["previews"][:3], 1):
        f = OUT / f"preview-{i}.mp3"
        f.write_bytes(base64.b64decode(p["audio_base_64"]))
        manifest["previews"].append({"file": f.name, "generated_voice_id": p["generated_voice_id"]})
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps(manifest, indent=2))


if __name__ == "__main__":
    main()
