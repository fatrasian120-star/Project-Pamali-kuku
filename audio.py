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
    return _sfx2(name)


def hp(x, a):
    return x - lowpass(x, a)


def nz(n):
    return rng.normal(0, 1, n)


def at(out, s, t0, g=1.0):
    i = int(t0 * SR)
    if i < len(out):
        j = min(len(out), i + len(s))
        out[i:j] += s[:j - i] * g


def _sfx2(name):
    t_ = lambda d: np.arange(int(d * SR)) / SR
    if name == "siul":  # siulan dua nada
        f = np.concatenate([np.linspace(1800, 2350, int(0.35 * SR)), np.linspace(2350, 1900, int(0.4 * SR))])
        t = np.arange(len(f)) / SR
        f = f + 28 * np.sin(2 * np.pi * 6 * t)
        w = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(t / 0.04, 1) * np.minimum((t[-1] - t) / 0.12, 1)
        return 0.5 * w + 0.03 * hp(nz(len(f)), 0.3) * np.minimum(t / 0.04, 1)
    if name == "sapu":  # sapuan lidi
        t = t_(0.95)
        mod = (0.5 + 0.5 * np.sin(2 * np.pi * 5.5 * t - np.pi / 2)) ** 1.5
        x = hp(nz(len(t)), 0.12) * mod
        return 0.9 * x * np.minimum(t / 0.05, 1) * np.minimum((t[-1] - t) / 0.15, 1)
    if name == "koin":
        out = np.zeros(int(0.75 * SR))
        for o in (0.0, 0.07, 0.15, 0.26, 0.36):
            f = float(rng.choice([2400, 3100, 3700, 4300]))
            at(out, 0.35 * sine(f, 0.4, 0.001, 0.09) + 0.12 * sine(f * 2.4, 0.4, 0.001, 0.05), o)
        return out
    if name == "derit":  # pintu berderit
        n = int(0.55 * SR)
        t = np.arange(n) / SR
        f = np.linspace(210, 360, n) + 14 * np.sin(2 * np.pi * 9 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        w = np.sin(ph) + 0.5 * np.sin(2 * ph) + 0.3 * np.sin(3 * ph)
        w = w * (0.65 + 0.35 * np.sin(2 * np.pi * 23 * t)) * np.minimum(t / 0.05, 1) * np.minimum((t[-1] - t) / 0.1, 1)
        return 0.28 * w + 0.05 * lowpass(nz(n), 0.1)
    if name == "bruk":  # benturan kayu keras
        out = np.zeros(int(0.45 * SR))
        at(out, 0.9 * sine(np.linspace(120, 45, 200), 0.35, 0.002, 0.09), 0.0)
        n = int(0.08 * SR)
        at(out, 0.7 * lowpass(nz(n), 0.25) * env(n, 0.001, 0.025), 0.0)
        at(out, 0.35 * sine(780, 0.08, 0.001, 0.015), 0.0)
        return out
    if name == "langkah":
        out = np.zeros(int(1.0 * SR))
        for k, o in enumerate((0.0, 0.26, 0.52, 0.78)):
            n = int(0.09 * SR)
            step = 0.6 * lowpass(nz(n), 0.08) * env(n, 0.002, 0.03) + 0.5 * sine(85, 0.09, 0.002, 0.04)
            at(out, step, o, 0.8 + 0.2 * (k % 2))
        return out
    if name == "ketuk":
        out = np.zeros(int(0.7 * SR))
        for o in (0.0, 0.2, 0.4):
            n = int(0.05 * SR)
            at(out, 0.8 * sine(240, 0.05, 0.001, 0.03) + 0.4 * hp(nz(n), 0.2) * env(n, 0.001, 0.01), o)
        return out
    if name == "piring_pecah":
        out = np.zeros(int(1.0 * SR))
        n = int(0.15 * SR)
        at(out, 0.8 * hp(nz(n), 0.1) * env(n, 0.001, 0.04), 0.0)
        at(out, 0.7 * sine(130, 0.12, 0.001, 0.04), 0.0)
        for _ in range(9):
            f = float(rng.uniform(2500, 6500))
            at(out, 0.28 * sine(f, 0.12, 0.001, 0.04), float(rng.uniform(0.02, 0.55)))
        return out
    if name == "kunyah":
        out = np.zeros(int(0.9 * SR))
        for o in (0.0, 0.2, 0.4, 0.6):
            n = int(0.13 * SR)
            c = 0.9 * lowpass(nz(n), 0.07) * env(n, 0.012, 0.045) + 0.25 * hp(nz(n), 0.3) * env(n, 0.002, 0.012)
            at(out, c, o)
        return out
    if name == "uhuk":  # batuk
        out = np.zeros(int(0.5 * SR))
        for o in (0.0, 0.18):
            n = int(0.14 * SR)
            c = 0.8 * lowpass(nz(n), 0.22) * env(n, 0.004, 0.05) + 0.5 * sine(np.linspace(230, 150, 100), 0.14, 0.004, 0.06)
            at(out, c, o)
        return out
    if name == "nyamuk":
        t = t_(1.5)
        f = 430 + 28 * np.sin(2 * np.pi * 3 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        w = (np.sin(ph) + 0.3 * np.sin(2 * ph)) * (0.7 + 0.3 * np.sin(2 * np.pi * 9 * t))
        return 0.2 * w * np.minimum(t / 0.2, 1) * np.minimum((t[-1] - t) / 0.3, 1)
    if name == "angin":
        t = t_(2.0)
        x = lowpass(nz(len(t)), 0.012)
        x = x / (np.max(np.abs(x)) or 1.0)
        return 0.4 * x * np.sin(np.pi * t / t[-1]) ** 2
    if name == "kaget":
        n = int(0.3 * SR)
        f = np.linspace(1150, 380, n)
        ph = 2 * np.pi * np.cumsum(f) / SR
        return 0.5 * (np.sin(ph) + 0.4 * np.sin(2 * ph)) * env(n, 0.003, 0.12)
    if name == "tanya":
        out = np.zeros(int(0.4 * SR))
        at(out, 0.4 * sine(520, 0.16, 0.004, 0.08), 0.0)
        at(out, 0.4 * sine(700, 0.2, 0.004, 0.1), 0.14)
        return out
    if name == "ding":
        return 0.45 * sine(1760, 0.6, 0.002, 0.22) + 0.14 * sine(2640, 0.6, 0.002, 0.12)
    if name == "plak":
        n = int(0.15 * SR)
        return 0.8 * hp(nz(n), 0.15) * env(n, 0.001, 0.03) + 0.6 * sine(np.linspace(320, 140, 80), 0.15, 0.001, 0.04)
    if name == "tik":
        n = int(0.09 * SR)
        return 0.35 * sine(2600, 0.09, 0.001, 0.012) + 0.2 * hp(nz(n), 0.3) * env(n, 0.001, 0.01)
    if name == "api":  # nyala pelita berkeretak
        out = np.zeros(int(1.5 * SR))
        at(out, 0.05 * lowpass(nz(len(out)), 0.02), 0.0)
        for _ in range(16):
            n = int(float(rng.uniform(0.006, 0.02)) * SR)
            at(out, float(rng.uniform(0.1, 0.5)) * hp(nz(n), 0.2) * env(n, 0.0005, 0.004), float(rng.uniform(0, 1.4)))
        return out
    if name == "salah":
        out = np.zeros(int(0.35 * SR))
        for o in (0.0, 0.17):
            t = t_(0.13)
            q = np.sign(np.sin(2 * np.pi * 150 * t)) * np.minimum(t / 0.01, 1) * np.minimum((t[-1] - t) / 0.02, 1)
            at(out, 0.28 * lowpass(q, 0.3), o)
        return out
    if name == "pisau":  # sret logam
        n = int(0.45 * SR)
        x = hp(nz(n), 0.08) * env(n, 0.002, 0.12)
        f = np.linspace(3300, 5400, n)
        return 0.6 * x + 0.2 * np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.002, 0.15)
    if name == "gema":
        out = np.zeros(int(0.9 * SR))
        for k, o in enumerate((0.0, 0.22, 0.44)):
            at(out, 0.4 * sine(900, 0.2, 0.003, 0.09) * (0.6 ** k), o)
        return out
    if name == "dengkur":
        t = t_(1.7)
        breath = np.where(t < 0.85, np.sin(np.pi * t / 0.85), np.sin(np.pi * (t - 0.85) / 0.85)) ** 2
        x = lowpass(nz(len(t)), 0.035) * (0.5 + 0.5 * np.sin(2 * np.pi * 28 * t))
        x = x / (np.max(np.abs(x)) or 1.0)
        return 0.4 * x * breath
    if name == "air":
        n = int(0.8 * SR)
        x = lowpass(nz(n), 0.3) - lowpass(nz(n), 0.03)
        x = x / (np.max(np.abs(x)) or 1.0)
        out = 0.35 * x * env(n, 0.02, 0.35)
        for _ in range(4):
            at(out, 0.25 * sine(np.linspace(300, 750, 120), 0.12, 0.003, 0.05), float(rng.uniform(0.05, 0.55)))
        return out
    if name == "fump":  # bantal empuk
        n = int(0.3 * SR)
        return 0.9 * lowpass(nz(n), 0.04) * env(n, 0.004, 0.08) + 0.5 * sine(70, 0.3, 0.003, 0.09)
    if name == "blup":
        out = np.zeros(int(0.5 * SR))
        for o in (0.0, 0.13, 0.26):
            at(out, 0.4 * sine(np.linspace(250, 520, 120), 0.1, 0.003, 0.05), o)
        return out
    if name == "plop":
        return 0.5 * sine(np.linspace(300, 1100, 100), 0.12, 0.002, 0.045)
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
    mixed = bg * gain + fx * gain ** 0.7 + vo
    peak = np.max(np.abs(mixed)) or 1.0
    mixed = np.tanh(mixed / max(peak, 1.0) * 1.1) * 0.89
    pcm = (mixed * 32767).astype(np.int16)
    with wave.open(out_wav, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return out_wav
