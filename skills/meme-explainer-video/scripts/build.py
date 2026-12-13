"""Build a meme-commentary explainer video project.

Reads shots.json (script + the visual for every line), synthesizes or loads the voice,
times subtitles and visuals to the audio, and writes index.html (a HyperFrames
composition), film.srt and out/voice.wav.

Usage:
  python3 build.py <project_dir>            # estimated timings, no audio (fast preview)
  python3 build.py <project_dir> --tts      # edge-tts voice, timings follow word boundaries
  python3 build.py <project_dir> --clips    # use pre-made clips in <project_dir>/voice/pNN.mp3
"""
from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

HERE = Path(__file__).parent
PROJECT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 and not sys.argv[1].startswith("--") else Path.cwd()
SHOTS = PROJECT / "shots.json"
TEMPLATE = HERE / "template.html"
VOICE_DIR = PROJECT / "voice"
OUT = PROJECT / "out"
VOICE = os.environ.get("EDGE_VOICE", "zh-CN-YunjianNeural")
RATE = os.environ.get("EDGE_RATE", "+20%")
BRAND = os.environ.get("BRAND", "")
LEAD = 0.3
PARA_GAP = 0.18
TAIL = 1.5
EST_CPS = 6.2
SUB_MAX = 22
SR = 48000


def norm(text: str) -> str:
    return re.sub(r"[^0-9A-Za-z一-鿿]", "", text)


def strip_tail(text: str) -> str:
    return re.sub(r"[，。？！、；：]+$", "", text)


def split_sub(text: str) -> list[str]:
    """Split a long subtitle at the comma nearest the middle."""
    text = strip_tail(text)
    if len(text) <= SUB_MAX:
        return [text]
    cuts = [m.start() for m in re.finditer(r"[，、；：]", text)]
    if not cuts:
        return [text]
    mid = len(text) / 2
    cut = min(cuts, key=lambda c: abs(c - mid))
    return [text[:cut], text[cut + 1 :]]


async def synth(text: str, mp3: Path) -> list[tuple[float, float, str]]:
    import edge_tts

    try:
        comm = edge_tts.Communicate(text, VOICE, rate=RATE, boundary="WordBoundary")
    except TypeError:
        comm = edge_tts.Communicate(text, VOICE, rate=RATE)
    events: list[tuple[float, float, str]] = []
    with mp3.open("wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                events.append((chunk["offset"] / 1e7, chunk["duration"] / 1e7, chunk["text"]))
    return events


def to_wav(mp3: Path, wav: Path) -> float:
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(wav)],
        check=True,
    )
    with wave.open(str(wav), "rb") as w:
        return w.getnframes() / SR


def line_ends(lines: list[str], events: list[tuple[float, float, str]], dur: float) -> list[float]:
    """End time of each line inside a beat, from word boundaries or by share of characters."""
    sizes = [max(1, len(norm(x))) for x in lines]
    total = sum(sizes)
    ev_total = sum(len(norm(e[2])) for e in events)
    ends: list[float] = []
    if events and abs(ev_total - total) <= max(2, total * 0.05):
        acc = 0
        idx = 0
        target = 0
        for size in sizes[:-1]:
            target += size
            end = None
            while idx < len(events):
                acc += len(norm(events[idx][2]))
                end = events[idx][0] + events[idx][1]
                idx += 1
                if acc >= target:
                    break
            ends.append(min(dur, end if end is not None else dur))
        ends.append(dur)
        return ends
    acc = 0
    for size in sizes:
        acc += size
        ends.append(dur * acc / total)
    return ends


def srt_time(t: float) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def snap_to_silence(wav: Path, ends: list[float], dur: float) -> list[float]:
    """Move each estimated line end to the nearest pause in the audio."""
    import re
    import subprocess

    log = subprocess.run(
        ["ffmpeg", "-v", "info", "-i", str(wav), "-af", "silencedetect=noise=-34dB:d=0.1", "-f", "null", "-"],
        capture_output=True, text=True,
    ).stderr
    st = [float(x) for x in re.findall(r"silence_start: ([0-9.]+)", log)]
    en = [float(x) for x in re.findall(r"silence_end: ([0-9.]+)", log)]
    mids = [(a + b) / 2 for a, b in zip(st, en) if 0.15 < (a + b) / 2 < dur - 0.15]
    out: list[float] = []
    prev = 0.0
    for e in ends[:-1]:
        cand = [m for m in mids if abs(m - e) <= 0.9 and m > prev + 0.3]
        e2 = min(cand, key=lambda m: abs(m - e)) if cand else max(e, prev + 0.3)
        out.append(e2)
        prev = e2
    out.append(dur)
    return out


def main() -> None:
    use_clips = "--clips" in sys.argv
    use_tts = "--tts" in sys.argv or use_clips
    shots = json.loads((SHOTS).read_text(encoding="utf-8"))
    work = OUT / "tts"
    if use_tts:
        work.mkdir(parents=True, exist_ok=True)

    paras: list[list[dict[str, object]]] = []
    for s in shots:
        if s.get("p") or not paras:
            paras.append([])
        paras[-1].append(s)

    t = LEAD
    pcm = bytearray(b"\x00\x00" * int(LEAD * SR))
    cues: list[dict[str, object]] = []
    out_shots: list[dict[str, object]] = []
    for pi, para in enumerate(paras):
        subs: list[str] = []
        says: list[str] = []
        owner: list[int] = []
        for si, s in enumerate(para):
            for ln in s["say"]:
                sub, _, say = ln.partition("|")
                subs.append(sub)
                says.append(say or sub)
                owner.append(si)
        if use_tts:
            mp3, wav = work / f"p{pi:02d}.mp3", work / f"p{pi:02d}.wav"
            if use_clips:
                mp3, events = VOICE_DIR / f"p{pi:02d}.mp3", []
            else:
                events = asyncio.run(synth("".join(says), mp3))
            dur = to_wav(mp3, wav)
            ends = line_ends(says, events, dur)
            if use_clips:
                ends = snap_to_silence(wav, ends, dur)
            with wave.open(str(wav), "rb") as w:
                pcm += w.readframes(w.getnframes())
            pcm += b"\x00\x00" * int(PARA_GAP * SR)
        else:
            ends, acc = [], 0.0
            for x in says:
                acc += len(norm(x)) / EST_CPS + 0.15
                ends.append(acc)
            dur = acc
        starts = [0.0] + ends[:-1]
        for si, s in enumerate(para):
            idxs = [i for i, o in enumerate(owner) if o == si]
            item = {k: v for k, v in s.items() if k not in ("say", "p")}
            item["start"] = round(t + starts[idxs[0]], 3)
            item["lineStarts"] = [round(t + starts[i], 3) for i in idxs]
            out_shots.append(item)
        for sub, st, en in zip(subs, starts, ends):
            parts = split_sub(sub)
            sizes = [len(norm(p)) or 1 for p in parts]
            acc = st
            for p, size in zip(parts, sizes):
                seg = (en - st) * size / sum(sizes)
                cues.append({"start": round(t + acc, 3), "end": round(t + acc + seg, 3), "text": p})
                acc += seg
        t += dur + PARA_GAP
    total = round(t + TAIL, 2)
    for a, b in zip(out_shots, out_shots[1:]):
        a["end"] = b["start"]
    out_shots[-1]["end"] = total
    for a, b in zip(cues, cues[1:]):
        a["end"] = min(a["end"], b["start"])

    if use_tts:
        pcm += b"\x00\x00" * int(TAIL * SR)
        with wave.open(str(OUT / "voice.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(bytes(pcm))

    srt = [f"{i}\n{srt_time(c['start'])} --> {srt_time(c['end'])}\n{c['text']}\n" for i, c in enumerate(cues, 1)]
    (PROJECT / "film.srt").write_text("\n".join(srt), encoding="utf-8")
    page = (TEMPLATE).read_text(encoding="utf-8")
    data = {"total": total, "shots": out_shots, "cues": cues, "brand": BRAND}
    page = page.replace("__TOTAL__", str(total)).replace("__DATA__", json.dumps(data, ensure_ascii=False))
    (PROJECT / "index.html").write_text(page, encoding="utf-8")
    chars = sum(len(norm(c["text"])) for c in cues)
    print(f"shots={len(out_shots)} paras={len(paras)} cues={len(cues)} chars={chars} total={total}s cpm={round(chars / total * 60)} tts={use_tts}")


if __name__ == "__main__":
    main()
