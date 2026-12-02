#!/usr/bin/env python3
"""Aset 2D (PNG transparan) digambar dengan Pillow. Ingin gambar sendiri?
Taruh PNG bernama sama di folder assets/ (mis. assets/nenek_talk.png) dan itu
otomatis dipakai menggantikan gambar bawaan. Jalankan `python3 assets.py` untuk
menyimpan semua aset bawaan ke assets/ sebagai contoh."""
import math
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
ASSET_DIR = os.path.join(HERE, "assets")
INK = (26, 26, 34, 255)
S = 3
_cache = {}


def font(size):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf",
              "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


class Pen:
    def __init__(s, w, h):
        s.w, s.h = w, h
        s.im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        s.d = ImageDraw.Draw(s.im)

    def b(s, box):
        return [v * S for v in box]

    def ell(s, box, fill=None, ow=0):
        s.d.ellipse(s.b(box), fill=fill, outline=INK if ow else None, width=int(ow * S))

    def rect(s, box, fill=None, ow=3, r=0):
        s.d.rounded_rectangle(s.b(box), radius=r * S, fill=fill, outline=INK if ow else None, width=int(ow * S))

    def poly(s, pts, fill=None, ow=3):
        s.d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=INK if ow else None)
        if ow:
            s.d.line([(x * S, y * S) for x, y in pts + [pts[0]]], fill=INK, width=int(ow * S))

    def line(s, pts, w=4, fill=INK):
        s.d.line([(x * S, y * S) for x, y in pts], fill=fill, width=int(w * S), joint="curve")

    def arc(s, box, a0, a1, w=4, fill=INK):
        s.d.arc(s.b(box), a0, a1, fill=fill, width=int(w * S))

    def text(s, xy, t, size, fill=INK):
        f = font(int(size * S))
        s.d.text((xy[0] * S, xy[1] * S), t, font=f, fill=fill, anchor="mm")

    def done(s):
        return s.im.resize((s.w, s.h), Image.LANCZOS)


# ---------------------------------------------------------------- karakter
def char(kind, expr):
    sit = kind == "rakasit"
    if sit:
        kind = "raka"
    w, h = 300, (540 if sit else 600)
    p = Pen(w, h)
    cx = w // 2
    if kind == "nenek":
        skin, hair, cloth, sarung = (250, 250, 248, 255), (235, 235, 238, 255), (150, 50, 60, 255), (110, 80, 140, 255)
    else:
        skin, hair, cloth, sarung = (250, 250, 248, 255), (30, 28, 40, 255), (210, 70, 60, 255), (60, 90, 150, 255)
    # kaki
    if sit:
        p.ell([cx - 118, 440, cx + 118, 530], sarung, 5)
        for dx in (-92, 92):
            p.ell([cx + dx - 26, 495, cx + dx + 26, 532], skin, 4)
    else:
        for dx in (-34, 34):
            p.line([(cx + dx, 440), (cx + dx, 575)], 8)
            p.ell([cx + dx - 24, 565, cx + dx + 24, 592], INK)
    # badan
    p.rect([cx - 88, 300, cx + 88, 465], cloth, 5, 62)
    if kind == "nenek":
        p.rect([cx - 90, 395, cx + 90, 500], sarung, 5, 40)
    else:
        p.rect([cx - 88, 410, cx + 88, 470], sarung, 5, 30)
    for sx in (-1, 1):
        p.line([(cx + sx * 86, 330), (cx + sx * 118, 420)], 8)
        p.ell([cx + sx * 118 - 14, 412, cx + sx * 118 + 14, 440], skin, 4)
    # kepala
    if kind == "nenek":
        p.ell([cx - 38, 8, cx + 38, 84], hair, 5)  # sanggul
    p.ell([cx - 122, 40, cx + 122, 304], skin, 6)
    if kind == "nenek":
        p.d.pieslice([(cx - 122) * S, 36 * S, (cx + 122) * S, 300 * S], 195, 345, fill=hair)
        p.arc([cx - 122, 40, cx + 122, 304], 195, 345, 6)
    else:
        p.d.pieslice([(cx - 124) * S, 32 * S, (cx + 124) * S, 300 * S], 180, 360, fill=hair)
        p.arc([cx - 124, 36, cx + 124, 300], 180, 360, 6)
    # pipi
    for sx in (-1, 1):
        p.ell([cx + sx * 80 - 20, 215, cx + sx * 80 + 20, 238], (255, 190, 190, 150))
    ey = 190
    for sx in (-1, 1):
        x = cx + sx * 48
        if expr == "smile":
            p.arc([x - 20, ey - 14, x + 20, ey + 16], 200, 340, 6)
        elif expr == "surprised":
            p.ell([x - 17, ey - 22, x + 17, ey + 22], (255, 255, 255, 255), 5)
            p.ell([x - 6, ey - 8, x + 6, ey + 8], INK)
        elif expr == "scared":
            p.ell([x - 15, ey - 20, x + 15, ey + 20], (255, 255, 255, 255), 5)
            p.ell([x - 4 * sx, ey - 5, x + 5 - 4 * sx, ey + 6], INK)
        elif expr == "bisul":
            p.line([(x - 20, ey), (x + 20, ey)], 6)
        elif expr == "annoyed":
            p.line([(x - 20, ey), (x + 20, ey)], 6)
            p.line([(x - 22 * sx * -1, ey - 28 + (10 if sx > 0 else 0)), (x + 22 * sx * -1, ey - 18 - (10 if sx > 0 else 0))], 6)
        else:
            p.ell([x - 11, ey - 14, x + 11, ey + 14], INK)
    my = 250
    if expr == "talk":
        p.ell([cx - 24, my - 16, cx + 24, my + 26], (140, 40, 50, 255), 4)
    elif expr == "smile":
        p.arc([cx - 42, my - 34, cx + 42, my + 20], 20, 160, 6)
    elif expr == "surprised":
        p.ell([cx - 15, my - 8, cx + 15, my + 26], (140, 40, 50, 255), 4)
    elif expr == "scared":
        p.line([(cx - 30, my + 10), (cx - 15, my), (cx, my + 10), (cx + 15, my), (cx + 30, my + 10)], 5)
        p.ell([cx + 92, 110, cx + 110, 146], (150, 210, 255, 255), 3)
    elif expr == "bisul":
        p.arc([cx - 30, my - 2, cx + 30, my + 40], 200, 340, 6)
        p.ell([cx + 62, 212, cx + 100, 250], (225, 80, 70, 255), 4)
        p.ell([cx + 73, 223, cx + 89, 239], (255, 225, 140, 255))
        p.ell([cx - 112, 112, cx - 94, 148], (150, 210, 255, 255), 3)
    elif expr == "annoyed":
        p.line([(cx - 28, my + 8), (cx + 28, my - 4)], 6)
    else:
        p.line([(cx - 20, my), (cx + 20, my)], 6)
    return p.done()


# ---------------------------------------------------------------- properti
def pelita():
    p = Pen(120, 200)
    p.poly([(36, 188), (84, 188), (74, 150), (46, 150)], (110, 70, 40, 255), 4)
    p.ell([34, 120, 86, 160], (120, 80, 45, 255), 4)
    p.rect([40, 30, 80, 125], (255, 240, 190, 120), 4, 18)
    p.poly([(60, 40), (74, 88), (60, 118), (46, 88)], (255, 150, 40, 255), 3)
    p.poly([(60, 66), (68, 96), (60, 112), (52, 96)], (255, 235, 120, 255), 0)
    return p.done()


def lampu_led():
    p = Pen(120, 200)
    p.rect([46, 150, 74, 192], (80, 80, 90, 255), 4, 6)
    p.rect([52, 110, 68, 154], (120, 120, 130, 255), 4)
    p.ell([24, 20, 96, 112], (255, 250, 200, 255), 5)
    p.arc([40, 40, 80, 90], 200, 340, 5, (200, 160, 60, 255))
    return p.done()


def meja():
    p = Pen(400, 200)
    p.rect([10, 20, 390, 70], (140, 90, 50, 255), 5, 8)
    for x in (40, 330):
        p.rect([x, 66, x + 30, 190], (110, 70, 38, 255), 5)
    return p.done()


def dipan():
    p = Pen(520, 300)
    p.rect([10, 120, 510, 190], (150, 100, 60, 255), 5, 8)
    p.rect([30, 90, 490, 130], (200, 80, 80, 255), 5, 14)
    p.rect([30, 90, 150, 125], (240, 230, 210, 255), 4, 12)
    for x in (30, 440):
        p.rect([x, 186, x + 50, 290], (110, 70, 38, 255), 5)
    return p.done()


def gunting_kuku():
    p = Pen(240, 150)
    p.rect([20, 70, 200, 112], (190, 195, 205, 255), 5, 14)
    p.poly([(30, 70), (206, 52), (212, 70), (36, 80)], (150, 155, 168, 255), 5)
    p.ell([196, 78, 222, 104], (230, 230, 235, 255), 4)
    p.line([(60, 90), (170, 90)], 3, (120, 125, 140, 255))
    return p.done()


def pisau():
    p = Pen(500, 140)
    p.poly([(150, 30), (480, 62), (150, 100)], (225, 230, 238, 255), 5)
    p.line([(170, 62), (450, 64)], 3, (160, 165, 180, 255))
    p.rect([14, 40, 160, 92], (120, 72, 38, 255), 5, 18)
    p.rect([150, 36, 168, 96], (170, 170, 180, 255), 4)
    return p.done()


def tangan():
    p = Pen(400, 520)
    skin = (240, 190, 150, 255)
    p.rect([90, 270, 320, 500], skin, 6, 70)
    for i, (x, top) in enumerate([(100, 120), (162, 70), (224, 100), (284, 150)]):
        p.rect([x, top, x + 50, 320], skin, 6, 25)
        p.rect([x + 8, top + 6, x + 42, top + 46], (255, 225, 215, 255), 4, 14)
    p.rect([30, 270, 100, 400], skin, 6, 34)
    p.rect([34, 290, 70, 322], (255, 225, 215, 255), 4, 12)
    return p.done()


def plester():
    p = Pen(300, 110)
    p.rect([10, 20, 290, 90], (235, 200, 160, 255), 5, 30)
    p.rect([110, 20, 190, 90], (250, 230, 200, 255), 4)
    for x in (130, 150, 170):
        p.ell([x - 3, 50, x + 3, 60], (200, 150, 110, 255))
    return p.done().rotate(28, expand=True, resample=Image.BICUBIC)


def kuku():
    p = Pen(120, 80)
    p.arc([14, -20, 106, 62], 25, 155, 20, INK)
    p.arc([18, -16, 102, 58], 28, 152, 11, (255, 240, 225, 255))
    return p.done()


def rumah():
    p = Pen(520, 350)
    p.rect([50, 150, 470, 345], (222, 200, 165, 255), 5)
    for x in range(70, 470, 40):
        p.line([(x, 152), (x, 343)], 2, (170, 140, 105, 255))
    p.poly([(10, 165), (260, 10), (510, 165)], (150, 70, 45, 255), 5)
    p.rect([215, 225, 305, 345], (90, 56, 34, 255), 5)
    p.rect([90, 200, 170, 270], (255, 215, 110, 255), 5)
    p.line([(130, 200), (130, 270)], 3)
    p.rect([350, 200, 430, 270], (255, 215, 110, 255), 5)
    p.line([(390, 200), (390, 270)], 3)
    return p.done()


def pohon():
    p = Pen(260, 460)
    p.rect([112, 200, 150, 455], (92, 56, 30, 255), 5)
    for box, c in [((10, 40, 170, 230), (50, 100, 60)), ((90, 10, 250, 200), (60, 112, 62)), ((50, 0, 210, 150), (72, 126, 70))]:
        p.ell(list(box), c + (255,), 5)
    return p.done()


def pagar():
    p = Pen(44, 170)
    p.rect([8, 6, 34, 166], (190, 160, 95, 255), 4, 8)
    p.line([(8, 60), (34, 60)], 3)
    p.line([(8, 118), (34, 118)], 3)
    return p.done()


def badge(kind):
    p = Pen(200, 200)
    if kind == "silang":
        p.ell([10, 10, 190, 190], (255, 255, 255, 255), 8)
        p.line([(52, 52), (148, 148)], 22, (220, 40, 40, 255))
        p.line([(148, 52), (52, 148)], 22, (220, 40, 40, 255))
    elif kind == "centang":
        p.ell([10, 10, 190, 190], (255, 255, 255, 255), 8)
        p.line([(48, 104), (86, 142), (152, 62)], 22, (40, 170, 80, 255))
    else:
        col = (255, 200, 50, 255) if kind == "seru" else (130, 200, 255, 255)
        p.ell([10, 10, 190, 190], col, 8)
        p.text((100, 104), "!" if kind == "seru" else "?", 130)
    return p.done()


def sapu():
    p = Pen(170, 520)
    p.rect([72, 4, 98, 350], (150, 100, 55, 255), 5, 10)
    p.poly([(66, 340), (104, 340), (156, 508), (14, 508)], (214, 180, 96, 255), 5)
    for x in range(26, 150, 13):
        p.line([(85 + (x - 85) * 0.25, 350), (x, 504)], 2, (150, 115, 55, 255))
    p.rect([60, 330, 110, 356], (110, 70, 40, 255), 4, 6)
    return p.done()


def koin():
    p = Pen(100, 100)
    p.ell([8, 8, 92, 92], (255, 205, 60, 255), 5)
    p.ell([22, 22, 78, 78], (245, 175, 30, 255), 3)
    p.arc([20, 20, 60, 60], 200, 270, 5, (255, 245, 190, 255))
    return p.done()


def pintu(state):
    p = Pen(300, 520)
    p.rect([8, 8, 292, 516], (88, 54, 32, 255), 6)
    p.rect([28, 28, 272, 516], (24, 30, 56, 255), 0)
    if state == "closed":
        pts = [(28, 28), (272, 28), (272, 516), (28, 516)]
    elif state == "half":
        pts = [(28, 28), (196, 52), (196, 492), (28, 516)]
    else:
        pts = [(28, 28), (118, 74), (118, 470), (28, 516)]
    p.poly(pts, (150, 100, 58, 255), 5)
    x0, x1 = pts[0][0], pts[1][0]
    for k in range(1, 4):
        xx = x0 + (x1 - x0) * k / 4
        p.line([(xx, pts[0][1] + (pts[1][1] - pts[0][1]) * k / 4), (xx, pts[3][1] + (pts[2][1] - pts[3][1]) * k / 4)], 3, (110, 70, 40, 255))
    hx = x0 + (x1 - x0) * 0.85
    hy = 272 + (pts[1][1] - 28) * 0.8 * 0.85
    p.ell([hx - 11, hy - 11, hx + 11, hy + 11], (240, 200, 90, 255), 4)
    return p.done()


def piring(state):
    p = Pen(220, 150)
    p.ell([8, 70, 212, 140], (245, 245, 250, 255), 5)
    p.ell([34, 84, 186, 128], (225, 230, 245, 255), 3)
    if state in ("full", "tilt"):
        p.ell([62, 40, 158, 112], (255, 255, 255, 255), 5)
        for x, y in ((84, 62), (104, 52), (126, 66), (96, 82), (118, 84)):
            p.ell([x - 4, y - 3, x + 4, y + 3], (235, 232, 215, 255))
        p.ell([112, 78, 172, 112], (160, 96, 50, 255), 4)
        p.ell([40, 86, 88, 114], (80, 160, 70, 255), 4)
    im = p.done()
    if state == "tilt":
        q = Pen(220, 150)
        q.im.paste(im.resize((220 * S, 150 * S), Image.LANCZOS), (0, 0))
        im = q.im.resize((220, 150), Image.LANCZOS).rotate(38, expand=True, resample=Image.BICUBIC)
        d = ImageDraw.Draw(im)
        for x, y in ((24, 30), (50, 14), (16, 64), (70, 8), (36, 48)):
            d.ellipse([x, y, x + 8, y + 6], fill=(245, 242, 225, 255), outline=INK)
    return im


def nasi():
    p = Pen(180, 110)
    p.ell([10, 50, 170, 104], (255, 255, 255, 255), 5)
    p.ell([32, 16, 148, 90], (255, 255, 255, 255), 5)
    for x, y in ((60, 44), (90, 30), (112, 52), (78, 66), (46, 78), (130, 84), (150, 70)):
        p.ell([x - 5, y - 3, x + 5, y + 3], (225, 222, 205, 255), 2)
    return p.done()


def bantal():
    p = Pen(400, 200)
    p.rect([10, 34, 390, 172], (200, 225, 250, 255), 6, 52)
    for x in (70, 130, 190, 250, 310):
        p.line([(x, 52), (x - 24, 154)], 5, (225, 240, 255, 255))
    for i in range(14):
        x = 40 + i * 24
        p.line([(x, 46), (x + 10, 46)], 3, (110, 150, 200, 255))
        p.line([(x, 160), (x + 10, 160)], 3, (110, 150, 200, 255))
    p.ell([188, 90, 212, 114], (120, 160, 210, 255), 3)
    return p.done()


def pelangi():
    p = Pen(700, 380)
    cols = [(235, 70, 70), (250, 140, 50), (250, 215, 60), (90, 190, 90), (70, 150, 230), (110, 90, 200)]
    for i, c in enumerate(cols):
        r = 330 - i * 26
        p.arc([350 - r, 350 - r, 350 + r, 350 + r], 180, 360, 28, c + (255,))
    return p.done()


def awan():
    p = Pen(300, 170)
    for b in ([20, 70, 130, 150], [80, 20, 200, 140], [150, 60, 280, 150], [50, 90, 250, 155]):
        p.ell(b, (255, 255, 255, 255), 4)
    return p.done()


def tetes():
    p = Pen(100, 140)
    p.poly([(50, 8), (88, 80), (50, 132), (12, 80)], (90, 170, 240, 255), 4)
    p.ell([12, 52, 88, 130], (90, 170, 240, 255), 4)
    p.ell([28, 78, 40, 96], (200, 230, 255, 255), 0)
    return p.done()


def kuman():
    p = Pen(160, 160)
    for k in range(10):
        a = k * 2 * math.pi / 10
        x, y = 80 + 52 * math.cos(a), 80 + 52 * math.sin(a)
        p.line([(80 + 34 * math.cos(a), 80 + 34 * math.sin(a)), (x, y)], 6)
        p.ell([x - 8, y - 8, x + 8, y + 8], (95, 170, 70, 255), 4)
    p.ell([26, 26, 134, 134], (125, 205, 95, 255), 5)
    for dx in (-24, 24):
        p.ell([80 + dx - 14, 58, 80 + dx + 14, 90], (255, 255, 255, 255), 4)
        p.ell([80 + dx - 5 * (1 if dx < 0 else -1) - 5, 68, 80 + dx - 5 * (1 if dx < 0 else -1) + 5, 82], INK)
    p.line([(48, 52), (68, 60)], 5)
    p.line([(112, 52), (92, 60)], 5)
    p.line([(56, 108), (68, 98), (80, 108), (92, 98), (104, 108)], 5)
    return p.done()


BUILD = {
    "pelangi": pelangi, "pelangi_neutral": pelangi, "awan": awan, "awan_neutral": awan, "tetes": tetes, "tetes_neutral": tetes, "bantal": bantal, "bantal_neutral": bantal, "kuman": kuman, "kuman_neutral": kuman,
    "pelita": pelita, "lampu_led": lampu_led, "meja": meja, "dipan": dipan,
    "gunting_kuku": gunting_kuku, "pisau": pisau, "tangan": tangan, "plester": plester,
    "kuku": kuku, "rumah": rumah, "pohon": pohon, "pagar": pagar,
    "sapu": sapu, "koin": koin, "sapu_neutral": sapu, "koin_neutral": koin,
    "pintu_neutral": lambda: pintu("closed"), "pintu_talk": lambda: pintu("closed"),
    "pintu_smile": lambda: pintu("closed"), "pintu_annoyed": lambda: pintu("closed"),
    "pintu_surprised": lambda: pintu("half"), "pintu_scared": lambda: pintu("open"),
    "piring": lambda: piring("full"), "piring_neutral": lambda: piring("full"), "piring_talk": lambda: piring("full"),
    "piring_smile": lambda: piring("full"), "piring_annoyed": lambda: piring("full"),
    "piring_surprised": lambda: piring("tilt"), "piring_scared": lambda: piring("empty"),
    "nasi": nasi, "nasi_neutral": nasi,
    "silang": lambda: badge("silang"), "centang": lambda: badge("centang"),
    "seru": lambda: badge("seru"), "tanya": lambda: badge("tanya"),
}
for _k in ("nenek", "raka", "rakasit"):
    for _e in ("neutral", "talk", "smile", "annoyed", "surprised", "scared", "bisul"):
        BUILD[f"{_k}_{_e}"] = (lambda k=_k, e=_e: char(k, e))


def load(name):
    """PNG di assets/ didahulukan; kalau tidak ada, pakai gambar bawaan."""
    if name not in _cache:
        path = os.path.join(ASSET_DIR, name + ".png")
        if os.path.exists(path):
            _cache[name] = Image.open(path).convert("RGBA")
        else:
            _cache[name] = BUILD[name]().convert("RGBA")
    return _cache[name]


if __name__ == "__main__":
    os.makedirs(ASSET_DIR, exist_ok=True)
    for n, fn in BUILD.items():
        fn().save(os.path.join(ASSET_DIR, n + ".png"))
    print("OK:", len(BUILD), "aset ->", ASSET_DIR)
