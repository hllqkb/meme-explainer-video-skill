"""Synthesize one mp3 per paragraph of shots.json with ElevenLabs behind a fal-style gateway.

Usage: TTS_URL=... TTS_KEY=... python3 clips_tts.py <project_dir>
Writes <project_dir>/voice/pNN.mp3 and skips files that exist, so a dropped connection only needs a rerun.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

import sys

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
URL = os.environ["TTS_URL"]  # an endpoint that takes {model, prompt, voice, speed} and returns {"data": [{"url": mp3}]}
VOICE = os.environ.get("EL_VOICE", "Liam")
SPEED = float(os.environ.get("EL_SPEED", "1.15"))


def paragraphs() -> list[str]:
    shots = json.loads((ROOT / "shots.json").read_text(encoding="utf-8"))
    paras: list[str] = []
    for s in shots:
        if s.get("p") or not paras:
            paras.append("")
        for ln in s["say"]:
            sub, _, say = ln.partition("|")
            paras[-1] += say or sub
    return paras


def main() -> None:
    key = os.environ["TTS_KEY"]
    out = ROOT / "voice"
    out.mkdir(exist_ok=True)
    for i, text in enumerate(paragraphs()):
        dst = out / f"p{i:02d}.mp3"
        if dst.exists() and dst.stat().st_size > 2000:
            continue
        body = json.dumps({"model": os.environ.get("TTS_MODEL", "eleven_v4"), "prompt": text, "voice": VOICE, "speed": SPEED, "language_code": "zh"}).encode()
        req = urllib.request.Request(URL, data=body, headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=240) as r:
            url = json.load(r)["data"][0]["url"]
        with urllib.request.urlopen(url, timeout=120) as r:
            dst.write_bytes(r.read())
        print(i, len(text), dst.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
