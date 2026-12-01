#!/usr/bin/env python3
"""Render Shorts animasi 2.5D (dunia 3D + karakter 2D) dari story.json.
Pakai:  python3 render.py --out hasil.mp4
Uji cepat:  python3 render.py --still 3,12,30 --scale 0.5 --no-tts"""
import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
from multiprocessing import Pool

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import assets
import audio
from world import ENV, World, Cam, ease, lerp

HERE = os.path.dirname(os.path.abspath(__file__))
G = {}  # state global (diwariskan ke proses anak lewat fork)


def back(k):
    k = min(max(k, 0.0), 1.0)
    c1 = 1.70158
    return 1 + (c1 + 1) * (k - 1) ** 3 + c1 * (k - 1) ** 2


# ======================================================================= rencana waktu
def word_times(text, dur, words):
    toks = text.split()
    if words and len(words) == len(toks):
        return [(a, b, t) for (a, b, _), t in zip(words, toks)]
    wt = []
    for w in toks:
        x = len(re.sub(r"\W", "", w)) + 2
        if w[-1] in ".?!":
            x += 5
        elif w[-1] in ",:;":
            x += 2.5
        wt.append(x)
    tot, t0, res = sum(wt), 0.04, []
    span = dur * 0.95
    for w, x in zip(toks, wt):
        d = span * x / tot
        res.append((t0, t0 + d, w))
        t0 += d
    return res


def plan(story, work, use_tts):
    t = 0.0
    scenes = story["adegan"]
    pad = story.get("jeda_adegan", 0.55)
    for i, sc in enumerate(scenes):
        path, dur, words = audio.make_vo(sc["id"], sc["narasi"], story["suara"], work) if use_tts else (None, None, None)
        if dur is None:
            dur = len(sc["narasi"].split()) / 2.55 + 0.3
        sc["_vo"], sc["_vod"], sc["_t"] = path, dur, t
        sc["_words"] = [(a + t, b + t, w) for a, b, w in word_times(sc["narasi"], dur, words)]
        sc["_dur"] = dur + (pad if i < len(scenes) - 1 else 1.0)
        t += sc["_dur"]
    chunks = []
    for sc in scenes:
        cur = []
        for w in sc["_words"]:
            cur.append(w)
            if len(cur) >= 3 or w[2][-1] in ".?!,:;":
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
    story["_chunks"] = chunks
    story["_total"] = t
    return t


# ======================================================================= kamera & karakter
def make_cam(sc, un, t, W, H):
    shots = sc["shots"]
    s = shots[0]
    for x in shots:
        if un >= x["a"]:
            s = x
    k = ease((un - s["a"]) / max(s["b"] - s["a"], 1e-6), s.get("ease", "inout"))
    pos = lerp(s["from"], s["to"], k)
    look = lerp(s["look_from"], s["look_to"], k)
    hh = s.get("handheld", 0)
    if hh:
        pos[0] += math.sin(t * 8.3) * hh
        pos[2] += math.cos(t * 6.7) * hh
        look[0] += math.sin(t * 5.1) * hh * 0.5
    return Cam(pos, look, W, H, sc.get("lens", 30))


def char_state(c, un, t):
    pos = list(c["pos"])
    for u0, u1, to in c.get("moves", []):
        if un >= u0:
            pos = lerp(c["pos"], to, ease((un - u0) / (u1 - u0)))
    z = 0.0
    for u0, u1, n in [c["hops"]] if c.get("hops") else []:
        if u0 <= un <= u1:
            z = abs(math.sin(math.pi * n * (un - u0) / (u1 - u0))) * 0.09
    for u0, u1, amp in [c["shake"]] if c.get("shake") else []:
        if u0 <= un <= u1:
            pos[0] += math.sin(t * 55) * amp
            z += abs(math.cos(t * 47)) * amp * 0.4
    base = "neutral"
    for u, e in c.get("expr", []):
        if un >= u:
            base = e
    talk = c.get("talk")
    intervals = [[0.0, 1.0]] if talk == "all" else (talk or [])
    expr = base
    if any(a <= un <= b for a, b in intervals) and int(t * 6) % 2 == 0:
        expr = "talk"
    sc = 1.0
    pu = c.get("pop")
    if pu is not None:
        k = (un - pu) * G["scene_len"] / 0.28
        sc = 0.001 if k < 0 else back(k)
    sc *= 1 + 0.012 * math.sin(t * 2.6 + pos[0])
    return [pos[0], pos[1], pos[2] + z], expr, max(sc, 0.001)


# ======================================================================= adegan dunia
def blend_env(e1, e2, k):
    out = {}
    for key, v in e1.items():
        v2 = e2.get(key, v)
        if isinstance(v, tuple):
            out[key] = tuple(int(round(a + (b - a) * k)) for a, b in zip(v, v2))
        elif isinstance(v, bool):
            out[key] = v2 if k > 0.5 else v
        elif isinstance(v, (int, float)):
            out[key] = v + (v2 - v) * k
        else:
            out[key] = v
    return out


def render_world(sc, un, t):
    W, H = G["W"], G["H"]
    w = G["world"]
    e = ENV[sc["env"]]
    cam = make_cam(sc, un, t, W, H)
    if sc.get("env_to"):  # peralihan lingkungan, mis. senja -> malam
        e = blend_env(e, ENV[sc["env_to"]], ease(un))
        im = w.sky(e)
    else:
        key = ("sky", sc["env"])
        if key not in G["cache"]:
            G["cache"][key] = w.sky(e)
        im = G["cache"][key].copy()
    if sc["env"].startswith("village"):
        w.village(im, cam, e, t)
    else:
        w.room(im, cam, e, t)
    items, lights = [], []
    for p in sc.get("props", []):
        x, y, z = p["pos"]
        if p["s"] == "pagar":
            for k in range(p.get("count", 8)):
                items.append(("prop", "pagar", [x + k * p.get("step", 1.0), y, z], p["h"], 1.0))
        else:
            hh = p["h"] * (1 + 0.025 * math.sin(t * 13)) if p["s"] == "pelita" else p["h"]
            items.append(("prop", p["s"], [x, y, z], hh, 1.0))
        if p.get("light"):
            lp = p.get("lp") or [x, y, z + p["h"] * 0.55]
            lights.append((lp, p["light"]))
    if sc["env"] == "room_night":
        lights.append(([0.0, 8.4, 2.1], 2.4))
    for c in sc.get("chars", []):
        pos, expr, k = char_state(c, un, t)
        items.append(("char", f"{c['n']}_{expr}", pos, c["h"] * k, 1.0))
        hd = c.get("hold")
        if hd and k > 0.5:
            items.append(("prop", hd["s"], [pos[0] + hd["dx"], pos[1] - 0.05, pos[2] + hd["dz"]], hd["h"] * k, 1.0))
    for b in sc.get("bubble", []):
        if b["a"] <= un <= b["b"]:
            k = back((un - b["a"]) * G["scene_len"] / 0.3)
            pos = [b["pos"][0], b["pos"][1], b["pos"][2] + 0.04 * math.sin(t * 6)]
            items.append(("prop", b["s"], pos, b["h"] * max(k, 0.01), 1.0))
    depth = lambda it: float(np.dot(np.array(it[2]) - cam.C, cam.fw))
    items.sort(key=lambda it: -depth(it))
    for kind, name, pos, h, br in items:
        w.billboard(im, cam, name, pos, h)
    dk = sc.get("darkness")
    im = w.lighting(im, cam, e, lights, t, dk)
    if sc.get("sepia"):
        a = np.asarray(im, np.float32)
        g = a.mean(2, keepdims=True)
        sep = g * np.array([1.12, 0.95, 0.74], np.float32)
        k = sc["sepia"]
        im = Image.fromarray(np.clip(a * (1 - k) + sep * k, 0, 255).astype(np.uint8))
    return im


# ======================================================================= adegan kartu 2D
def gradient(W, H, c1, c2):
    key = ("grad", c1, c2)
    if key not in G["cache"]:
        a = np.array([int(c1[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
        b = np.array([int(c2[i:i + 2], 16) for i in (1, 3, 5)], np.float32)
        col = a[None, :] + (b - a)[None, :] * np.linspace(0, 1, H)[:, None]
        G["cache"][key] = Image.fromarray(np.repeat(col[:, None, :], W, 1).astype(np.uint8))
    return G["cache"][key].copy()


def glow_overlay(im, centers, t, strength=0.5):
    W, H = im.size
    w4, h4 = W // 4, H // 4
    yy, xx = np.mgrid[0:h4, 0:w4].astype(np.float32)
    m = np.zeros((h4, w4), np.float32)
    for cx, cy, r in centers:
        fl = 1 + 0.1 * math.sin(t * 17) + 0.05 * math.sin(t * 29)
        d = np.sqrt((xx * 4 - cx) ** 2 + (yy * 4 - cy) ** 2) / (r * fl)
        m = np.maximum(m, np.clip(1 - d, 0, 1) ** 1.6)
    m = np.asarray(Image.fromarray(m).resize((W, H), Image.BILINEAR))[..., None]
    a = np.asarray(im, np.float32)
    out = a * (0.45 + 0.55 * m) + m * np.array([255, 170, 70], np.float32) * strength * 0.35
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def render_cards(sc, un, t):
    W, H = G["W"], G["H"]
    S = W / 720
    im = gradient(W, H, sc["bg"], sc["bg2"])
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(5)
    for i in range(46):  # debu / bara melayang
        x, y, z, sp = rng.uniform(0, 1), rng.uniform(0, 1), rng.uniform(0.3, 1.0), rng.uniform(0.02, 0.06)
        yy = ((y - t * sp) % 1.0) * H
        xx = (x + 0.02 * math.sin(t + i)) * W
        r = (2 + 4 * z) * S
        c = 180 if not sc.get("api") else 255
        d.ellipse([xx - r, yy - r, xx + r, yy + r], fill=(c, int(c * 0.8), int(c * 0.5)) if sc.get("api") else (c, c, c))
    cam = sc.get("cam2d", {})
    zoom = cam.get("zoom_from", 1.0) + (cam.get("zoom_to", 1.0) - cam.get("zoom_from", 1.0)) * ease(un)
    pan = lerp(cam.get("pan_from", [0, 0]), cam.get("pan_to", [0, 0]), ease(un))
    centers = []
    for L in sc["layers"]:
        if un < L["a"]:
            continue
        k = (un - L["a"]) * G["scene_len"] / 0.45
        anim = L.get("anim", "pop")
        sx, sy = L["x"], L["y"]
        scl = 1.0
        if anim == "pop":
            scl = max(back(k), 0.001)
        elif anim == "slide_left":
            sx -= (1 - ease(k)) * 0.8
        elif anim == "slide_right":
            sx += (1 - ease(k)) * 0.8
        spr = assets.load(L["s"])
        wpx = L["w"] * W * scl * zoom
        hpx = wpx * spr.height / spr.width
        if wpx < 2:
            continue
        rot = L.get("rot", 0)
        if L.get("shake"):
            u0, u1, amp = L["shake"]
            if u0 <= un <= u1:
                rot += math.sin(t * 40) * amp
                sx += math.sin(t * 53) * 0.004 * amp
        sp = spr.resize((max(int(wpx), 1), max(int(hpx), 1)), Image.BILINEAR)
        if L.get("tint"):
            a = sp.split()[3]
            sp = Image.eval(sp.convert("RGB"), lambda v: int(v * (1 - L["tint"]))).convert("RGBA")
            sp.putalpha(a)
        if rot:
            sp = sp.rotate(rot, expand=True, resample=Image.BICUBIC)
        px = W / 2 + (sx * W - W / 2) * zoom + pan[0] * W * L.get("z", 1)
        py = H / 2 + (sy * H - H / 2) * zoom + pan[1] * H * L.get("z", 1)
        im.paste(sp, (int(px - sp.width / 2), int(py - sp.height / 2)), sp)
        if L.get("glow"):
            centers.append((px, py, 420 * S))
    if sc.get("api"):
        im = glow_overlay(im, centers or [(W * 0.8, H * 0.2, 380 * S)], t)
    return im


def render_scene(i, t):
    sc = G["story"]["adegan"][i]
    un = max((t - sc["_t"]) / sc["_vod"], 0.0)
    G["scene_len"] = sc["_vod"]
    im = render_world(sc, un, t) if sc["jenis"] == "world" else render_cards(sc, un, t)
    draw_texts(im, sc, un, t)
    return im


# ======================================================================= teks
def fnt(size):
    key = ("f", int(size))
    if key not in G["cache"]:
        G["cache"][key] = assets.font(int(size))
    return G["cache"][key]


def wrap(text, f, maxw):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if f.getlength(trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    return lines + [cur]


def text_sprite(text, style):
    key = ("txt", text, style, G["W"])
    if key in G["cache"]:
        return G["cache"][key]
    S = G["W"] / 720
    cfg = {"hook": (66, (255, 225, 40), 8, False), "judul": (44, (255, 255, 255), 0, True),
           "seru": (84, (255, 80, 70), 7, False), "kecil": (27, (235, 235, 240), 0, True)}[style]
    f = fnt(cfg[0] * S)
    lines = wrap(text, f, G["W"] * 0.86)
    lh = int(cfg[0] * S * 1.18)
    wpx = int(max(f.getlength(l) for l in lines) + 60 * S)
    hpx = int(lh * len(lines) + 36 * S)
    sp = Image.new("RGBA", (wpx, hpx), (0, 0, 0, 0))
    d = ImageDraw.Draw(sp)
    if cfg[3]:
        d.rounded_rectangle([0, 0, wpx - 1, hpx - 1], radius=int(26 * S), fill=(18, 16, 28, 205))
    for n, l in enumerate(lines):
        xy = (wpx / 2, 18 * S + lh * (n + 0.5))
        sw = int(cfg[2] * S)
        d.text(xy, l, font=f, fill=cfg[1], anchor="mm", stroke_width=sw, stroke_fill=(15, 12, 20) if style != "seru" else (255, 255, 255))
        if style == "seru":
            d.text(xy, l, font=f, fill=cfg[1], anchor="mm")
    G["cache"][key] = sp
    return sp


def draw_texts(im, sc, un, t):
    W, H = im.size
    ypos = {"hook": 0.19, "judul": 0.16, "seru": 0.27, "kecil": 0.075}
    for tx in sc.get("teks", []):
        if not (tx["a"] <= un <= tx["b"] + 0.02):
            continue
        k = (un - tx["a"]) * G["scene_len"] / 0.3
        scl = 0.6 + 0.4 * back(k)
        fade = min(max((tx["b"] + 0.02 - un) * G["scene_len"] / 0.2, 0), 1) * min(k * 3, 1)
        sp = text_sprite(tx["isi"], tx["gaya"])
        if tx["gaya"] == "seru":
            sp = sp.rotate(math.sin(t * 22) * 2.5, expand=True, resample=Image.BICUBIC)
        w2, h2 = max(int(sp.width * scl), 1), max(int(sp.height * scl), 1)
        sp = sp.resize((w2, h2), Image.BILINEAR)
        if fade < 1:
            a = sp.split()[3].point(lambda v: int(v * fade))
            sp.putalpha(a)
        im.paste(sp, (int(W / 2 - w2 / 2), int(H * ypos[tx["gaya"]] - h2 / 2)), sp)


def draw_subtitle(im, t):
    S = im.size[0] / 720
    W, H = im.size
    cur = None
    chunks = G["story"]["_chunks"]
    for i, ch in enumerate(chunks):
        end = chunks[i + 1][0][0] if i + 1 < len(chunks) else ch[-1][1] + 0.4
        end = min(end, ch[-1][1] + 0.35)
        if ch[0][0] - 0.02 <= t <= end:
            cur = ch
    if not cur:
        return
    f = fnt(60 * S)
    gap = 16 * S
    ws = [f.getlength(w[2]) for w in cur]
    total = sum(ws) + gap * (len(cur) - 1)
    if total > W * 0.94:  # pecah dua baris
        half = len(cur) // 2 or 1
        rows = [cur[:half], cur[half:]]
    else:
        rows = [cur]
    d = ImageDraw.Draw(im)
    y = H * 0.66 - (len(rows) - 1) * 40 * S
    for row in rows:
        rw = [f.getlength(w[2]) for w in row]
        x = W / 2 - (sum(rw) + gap * (len(row) - 1)) / 2
        for w, wd in zip(row, rw):
            active = w[0] <= t
            now = w[0] <= t <= w[1]
            col = (255, 214, 10) if now else ((255, 255, 255) if not active or t > w[1] else (255, 255, 255))
            k = 1.0
            if now:
                k = 1.0 + 0.18 * max(0.0, 1 - (t - w[0]) / 0.12)
            if k > 1.01:
                big = fnt(60 * S * k)
                d.text((x + wd / 2, y), w[2], font=big, fill=col, anchor="mm", stroke_width=int(8 * S), stroke_fill=(10, 8, 14))
            else:
                d.text((x + wd / 2, y), w[2], font=f, fill=col, anchor="mm", stroke_width=int(8 * S), stroke_fill=(10, 8, 14))
            x += wd + gap
        y += 84 * S


# ======================================================================= transisi
def transition(A, B, p, kind):
    p = ease(p)
    W, H = A.size
    if kind == "push":
        out = Image.new("RGB", (W, H))
        off = int(W * p)
        out.paste(A, (-off, 0))
        out.paste(B, (W - off, 0))
        return out
    if kind == "iris":
        m = Image.new("L", (W // 4, H // 4), 0)
        r = p * math.hypot(W, H) / 8 * 1.15
        ImageDraw.Draw(m).ellipse([W / 8 - r, H / 8 - r, W / 8 + r, H / 8 + r], fill=255)
        m = m.filter(ImageFilter.GaussianBlur(2)).resize((W, H), Image.BILINEAR)
        return Image.composite(B, A, m)
    return Image.blend(A, B, p)


# ======================================================================= frame
def render_frame(fi):
    st = G["story"]
    t = fi / st["fps"]
    sc = st["adegan"]
    i = 0
    for k, s in enumerate(sc):
        if s["_t"] <= t:
            i = k
    T = st.get("transisi_detik", 0.4)
    im = render_scene(i, t)
    if i + 1 < len(sc):
        nt = sc[i + 1]["_t"]
        kind = sc[i].get("transisi", "dissolve")
        if kind != "none" and t >= nt - T:
            im = transition(im, render_scene(i + 1, t), (t - (nt - T)) / T, kind)
    draw_subtitle(im, t)
    return im.convert("RGB").tobytes()


def init(story, W, H, work):
    G.update(story=story, W=W, H=H, cache={}, world=World(W, H, story["fps"]), scene_len=1.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--story", default=os.path.join(HERE, "story.json"))
    ap.add_argument("--out", default="hasil.mp4")
    ap.add_argument("--work", default=os.path.join(HERE, "work"))
    ap.add_argument("--scale", type=float, default=1.0, help="skala resolusi render (0.5 = cepat)")
    ap.add_argument("--size", default="", help="ukuran akhir, mis. 1080x1920")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--still", default="", help="simpan PNG pada detik tertentu: 3,12,30")
    ap.add_argument("--no-tts", action="store_true")
    ap.add_argument("--require-voice", action="store_true", help="gagal jika suara narasi tidak berhasil dibuat")
    ap.add_argument("--limit", type=float, default=0, help="render hanya N detik pertama")
    a = ap.parse_args()
    story = json.load(open(a.story, encoding="utf-8"))
    W, H = int(story["width"] * a.scale) // 2 * 2, int(story["height"] * a.scale) // 2 * 2
    os.makedirs(a.work, exist_ok=True)
    total = plan(story, a.work, not a.no_tts)
    if a.require_voice and any(sc["_vo"] is None for sc in story["adegan"]):
        sys.exit("GAGAL: suara narasi tidak terbuat (edge-tts/espeak-ng). Rekam sendiri ke vo/scene_01.mp3 dst.")
    print(f"[plan] {len(story['adegan'])} adegan, total {total:.1f} dtk, render {W}x{H}", flush=True)
    for sc in story["adegan"]:
        print(f"   adegan {sc['id']}: mulai {sc['_t']:.1f}s, suara {sc['_vod']:.1f}s", flush=True)
    init(story, W, H, a.work)
    if a.still:
        os.makedirs(a.work, exist_ok=True)
        for s in a.still.split(","):
            fi = int(float(s) * story["fps"])
            im = Image.frombytes("RGB", (W, H), render_frame(fi))
            p = os.path.join(a.work, f"still_{float(s):05.1f}.png")
            im.save(p)
            print("[still]", p, flush=True)
        return
    ev = []
    for sc in story["adegan"]:
        for u, name in sc.get("sfx", []):
            ev.append((sc["_t"] + u * sc["_vod"], name))
    wav = audio.mix(total, [(sc["_t"], sc["_vo"]) for sc in story["adegan"]], ev, os.path.join(a.work, "mix.wav"))
    n = int((a.limit or total) * story["fps"])
    n = min(n, int(total * story["fps"]))
    ow, oh = (a.size.split("x") + ["", ""])[:2] if a.size else (W, H)
    vf = f"scale={ow}:{oh}:flags=lanczos" if a.size else "null"
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(story["fps"]),
           "-i", "-", "-i", wav, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "160k", "-t", f"{n / story['fps']:.3f}", "-movflags", "+faststart", a.out]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    workers = a.workers or max(os.cpu_count() or 1, 1)
    t0 = time.time()
    with Pool(workers, initializer=init, initargs=(story, W, H, a.work)) as pool:
        for k, buf in enumerate(pool.imap(render_frame, range(n), chunksize=4)):
            ff.stdin.write(buf)
            if k % 90 == 0:
                print(f"[render] {k}/{n} ({time.time() - t0:.0f}s)", flush=True)
    ff.stdin.close()
    ff.wait()
    print(f"[selesai] {a.out} ({time.time() - t0:.0f}s)", flush=True)


if __name__ == "__main__":
    main()
