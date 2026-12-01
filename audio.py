#!/usr/bin/env python3
"""Suara: narasi (edge-tts / espeak-ng / rekaman sendiri), efek suara dan musik
latar buatan sendiri (tanpa file hak cipta), lalu campur jadi satu WAV."""
import asyncio
import glob
import json
import os
import shutil
import subprocess
import wave

import numpy as np

SR = 44100
HERE = os.path.dirname(os.path.abspath(__file__))
VO_DIR = os.path.join(HERE, "vo")
rng = np.random.default_rng(7)


def run(cmd):
    return subprocess.run(cmd, check=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]).stdout
    return float(out.decode().strip())


def decode(path):
    raw = run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"]).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


# ------------------------------------------------------------------ narasi
def _edge(text, cfg, out_mp3):
    import edge_tts

    async def go():
        try:
            com = edge_tts.Communicate(text, cfg["edge"], rate=cfg.get("rate", "+0%"),
                                       pitch=cfg.get("pitch", "+0Hz"), boundary="WordBoundary")
        except TypeError:
            com = edge_tts.Communicate(text, cfg["edge"], rate=cfg.get("rate", "+0%"), pitch=cfg.get("pitch", "+0Hz"))
        words = []
        with open(out_mp3, "wb") as f:
            async for ch in com.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":
                    words.append((ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7, ch["text"]))
        return words

    return asyncio.run(go())


def make_vo(sid, text, cfg, work):
    """Kembalikan (path_audio | None, durasi_detik | None, kata_berwaktu | None)."""
    os.makedirs(work, exist_ok=True)
    for p in sorted(glob.glob(os.path.join(VO_DIR, f"scene_{sid:02d}.*"))):  # rekaman sendiri
        return p, duration(p), None
    out = os.path.join(work, f"vo_{sid:02d}.mp3")
    cache = out + ".json"
    if os.path.exists(out) and os.path.exists(cache) and json.load(open(cache)).get("text") == text:
        j = json.load(open(cache))
        return out, duration(out), j.get("words")
    try:
        words = _edge(text, cfg, out)
        json.dump({"text": text, "words": words}, open(cache, "w"))
        return out, duration(out), words
    except Exception as e:  # tanpa internet / paket
        print(f"[tts] edge-tts gagal ({type(e).__name__}); coba espeak-ng", flush=True)
    exe = shutil.which("espeak-ng") or shutil.which("espeak")
    if exe:
        wav = os.path.join(work, f"vo_{sid:02d}.wav")
        run([exe, "-v", cfg.get("espeak", "id"), "-s", "150", "-w", wav, text])
        run(["ffmpeg", "-v", "error", "-y", "-i", wav, out])
        return out, duration(out), None
    print(f"[tts] tidak ada suara untuk adegan {sid} (hening)", flush=True)
    return None, None, None


# ------------------------------------------------------------------ efek suara
def env(n, a=0.01, d=0.2):
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / max(d, 1e-4))


def sine(f, dur, a=0.005, d=0.15):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = np.broadcast_to(f, (n,)) if np.isscalar(f) else np.interp(t, np.linspace(0, dur, len(f)), f)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, a, d)


def lowpass(x, a):
    y = np.zeros_like(x)
    acc = 0.0
    a = np.broadcast_to(a, x.shape) if np.isscalar(a) else a
    for i in range(len(x)):
        acc += a[i] * (x[i] - acc)
        y[i] = acc
    return y


def sfx(name):
    s = _sfx(name)
    peak = float(np.max(np.abs(s))) or 1.0
    return s / peak * min(peak, 0.7) if peak > 0.7 else s


def _sfx(name):
    if name == "pop":
        return 0.7 * sine(np.linspace(700, 220, 200), 0.14, 0.002, 0.05)
    if name == "tring":
        return 0.45 * (sine(1320, 0.7, 0.002, 0.18) + 0.5 * sine(1980, 0.7, 0.002, 0.12))
    if name == "chime":
        notes = [659, 784, 988]
        out = np.zeros(int(1.4 * SR))
        for i, f in enumerate(notes):
            s = sine(f, 0.9, 0.003, 0.25) * 0.4
            o = int(i * 0.16 * SR)
            out[o:o + len(s)] += s[:len(out) - o]
        return out
    if name == "whoosh":
        n = int(0.6 * SR)
        x = rng.normal(0, 1, n)
        t = np.linspace(0, 1, n)
        y = lowpass(x, 0.02 + 0.4 * np.sin(np.pi * t) ** 2)
        return 1.6 * y * np.sin(np.pi * t) ** 1.5
    if name == "snip":
        out = np.zeros(int(0.25 * SR))
        for o in (0.0, 0.07):
            n = int(0.03 * SR)
            c = (rng.normal(0, 1, n) - lowpass(rng.normal(0, 1, n), 0.2)) * env(n, 0.001, 0.008)
            i = int(o * SR)
            out[i:i + n] += c * 0.9
        return out
    if name == "thud":
        n = int(0.3 * SR)
        return 0.9 * sine(np.linspace(110, 55, 100), 0.3, 0.002, 0.08) + 0.3 * lowpass(rng.normal(0, 1, n), 0.05) * env(n, 0.001, 0.05)
    if name == "cricket":
        n = int(2.4 * SR)
        t = np.arange(n) / SR
        gate = (np.sin(2 * np.pi * 5.5 * t) > 0.3) * (np.sin(2 * np.pi * 0.9 * t) > -0.2)
        return 0.12 * np.sin(2 * np.pi * 4300 * t) * gate * np.minimum(t / 0.3, 1) * np.minimum((2.4 - t) / 0.3, 1)
    raise KeyError(name)


def music(total):
    """Pad hangat + lonceng pentatonik acak (mirip gamelan lembut), loop-aman."""
    n = int(total * SR)
    t = np.arange(n) / SR
    out = np.zeros(n)
    for f, g in [(110, 0.5), (164.8, 0.35), (220, 0.3), (261.6, 0.2)]:
        lfo = 0.6 + 0.4 * np.sin(2 * np.pi * (0.07 + f / 5000) * t + f)
        out += g * np.sin(2 * np.pi * f * t) * lfo
    scale = [220, 261.6, 293.7, 329.6, 392, 440, 523.3]
    pos = 0.4
    while pos < total - 1:
        f = scale[int(rng.integers(0, len(scale)))]
        s = sine(f, 1.6, 0.004, 0.5) * 0.28
        s2 = sine(f * 2.76, 1.0, 0.002, 0.2) * 0.08
        s[:len(s2)] += s2
        i = int(pos * SR)
        out[i:i + len(s)] += s[:max(0, n - i)]
        pos += float(rng.choice([0.9, 1.2, 1.8, 2.4]))
    fade = np.minimum(t / 1.5, 1) * np.minimum((total - t) / 2.0, 1)
    return out * fade * 0.22


# ------------------------------------------------------------------ campur
def mix(total, vo_clips, sfx_events, out_wav):
    """vo_clips: [(mulai_detik, path)] ; sfx_events: [(mulai_detik, nama)]"""
    n = int((total + 0.5) * SR)
    vo = np.zeros(n)
    for start, path in vo_clips:
        if path:
            x = decode(path)
            i = int(start * SR)
            vo[i:i + len(x)] += x[:max(0, n - i)]
    fx = np.zeros(n)
    cache = {}
    for start, name in sfx_events:
        if name not in cache:
            cache[name] = sfx(name)
        s = cache[name]
        i = int(start * SR)
        if i < n:
            fx[i:i + len(s)] += s[:n - i] * 0.55
    bg = music(total + 0.5)
    act = np.convolve(np.abs(vo), np.ones(int(0.25 * SR)) / int(0.25 * SR), mode="same") > 0.01  # ducking
    gain = lowpass(np.where(act, 0.45, 1.0).astype(np.float64), 0.0004)
    mixed = bg * gain + fx + vo
    peak = np.max(np.abs(mixed)) or 1.0
    mixed = np.tanh(mixed / max(peak, 1.0) * 1.1) * 0.89
    pcm = (mixed * 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return out_wav
