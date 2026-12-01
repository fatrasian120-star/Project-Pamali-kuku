#!/usr/bin/env python3
"""Dunia 3D ringan: kamera perspektif, lantai/dinding poligon, kartu 2D (billboard),
pencahayaan malam dengan nyala pelita yang berkedip. Hanya numpy + Pillow."""
import math

import numpy as np
from PIL import Image, ImageDraw

import assets

NEAR = 0.25


def ease(t, k="inout"):
    t = min(max(t, 0.0), 1.0)
    return t if k == "linear" else t * t if k == "in" else 1 - (1 - t) ** 2 if k == "out" else t * t * (3 - 2 * t)


def lerp(a, b, t):
    return [a[i] + (b[i] - a[i]) * t for i in range(len(a))]


def shade(c, k):
    return tuple(int(max(0, min(255, v * k))) for v in c)


class Cam:
    def __init__(s, pos, look, W, H, lens):
        s.C = np.array(pos, float)
        fw = np.array(look, float) - s.C
        fw /= np.linalg.norm(fw)
        r = np.cross(fw, [0, 0, 1.0])
        r /= np.linalg.norm(r)
        s.fw, s.r, s.u = fw, r, np.cross(r, fw)
        s.W, s.H = W, H
        s.f = lens / 36.0 * H

    def to_cam(s, P):
        v = np.atleast_2d(np.asarray(P, float)) - s.C
        return np.stack([v @ s.r, v @ s.u, v @ s.fw], 1)

    def px(s, c):
        z = np.maximum(c[:, 2], 1e-3)
        return s.W / 2 + s.f * c[:, 0] / z, s.H / 2 - s.f * c[:, 1] / z

    def project(s, P):
        c = s.to_cam(P)
        x, y = s.px(c)
        return x, y, c[:, 2]

    def poly(s, pts):
        """Potong poligon 3D terhadap bidang dekat, kembalikan titik layar."""
        c = s.to_cam(pts)
        out = []
        n = len(c)
        for i in range(n):
            a, b = c[i], c[(i + 1) % n]
            ina, inb = a[2] > NEAR, b[2] > NEAR
            if ina:
                out.append(a)
            if ina != inb:
                t = (NEAR - a[2]) / (b[2] - a[2])
                out.append(a + (b - a) * t)
        if len(out) < 3:
            return None
        x, y = s.px(np.array(out))
        return list(zip(x.tolist(), y.tolist()))


# ------------------------------------------------------------------ lingkungan
ENV = {
    "room_night": dict(floor=(142, 98, 60), floor2=(124, 84, 50), wall=(176, 128, 84), wall2=(160, 114, 74),
                       sky=(18, 22, 48), dark=0.80, tint=(14, 18, 44), glow=(255, 175, 80), moon=True),
    "room_day": dict(floor=(196, 150, 100), floor2=(180, 134, 88), wall=(238, 214, 170), wall2=(226, 200, 156),
                     sky=(150, 205, 245), dark=0.0, tint=(255, 255, 255), glow=(255, 255, 220), moon=False),
    "village_night": dict(floor=(40, 52, 40), floor2=(34, 46, 36), wall=(0, 0, 0), wall2=(0, 0, 0),
                          sky=(10, 14, 38), sky_bot=(12, 18, 48), dark=0.82, tint=(10, 14, 40), glow=(255, 175, 80),
                          moon=True, star_a=1.0, sun_a=0.0),
    "village_dusk": dict(floor=(92, 74, 54), floor2=(80, 64, 46), wall=(0, 0, 0), wall2=(0, 0, 0),
                         sky=(78, 64, 140), sky_bot=(255, 154, 92), dark=0.22, tint=(185, 135, 150), glow=(255, 205, 130),
                         moon=False, star_a=0.0, sun_a=1.0),
}
ROOM = dict(x0=-4.6, x1=4.6, y0=-6.0, y1=9.0, h=3.6)


class World:
    def __init__(s, W, H, fps=30):
        s.W, s.H, s.fps = W, H, fps
        s._spr = {}
        s._stars = np.random.default_rng(3).uniform(0, 1, (70, 3))
        yy, xx = np.mgrid[0:H // 4, 0:W // 4].astype(np.float32)
        s._yy, s._xx = yy * 4, xx * 4

    def sprite(s, name):
        return assets.load(name)

    # ----- latar
    def sky(s, e):
        top, bot = np.array(e["sky"], float), np.array(e["sky"], float) * (1.25 if e["moon"] else 0.9)
        if not e["moon"]:
            bot = np.array([205, 232, 250], float)
        if e.get("sky_bot") is not None:
            bot = np.array(e["sky_bot"], float)
        col = (top[None, :] + (bot - top)[None, :] * np.linspace(0, 1, s.H)[:, None]).astype(np.uint8)
        return Image.fromarray(np.repeat(col[:, None, :], s.W, 1))

    def room(s, im, cam, e, t):
        d = ImageDraw.Draw(im)
        R = ROOM
        # dinding belakang (papan vertikal)
        n = 14
        for i in range(n):
            xa = R["x0"] + (R["x1"] - R["x0"]) * i / n
            xb = R["x0"] + (R["x1"] - R["x0"]) * (i + 1) / n
            pts = cam.poly([(xa, R["y1"], 0), (xb, R["y1"], 0), (xb, R["y1"], R["h"]), (xa, R["y1"], R["h"])])
            if pts:
                d.polygon(pts, fill=e["wall"] if i % 2 == 0 else e["wall2"])
        # dinding kiri & kanan
        for sx, x in ((0, R["x0"]), (1, R["x1"])):
            for i in range(10):
                ya = R["y0"] + (R["y1"] - R["y0"]) * i / 10
                yb = R["y0"] + (R["y1"] - R["y0"]) * (i + 1) / 10
                pts = cam.poly([(x, ya, 0), (x, yb, 0), (x, yb, R["h"]), (x, ya, R["h"])])
                if pts:
                    d.polygon(pts, fill=shade(e["wall"] if i % 2 == 0 else e["wall2"], 0.86))
        # jendela + langit
        win = [(-1.4, R["y1"] - 0.02, 1.2), (1.4, R["y1"] - 0.02, 1.2), (1.4, R["y1"] - 0.02, 2.9), (-1.4, R["y1"] - 0.02, 2.9)]
        pts = cam.poly(win)
        if pts:
            d.polygon(pts, fill=e["sky"] if e["moon"] else (170, 215, 245), outline=(70, 44, 24))
            if e["moon"]:
                mx, my, mz = cam.project([(0.7, R["y1"] - 0.05, 2.35)])
                rad = max(cam.f * 0.28 / max(mz[0], 0.3), 2)
                d.ellipse([mx[0] - rad, my[0] - rad, mx[0] + rad, my[0] + rad], fill=(250, 245, 210))
            for a in ((0, 1.2, 2.9), (1, 1.2, 2.9)):
                pass
            for p in ((-0.0, 1.2, 2.9), ):
                px = cam.poly([(-0.04, R["y1"] - 0.03, 1.2), (0.04, R["y1"] - 0.03, 1.2), (0.04, R["y1"] - 0.03, 2.9), (-0.04, R["y1"] - 0.03, 2.9)])
                if px:
                    d.polygon(px, fill=(70, 44, 24))
        pts = cam.poly([(R["x0"], R["y0"], R["h"]), (R["x1"], R["y0"], R["h"]), (R["x1"], R["y1"], R["h"]), (R["x0"], R["y1"], R["h"])])
        if pts:
            d.polygon(pts, fill=shade(e["wall"], 0.62))
        # lantai (papan memanjang)
        n = 12
        for i in range(n):
            xa = R["x0"] + (R["x1"] - R["x0"]) * i / n
            xb = R["x0"] + (R["x1"] - R["x0"]) * (i + 1) / n
            pts = cam.poly([(xa, R["y0"], 0), (xb, R["y0"], 0), (xb, R["y1"], 0), (xa, R["y1"], 0)])
            if pts:
                d.polygon(pts, fill=e["floor"] if i % 2 == 0 else e["floor2"])
        for yy in np.arange(-4, 9.1, 1.5):
            seg = cam.poly([(R["x0"], yy, 0), (R["x1"], yy, 0), (R["x1"], yy + 0.04, 0), (R["x0"], yy + 0.04, 0)])
            if seg:
                d.polygon(seg, fill=shade(e["floor2"], 0.8))
        # tikar
        pts = cam.poly([(-2.2, 3.8, 0.004), (2.4, 3.8, 0.004), (2.4, 7.2, 0.004), (-2.2, 7.2, 0.004)])
        if pts:
            d.polygon(pts, fill=shade((170, 60, 60), 1.0 if not e["moon"] else 0.95))

    def village(s, im, cam, e, t):
        d = ImageDraw.Draw(im)
        # bintang
        star_a = e.get("star_a", 1.0)
        for sx, sy, sz in (s._stars if star_a > 0.03 else []):
            tw = 0.6 + 0.4 * math.sin(t * 2 + sz * 20)
            c = int((120 + 120 * tw) * min(star_a, 1.0))
            d.ellipse([sx * s.W, sy * s.H * 0.4, sx * s.W + 3, sy * s.H * 0.4 + 3], fill=(c, c, max(c - 10, 0)))
        hd = np.array([cam.fw[0], cam.fw[1], 0.0])
        hd /= max(np.linalg.norm(hd), 1e-6)
        sa = e.get("sun_a", 0.0)
        if sa > 0.02:  # matahari terbenam: turun ke garis horizon lalu tertutup tanah
            sxp, syp, szp = cam.project([cam.C + hd * 80 + np.array([-8, 0, -3 + 9 * sa])])
            if szp[0] > 1:
                r = 46 * s.W / 720
                d.ellipse([sxp[0] - r * 1.9, syp[0] - r * 1.9, sxp[0] + r * 1.9, syp[0] + r * 1.9], fill=(255, 175, 115))
                d.ellipse([sxp[0] - r, syp[0] - r, sxp[0] + r, syp[0] + r], fill=(255, 228, 160))
        _, hy, _ = cam.project([cam.C + hd * 400 + np.array([0, 0, -cam.C[2]])])
        hy = int(min(max(hy[0], 0), s.H))
        d.rectangle([0, hy, s.W, s.H], fill=e["floor"])
        mx, my, mz = cam.project([cam.C + hd * 60 + np.array([6, 0, 22])])
        if e["moon"] and mz[0] > 1:
            d.ellipse([mx[0] - 34, my[0] - 34, mx[0] + 34, my[0] + 34], fill=(250, 245, 210))
        g = np.random.default_rng(11)
        pts = np.stack([g.uniform(-14, 14, 600), g.uniform(-2, 30, 600), np.zeros(600)], 1)
        px, py, pz = cam.project(pts)
        order = np.argsort(-pz)
        for i in order:
            if pz[i] < 0.5 or not (-30 < px[i] < s.W + 30 and hy < py[i] < s.H + 30):
                continue
            w = 0.35 * cam.f / pz[i]
            d.ellipse([px[i] - w, py[i] - w * 0.3, px[i] + w, py[i] + w * 0.3], fill=e["floor2"])

    # ----- billboard
    def billboard(s, im, cam, name, pos, h, flip=False, bright=1.0, dz=0.0):
        spr = s.sprite(name)
        base = np.array(pos, float)
        bx, by, bz = cam.project([base])
        tx, ty, _ = cam.project([base + [0, 0, h]])
        if bz[0] < NEAR + 0.05:
            return None
        ph = by[0] - ty[0]
        if ph < 1.5 or ph > 3500:
            return None
        pw = ph * spr.width / spr.height
        sp = spr.resize((max(int(pw), 1), max(int(ph), 1)), Image.BILINEAR)
        if flip:
            sp = sp.transpose(Image.FLIP_LEFT_RIGHT)
        if bright != 1.0:
            a = sp.split()[3]
            sp = Image.eval(sp.convert("RGB"), lambda v: int(min(255, v * bright))).convert("RGBA")
            sp.putalpha(a)
        im.paste(sp, (int(bx[0] - pw / 2), int(by[0] - ph)), sp)
        return bx[0], by[0] - ph / 2, bz[0], ph

    # ----- pencahayaan
    def lighting(s, im, cam, e, lights, t, darkness=None):
        dark = e["dark"] if darkness is None else darkness
        if dark <= 0.01:
            return im
        a = np.asarray(im, np.float32)
        w4, h4 = s.W // 4, s.H // 4
        mask = np.zeros((h4, w4), np.float32)
        glow = np.zeros((h4, w4), np.float32)
        for (pos, r) in lights:
            x, y, z = cam.project([pos])
            if z[0] < NEAR:
                continue
            fl = 1.0 + 0.10 * math.sin(t * 17 + pos[0]) + 0.06 * math.sin(t * 29.3) + 0.04 * math.sin(t * 7.1)
            rad = max(r * cam.f / z[0] / 4 * fl, 6)
            dx = (s._xx - x[0]) / 4
            dy = (s._yy - y[0]) / 4 * 0.9
            dist = np.sqrt(dx * dx + dy * dy) / rad
            mask = np.maximum(mask, np.clip(1 - dist, 0, 1) ** 1.3)
            glow = np.maximum(glow, np.clip(1 - dist * 1.6, 0, 1) ** 2)
        mask = np.asarray(Image.fromarray(mask).resize((s.W, s.H), Image.BILINEAR))[..., None]
        glow = np.asarray(Image.fromarray(glow).resize((s.W, s.H), Image.BILINEAR))[..., None]
        tint = np.array(e["tint"], np.float32)
        base = a * (tint / 255.0 * 1.6)[None, None, :]
        lit = a * (1 - 0.15 * dark) + glow * np.array(e["glow"], np.float32) * 0.22
        k = (1 - dark) + dark * mask
        out = base * (1 - k) + lit * k
        # vinyet
        vy = 1 - 0.28 * dark * (((s._yy / s.H - 0.5) ** 2 + (s._xx / s.W - 0.5) ** 2) * 2.2)
        vy = np.asarray(Image.fromarray(vy.astype(np.float32)).resize((s.W, s.H), Image.BILINEAR))[..., None]
        return Image.fromarray(np.clip(out * vy, 0, 255).astype(np.uint8))
