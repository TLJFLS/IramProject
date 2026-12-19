#!/usr/bin/env python3
"""Mr. Gustave v2 : mini-spectacle TikTok (9:16, 30–45 s) à partir d'un épisode JSON « scènes ».

Chaque scène = un décor dessiné (Chine, port, forêt de nuit, labo, classe, éclat BD…), Gustave qui entre /
saute / tremble, des objets et autocollants qui surgissent calés sur les mots de la voix, zooms « punch »,
transitions rapides, bruitages synthétisés (whoosh, pop, ding, boing, tampon…), sous-titres CapCut.
Gratuit : voix edge-tts, tout le reste est dessiné et synthétisé localement.

Usage : python3 gustave2.py videos/gustave/kiwi.json --out-dir videos/gustave
"""
import argparse, asyncio, json, math, os, random, re, subprocess, sys, tempfile, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gustave as G  # personnage, classe, sous-titres, voix
R = G.R

W, H, FPS, SR = 1080, 1920, 30, 24000
G.SUB_Y = 1080
rnd = random.Random(11)

# ---------- décors (dessinés une fois par scène) ----------

def grad(top, bot, h0=0, h1=H, im=None):
    im = im or Image.new("RGBA", (W, H), (0, 0, 0, 255))
    d = ImageDraw.Draw(im)
    for y in range(h0, h1):
        f = (y - h0) / max(1, h1 - h0)
        d.line([(0, y), (W, y)], fill=tuple(int(a + (b - a) * f) for a, b in zip(top, bot)) + (255,))
    return im


def ridge(d, base, amp, col, seed, step=30):
    r = random.Random(seed)
    pts, y = [], base
    for x in range(-step, W + 2 * step, step):
        y = base - amp * (0.5 + 0.5 * math.sin(x / 170 + seed)) - r.randint(0, int(amp * 0.4))
        pts.append((x, y))
    d.polygon(pts + [(W + 2 * step, H), (-step, H)], fill=col)


def bg_burst(c1=(255, 214, 60), c2=(255, 150, 40), **_):
    c1, c2 = tuple(c1), tuple(c2)
    im = Image.new("RGBA", (W, H), c2 + (255,))
    d = ImageDraw.Draw(im)
    cx, cy = W / 2, 700
    for k in range(24):
        a0, a1 = 2 * math.pi * k / 24, 2 * math.pi * (k + 0.5) / 24
        d.polygon([(cx, cy), (cx + 3000 * math.cos(a0), cy + 3000 * math.sin(a0)),
                   (cx + 3000 * math.cos(a1), cy + 3000 * math.sin(a1))], fill=c1 + (255,))
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((cx - 420, cy - 420, cx + 420, cy + 420), fill=(255, 255, 230, 160))
    im.alpha_composite(halo.filter(ImageFilter.GaussianBlur(90)))
    return im


def bg_china(**_):
    im = grad((255, 214, 170), (250, 160, 140), 0, 1100)
    d = ImageDraw.Draw(im)
    d.ellipse((620, 330, 900, 610), fill=(225, 60, 50, 255))  # soleil rouge
    for base, amp, col, s in [(900, 420, (150, 120, 150, 255), 1), (1050, 380, (110, 120, 140, 255), 2),
                              (1250, 330, (70, 110, 100, 255), 3), (1450, 260, (45, 90, 70, 255), 4)]:
        ridge(d, base, amp, col, s)
    mist = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist)
    for y in (880, 1060, 1260):
        md.rectangle((0, y, W, y + 70), fill=(255, 235, 225, 110))
    im.alpha_composite(mist.filter(ImageFilter.GaussianBlur(30)))
    d = ImageDraw.Draw(im)
    # pagode sur la crête
    px, py = 250, 1010
    for k in range(4):
        wdt = 170 - 30 * k
        y = py - 95 * k
        d.rectangle((px - wdt * 0.45, y - 70, px + wdt * 0.45, y), fill=(120, 30, 30, 255))
        d.polygon([(px - wdt * 0.85, y - 60), (px + wdt * 0.85, y - 60), (px + wdt * 0.45, y - 100),
                   (px - wdt * 0.45, y - 100)], fill=(40, 30, 35, 255))
        d.polygon([(px - wdt * 0.85, y - 60), (px - wdt * 0.95, y - 78), (px - wdt * 0.7, y - 66)], fill=(40, 30, 35, 255))
        d.polygon([(px + wdt * 0.85, y - 60), (px + wdt * 0.95, y - 78), (px + wdt * 0.7, y - 66)], fill=(40, 30, 35, 255))
    d.line([(px, py - 380), (px, py - 440)], fill=(40, 30, 35, 255), width=8)
    # bambous au premier plan
    for bx in (40, 110, 960, 1030):
        for seg in range(0, 1920, 150):
            d.rounded_rectangle((bx - 16, seg, bx + 16, seg + 140), 10, fill=(90, 160, 70, 255))
            d.rectangle((bx - 19, seg + 138, bx + 19, seg + 150), fill=(60, 120, 50, 255))
        for k in range(4):
            ly = 300 + k * 420 + (bx % 70)
            sgn = 1 if bx < 540 else -1
            d.polygon([(bx, ly), (bx + sgn * 150, ly + 30), (bx + sgn * 40, ly + 50)], fill=(70, 150, 60, 255))
    return im


def bg_port(**_):
    im = grad((140, 205, 255), (215, 240, 255), 0, 1000)
    im = grad((40, 120, 190), (20, 70, 130), 1000, H, im)
    d = ImageDraw.Draw(im)
    for cx, cy, s in [(220, 260, 1.0), (820, 380, 0.8)]:  # nuages
        for dx, dy, r in [(-60, 0, 60), (0, -30, 80), (70, 0, 65), (0, 20, 60)]:
            d.ellipse((cx + dx * s - r * s, cy + dy * s - r * s, cx + dx * s + r * s, cy + dy * s + r * s), fill=(255, 255, 255, 255))
    for y in range(1030, H, 70):  # vagues
        for x in range(-40, W, 120):
            d.arc((x + (y % 140) / 2, y, x + 110 + (y % 140) / 2, y + 40), 200, 340, fill=(160, 210, 255, 255), width=5)
    # cargo
    d.polygon([(90, 900), (1000, 900), (940, 1060), (150, 1060)], fill=(200, 50, 50, 255))
    d.rectangle((90, 900, 1000, 925), fill=(250, 250, 250, 255))
    d.rectangle((700, 700, 900, 900), fill=(240, 240, 240, 255))
    for wx in (725, 790, 855):
        d.rectangle((wx, 730, wx + 40, 770), fill=(120, 190, 240, 255))
    d.rectangle((780, 610, 830, 700), fill=(40, 40, 50, 255))
    for k, col in enumerate([(240, 170, 40), (60, 150, 90), (60, 110, 200), (230, 110, 50)]):
        x = 150 + k * 135
        d.rectangle((x, 770, x + 125, 900), fill=col + (255,))
        for gx in range(x + 12, x + 125, 22):
            d.line([(gx, 780), (gx, 890)], fill=tuple(int(c * 0.75) for c in col) + (255,), width=4)
    return im


def bg_night(**_):
    im = grad((15, 25, 60), (40, 60, 110), 0, 1300)
    d = ImageDraw.Draw(im)
    r = random.Random(5)
    for _ in range(90):
        x, y, s = r.randint(0, W), r.randint(0, 1000), r.choice([2, 3, 4])
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 230, 255))
    d.ellipse((760, 200, 940, 380), fill=(255, 245, 200, 255))
    d.ellipse((800, 190, 980, 370), fill=(15, 25, 60, 255))
    ridge(d, 1250, 160, (25, 50, 45, 255), 7)
    d.rectangle((0, 1380, W, H), fill=(35, 70, 45, 255))
    for fx in (60, 300, 820, 1010):  # fougères
        for k in range(9):
            a = math.radians(200 + k * 17)
            d.line([(fx, 1420), (fx + 230 * math.cos(a), 1420 + 230 * math.sin(a))], fill=(50, 120, 70, 255), width=14)
    return im


def bg_lab(**_):
    im = grad((210, 245, 240), (170, 220, 230), 0, 1500)
    d = ImageDraw.Draw(im)
    for x in range(0, W, 90):
        d.line([(x, 0), (x, 1500)], fill=(190, 230, 228, 255), width=3)
    for y in range(0, 1500, 90):
        d.line([(0, y), (W, y)], fill=(190, 230, 228, 255), width=3)
    d.rectangle((0, 1500, W, H), fill=(70, 80, 100, 255))
    d.rectangle((0, 1480, W, 1510), fill=(240, 240, 245, 255))
    for fx, col in ((80, (120, 220, 120)), (190, (250, 150, 60)), (950, (150, 120, 240))):  # fioles
        d.rectangle((fx - 18, 1330, fx + 18, 1400), fill=(230, 240, 245, 255))
        d.ellipse((fx - 55, 1380, fx + 55, 1490), fill=col + (255,))
        d.ellipse((fx - 30, 1400, fx - 5, 1425), fill=(255, 255, 255, 200))
    return im


def bg_classroom(title="", **_):
    im = G.classroom(title)
    G.clock_hands(im, 3.0)
    return im


def _emoji_on(im, e, x, y, size, rot=0):
    sp = R.emoji_img(e, size)
    if sp:
        if rot:
            sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
        im.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))


def bg_market(**_):
    im = grad((255, 236, 200), (245, 210, 160), 0, 1450)
    d = ImageDraw.Draw(im)
    for k in range(0, W, 120):  # store rayé
        d.rectangle((k, 230, k + 60, 420), fill=(230, 60, 60, 255))
        d.rectangle((k + 60, 230, k + 120, 420), fill=(255, 250, 240, 255))
    for k in range(0, W, 60):
        d.pieslice((k, 390, k + 60, 450), 0, 180, fill=(230, 60, 60, 255) if (k // 60) % 2 == 0 else (255, 250, 240, 255))
    d.rectangle((0, 1250, W, H), fill=(150, 95, 55, 255))  # étal en bois
    for y in (1290, 1370, 1450):
        d.line([(0, y), (W, y)], fill=(120, 75, 40, 255), width=5)
    r = random.Random(4)
    for row, (y, fruits) in enumerate([(1235, "🍎🍊🍋🍐🍇🍓🍌🍑🍉🍍"), (1180, "🍓🍒🍎🍊🍋🍐🍇🍌🍑🥭")]):
        x = -20 + row * 40
        while x < W + 60:
            _emoji_on(im, r.choice(list(fruits)), x, y, 110, r.randint(-25, 25))
            x += 80
    return im


def bg_underwater(**_):
    im = grad((40, 170, 210), (5, 40, 100), 0, H)
    rays = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rays)
    for k in range(6):
        x = 80 + k * 190
        rd.polygon([(x, 0), (x + 90, 0), (x + 260, 1500), (x + 120, 1500)], fill=(255, 255, 255, 40))
    im.alpha_composite(rays.filter(ImageFilter.GaussianBlur(25)))
    d = ImageDraw.Draw(im)
    ridge(d, 1500, 90, (215, 190, 130, 255), 9)
    for sx in (70, 170, 930, 1010):  # algues
        pts = [(sx + 25 * math.sin(y / 60), y) for y in range(1600, 900, -20)]
        d.line(pts, fill=(40, 150, 90, 255), width=26)
    r = random.Random(8)
    for _ in range(40):
        x, y, s = r.randint(0, W), r.randint(0, 1500), r.randint(6, 22)
        d.ellipse((x - s, y - s, x + s, y + s), outline=(200, 240, 255, 255), width=3)
    return im


def bg_body(**_):
    im = grad((255, 150, 160), (190, 40, 70), 0, H)
    blobs = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    bd = ImageDraw.Draw(blobs)
    r = random.Random(12)
    for _ in range(26):  # globules
        x, y, s = r.randint(-50, W + 50), r.randint(0, H), r.randint(50, 120)
        bd.ellipse((x - s, y - s * 0.7, x + s, y + s * 0.7), fill=(230, 50, 70, 200))
        bd.ellipse((x - s * 0.5, y - s * 0.3, x + s * 0.5, y + s * 0.3), fill=(200, 30, 55, 220))
    im.alpha_composite(blobs.filter(ImageFilter.GaussianBlur(3)))
    return im


def bg_desert(**_):
    im = grad((120, 190, 255), (255, 225, 170), 0, 1200)
    d = ImageDraw.Draw(im)
    d.ellipse((780, 220, 960, 400), fill=(255, 240, 150, 255))
    for px, pw, col in [(330, 520, (225, 185, 110)), (760, 360, (205, 160, 90)), (120, 240, (215, 175, 100))]:
        d.polygon([(px - pw / 2, 1180), (px + pw / 2, 1180), (px, 1180 - pw * 0.65)], fill=col + (255,))
        d.polygon([(px, 1180 - pw * 0.65), (px + pw / 2, 1180), (px + pw * 0.12, 1180)], fill=tuple(int(c * 0.8) for c in col) + (255,))
    ridge(d, 1300, 120, (240, 200, 130, 255), 5)
    d.rectangle((0, 1420, W, H), fill=(230, 185, 115, 255))
    ridge(d, 1500, 90, (215, 165, 100, 255), 6)
    return im


def bg_space(**_):
    im = grad((5, 5, 25), (35, 15, 70), 0, H)
    neb = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    nd = ImageDraw.Draw(neb)
    nd.ellipse((-200, 300, 700, 1100), fill=(160, 60, 200, 70))
    nd.ellipse((500, 900, 1300, 1600), fill=(40, 120, 220, 60))
    im.alpha_composite(neb.filter(ImageFilter.GaussianBlur(120)))
    d = ImageDraw.Draw(im)
    r = random.Random(6)
    for _ in range(220):
        x, y, s = r.randint(0, W), r.randint(0, H), r.choice([1, 2, 2, 3, 4])
        d.ellipse((x - s, y - s, x + s, y + s), fill=(255, 255, 240, 255))
    d.ellipse((760, 1150, 1000, 1390), fill=(230, 170, 90, 255))  # planète à anneaux
    d.arc((680, 1230, 1080, 1310), 160, 380, fill=(250, 220, 160, 255), width=12)
    return im


def bg_jungle(**_):
    im = grad((150, 215, 120), (40, 110, 50), 0, H)
    d = ImageDraw.Draw(im)
    for tx in (60, 300, 820, 1010):  # troncs
        d.rectangle((tx - 34, 0, tx + 34, 1450), fill=(95, 65, 40, 255))
    r = random.Random(11)
    for _ in range(26):  # feuillage
        x, y, s = r.randint(-40, W + 40), r.randint(-60, 320), r.randint(90, 170)
        d.ellipse((x - s, y - s, x + s, y + s), fill=(r.randint(30, 60), r.randint(120, 160), r.randint(40, 70), 255))
    ridge(d, 1420, 60, (120, 80, 45, 255), 5)
    for _ in range(30):  # feuilles au sol
        x, y = r.randint(0, W), r.randint(1440, 1900)
        d.ellipse((x - 40, y - 16, x + 40, y + 16), fill=(r.randint(60, 120), r.randint(130, 170), 50, 255))
    return im


def bg_ice(**_):
    im = grad((150, 200, 245), (225, 240, 255), 0, 1200)
    d = ImageDraw.Draw(im)
    d.ellipse((800, 200, 950, 350), fill=(255, 250, 225, 255))
    for px, pw, col in [(250, 600, (205, 225, 245)), (720, 480, (185, 210, 240)), (1000, 300, (215, 232, 250))]:
        d.polygon([(px - pw / 2, 1200), (px + pw / 2, 1200), (px, 1200 - pw * 0.8)], fill=col + (255,))
        d.polygon([(px, 1200 - pw * 0.8), (px + pw / 2, 1200), (px + pw * 0.1, 1200)], fill=tuple(int(c * 0.88) for c in col) + (255,))
        d.polygon([(px, 1200 - pw * 0.8), (px - pw * 0.12, 1200 - pw * 0.62), (px + pw * 0.12, 1200 - pw * 0.62)], fill=(255, 255, 255, 255))
    ridge(d, 1300, 110, (235, 245, 255, 255), 5)
    d.rectangle((0, 1420, W, H), fill=(245, 250, 255, 255))
    ridge(d, 1500, 80, (220, 235, 250, 255), 6)
    r = random.Random(9)
    for _ in range(90):
        x, y, sz = r.randint(0, W), r.randint(0, 1400), r.choice([3, 4, 5])
        d.ellipse((x - sz, y - sz, x + sz, y + sz), fill=(255, 255, 255, 230))
    return im


BGS = {"market": bg_market, "underwater": bg_underwater, "body": bg_body, "desert": bg_desert, "space": bg_space,
       "burst": bg_burst, "china": bg_china, "port": bg_port, "night": bg_night, "lab": bg_lab,
       "classroom": bg_classroom, "jungle": bg_jungle, "ice": bg_ice}

# ---------- éléments animés ----------

def back(x):  # ease-out avec dépassement
    x = min(1.0, max(0.0, x))
    c = 1.9
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def elastic(x):
    x = min(1.0, max(0.0, x))
    if x in (0.0, 1.0):
        return x
    return 2 ** (-10 * x) * math.sin((x * 10 - 0.75) * (2 * math.pi) / 3) + 1


def hexc(c):
    return R.hex_rgb(c) if isinstance(c, str) else tuple(c)


def paste_c(img, sp, x, y, scale=1.0, rot=0.0, alpha=1.0):
    if scale <= 0.01 or alpha <= 0.01:
        return
    if abs(scale - 1) > 1e-3:
        sp = sp.resize((max(1, int(sp.width * scale)), max(1, int(sp.height * scale))), Image.BICUBIC)
    if abs(rot) > 0.1:
        sp = sp.rotate(rot, resample=Image.BICUBIC, expand=True)
    if alpha < 1:
        a = sp.getchannel("A").point(lambda v: int(v * alpha))
        sp = sp.copy()
        sp.putalpha(a)
    img.alpha_composite(sp, (int(x - sp.width / 2), int(y - sp.height / 2)))


_cache = {}


def sticker_img(text, color="#ffd23c", fg="#1a1a24", size=74, maxw=900):
    key = (text, color, fg, size)
    if key in _cache:
        return _cache[key]
    tmp = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(tmp)
    f = R.font("bold", size)
    lines = R.wrap(d, text, f, maxw - 80)
    lw = max(R.text_len(d, l, f) for l in lines)
    lh = int(size * 1.2)
    w, h = int(lw + 80), int(lh * len(lines) + 50)
    im = Image.new("RGBA", (w + 24, h + 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((12, 20, w + 12, h + 20), 34, fill=(0, 0, 0, 90))
    d.rounded_rectangle((6, 6, w + 6, h + 6), 34, fill=hexc(color) + (255,), outline=(255, 255, 255, 255), width=8)
    y = 6 + 25
    for l in lines:
        R.draw_text(im, d, (6 + (w - R.text_len(d, l, f)) / 2, y), l, f, hexc(fg) + (255,), shadow=False)
        y += lh
    _cache[key] = im
    return im


def stamp_img(text, color="#d0222a", size=70):
    key = ("stamp", text, color, size)
    if key in _cache:
        return _cache[key]
    tmp = Image.new("RGBA", (10, 10))
    d = ImageDraw.Draw(tmp)
    f = R.font("bold", size)
    tw = R.text_len(d, text, f)
    w, h = int(tw + 70), int(size * 1.6)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = hexc(color) + (255,)
    d.rounded_rectangle((4, 4, w - 4, h - 4), 16, outline=c, width=9)
    d.text(((w - tw) / 2, (h - size * 1.15) / 2), text, font=f, fill=c)
    _cache[key] = im
    return im


def kiwibird_img(size):
    key = ("kiwibird", size)
    if key in _cache:
        return _cache[key]
    s = size / 400
    im = Image.new("RGBA", (int(560 * s), int(420 * s)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body, dark = (130, 95, 60, 255), (100, 70, 45, 255)
    d.line([(200 * s, 300 * s), (180 * s, 400 * s)], fill=(200, 170, 110, 255), width=int(14 * s))
    d.line([(280 * s, 300 * s), (300 * s, 400 * s)], fill=(200, 170, 110, 255), width=int(14 * s))
    for fx, fy in ((180, 400), (300, 400)):
        d.line([(fx * s - 30 * s, fy * s), (fx * s + 30 * s, fy * s)], fill=(200, 170, 110, 255), width=int(10 * s))
    d.ellipse((40 * s, 80 * s, 400 * s, 330 * s), fill=body)
    r = random.Random(3)
    for _ in range(140):  # plumes « poilues »
        x, y = r.uniform(70, 380), r.uniform(100, 310)
        d.line([(x * s, y * s), ((x - 12) * s, (y + 16) * s)], fill=dark, width=max(1, int(4 * s)))
    d.ellipse((320 * s, 90 * s, 440 * s, 200 * s), fill=body)
    d.ellipse((385 * s, 120 * s, 405 * s, 140 * s), fill=(20, 20, 20, 255))
    d.ellipse((391 * s, 124 * s, 397 * s, 130 * s), fill=(255, 255, 255, 255))
    d.line([(430 * s, 150 * s), (555 * s, 215 * s)], fill=(225, 200, 140, 255), width=int(12 * s))
    _cache[key] = im
    return im


def bars_draw(img, el, k):
    d = ImageDraw.Draw(img)
    items = el["items"]
    x0, y0, bw, gap, hmax = el.get("x", 230), el.get("y", 820), 230, 150, 380
    vmax = max(v for _, v, _ in items)
    f = R.font("bold", 64)
    fl = R.font("bold", 54)
    for i, (label, v, col) in enumerate(items):
        x = x0 + i * (bw + gap)
        kk = R.ease(min(1.0, max(0.0, (k - i * 0.25) / 0.8)))
        hh = hmax * v / vmax * kk
        d.rounded_rectangle((x, y0 - hh, x + bw, y0), 22, fill=hexc(col) + (255,), outline=(255, 255, 255, 255), width=6)
        val = f"{int(round(v * kk))} {el.get('unit', '')}".strip()
        R.draw_text(img, d, (x + (bw - R.text_len(d, val, f)) / 2, y0 - hh - 85), val, f, (30, 30, 40, 255), shadow=False)
        em = [ch for is_e, ch in R.runs(label) if is_e]
        txt = "".join(ch for is_e, ch in R.runs(label) if not is_e).strip()
        if em:
            e = R.emoji_img(em[0], 110)
            if e:
                img.alpha_composite(e, (int(x + (bw - e.width) / 2), int(y0 + 12)))
        R.draw_text(img, d, (x + (bw - R.text_len(d, txt, fl)) / 2, y0 + 118), txt, fl, (30, 30, 40, 255), shadow=False)


# ---------- Gustave (sprite tiré du personnage v1, toujours identique) ----------
GBOX = (300, 860, 1080, 1560)  # zone du personnage v1 (bras qui pointe compris)


def gustave_sprite(t):
    can = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    G.draw_prof(can, t)
    return can.crop(GBOX)


# ---------- son ----------

def sfx(kind):
    n = lambda s: int(s * SR)
    tt = lambda s: np.arange(n(s)) / SR
    r = np.random.default_rng(len(kind))
    if kind == "whoosh":
        t = tt(0.38)
        x = r.standard_normal(len(t))
        out, y, cut = np.zeros_like(x), 0.0, 0.05 + 0.5 * np.sin(np.pi * t / t[-1]) ** 2
        for i in range(len(x)):
            y += cut[i] * (x[i] - y)
            out[i] = y
        return 0.55 * out * np.sin(np.pi * t / t[-1]) ** 1.5
    if kind == "pop":
        t = tt(0.09)
        f = 500 + 1400 * t / t[-1]
        return 0.5 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 35)
    if kind == "ding":
        t = tt(1.0)
        return 0.32 * (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 2637 * t) + 0.25 * np.sin(2 * np.pi * 3950 * t)) * np.exp(-t * 4)
    if kind == "boing":
        t = tt(0.55)
        f = 170 + 140 * np.exp(-t * 4) * np.sin(2 * np.pi * 9 * t) + 60 * t
        return 0.45 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 4)
    if kind == "stamp":
        t = tt(0.25)
        return 0.7 * (np.sin(2 * np.pi * 70 * t) * np.exp(-t * 18) + 0.5 * r.standard_normal(len(t)) * np.exp(-t * 40))
    if kind == "scratch":
        t = tt(0.35)
        f = 900 + 700 * np.sin(2 * np.pi * 7 * t)
        return 0.3 * np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * r.random(len(t)) * np.exp(-t * 5)
    if kind == "drumroll":
        t = tt(0.9)
        hits = (np.sin(2 * np.pi * 22 * t) > 0.6).astype(float)
        return 0.35 * r.standard_normal(len(t)) * hits * (0.4 + t / t[-1]) * np.exp(-((t - 0.9) ** 2) * 0)
    if kind == "tada":
        out = np.zeros(n(1.1))
        for k, fr in enumerate((523, 659, 784, 1046)):
            t = tt(1.1 - 0.08 * k)
            seg = 0.18 * (np.sin(2 * np.pi * fr * t) + 0.3 * np.sin(4 * np.pi * fr * t)) * np.exp(-t * 2.5)
            out[n(0.08 * k):n(0.08 * k) + len(seg)] += seg
        return out
    if kind == "gasp":
        t = tt(0.4)
        f = 300 + 500 * t / t[-1]
        return 0.25 * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.sin(np.pi * t / t[-1])
    return np.zeros(1)


async def _synth(text, path, rate, pitch):
    import edge_tts
    c = edge_tts.Communicate(G.tts_text(text), G.VOICE, rate=rate, pitch=pitch, boundary="WordBoundary",
                             proxy=os.environ.get("HTTPS_PROXY") or None)
    words = []
    with open(path, "wb") as fh:
        async for ch in c.stream():
            if ch["type"] == "audio":
                fh.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, ch["text"]))
    return words


def voice_line(line, tmp, k):
    text = line["say"] if isinstance(line, dict) else line
    rate = line.get("rate", "+18%") if isinstance(line, dict) else "+18%"
    pitch = line.get("pitch", "+0Hz") if isinstance(line, dict) else "+0Hz"
    mp3 = os.path.join(tmp, f"l{k}.mp3")
    words = asyncio.run(_synth(text, mp3, rate, pitch))
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", mp3, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    a = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    nz = np.where(np.abs(a) > 0.02)[0]
    if len(nz):
        i0 = max(0, nz[0] - int(0.05 * SR))
        a = a[i0:nz[-1] + int(0.12 * SR)]
        words = [(o - i0 / SR, w) for o, w in words]
    disp = G.display_words(text)
    return text, a, G.align_words(disp, words, len(a) / SR)


# ---------- montage ----------

def build(ep, tmp):
    """Calcule le minutage de chaque scène à partir de la voix et résout les instants « at »."""
    t = 0.0
    k = 0
    scenes, audio = [], []
    G.SCRIPT.clear(); G.POINTS.clear()
    for sc in ep["scenes"]:
        s0 = t
        t += sc.get("lead", 0.12)
        words = []  # (temps absolu, mot normalisé)
        for line in sc["lines"]:
            text, a, starts = voice_line(line, tmp, k)
            k += 1
            d = len(a) / SR
            G.SCRIPT.append((t, t + d, text, starts))
            for w, st in zip(G.display_words(text), starts):
                words.append((t + st, G._norm(w), G._norm(re.split("[’']", w)[-1])))
            audio.append((t, a))
            t += d + sc.get("gap", 0.08)
        t += sc.get("pad", 0.25)

        def at(v, _w=words, _s0=s0):
            if isinstance(v, (int, float)):
                return _s0 + v
            target = G._norm(v.split("+")[0])
            off = float(v.split("+")[1]) if "+" in v else 0.0
            for tw, w, w2 in _w:  # w2 : sans l'élision (« l'iPhone » -> « iphone »)
                if any(x.startswith(target) or (target.startswith(x) and len(x) > 2) for x in (w, w2) if x):
                    return tw + off
            print(f"  ! mot introuvable « {v} », pris au début de la scène", flush=True)
            return _s0 + off
        els = []
        for el in sc.get("elements", []):
            e = dict(el)
            e["t0"] = at(el.get("at", 0.0))
            e["t1"] = at(el["until"]) if "until" in el else None
            els.append(e)
        for p in sc.get("points", []):
            G.POINTS.append(at(p))
        sc2 = dict(sc)
        sc2.update(s0=s0, s1=t, els=els, punches=[at(p) for p in sc.get("punch", [])],
                   reacts=[at(p) for p in sc.get("react", [])],
                   sfx=[(at(a_), kind) for kind, a_ in sc.get("sfx", [])])
        scenes.append(sc2)
    return scenes, audio, t + 0.3


def render(ep, out_dir):
    tmp = tempfile.mkdtemp()
    scenes, audio, dur = build(ep, tmp)
    slug = ep["slug"]
    print(f"[{slug}] {dur:.1f}s, {len(scenes)} scènes", flush=True)
    # piste voix + enveloppe pour la bouche
    track = np.zeros(int((dur + 2) * SR), dtype=np.float32)
    for t0, a in audio:
        i = int(t0 * SR)
        track[i:i + len(a)] += a[:len(track) - i]
    hop = SR // FPS
    nfr = len(track) // hop
    rms = np.sqrt((track[:nfr * hop].reshape(nfr, hop) ** 2).mean(axis=1))
    peak = np.percentile(rms[rms > 0.01], 95) if (rms > 0.01).any() else 1.0
    G.ENVELOPE = np.convolve(np.clip(rms / peak, 0, 1), [0.25, 0.5, 0.25], mode="same")
    # bruitages
    fx = np.zeros_like(track)
    for i, sc in enumerate(scenes):
        evs = list(sc["sfx"])
        if i > 0 and sc.get("transition", "whip") != "cut":
            evs.append((sc["s0"], "whoosh"))
        for e in sc["els"]:
            if e.get("sfx"):
                evs.append((e["t0"], e["sfx"]))
        for t0, kind in evs:
            a = sfx(kind)
            j = int(max(0.0, t0) * SR)
            fx[j:j + len(a)] += a[:len(fx) - j]
    mix = track + 0.55 * fx
    mix /= max(1.0, np.abs(mix).max() / 0.95)
    apath = os.path.join(tmp, "a.wav")
    with wave.open(apath, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((mix * 32767).astype(np.int16).tobytes())

    bgs = [BGS[sc["bg"]](**sc.get("bg_args", {})) for sc in scenes]
    silent = os.path.join(tmp, "v.mp4")
    enc = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "19",
                            "-pix_fmt", "yuv420p", silent], stdin=subprocess.PIPE)
    prev_last = None
    for fi in range(int(dur * FPS)):
        t = fi / FPS
        si = max(i for i, sc in enumerate(scenes) if sc["s0"] <= t + 1e-6)
        frame = scene_frame(scenes[si], bgs[si], t, ep, fi, dur)
        sc = scenes[si]
        k = (t - sc["s0"]) / 0.28
        if si > 0 and k < 1 and prev_last is not None and sc.get("transition", "whip") != "cut":
            frame = transition(prev_last, frame, k, sc.get("transition", "whip"))
        if si + 1 < len(scenes) and t + 1 / FPS >= scenes[si + 1]["s0"]:
            prev_last = frame.copy()
        enc.stdin.write(frame.convert("RGB").tobytes())
    enc.stdin.close()
    enc.wait()
    out = os.path.join(out_dir, slug + ".mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, "-i", apath, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-shortest", out], check=True)
    with open(os.path.join(out_dir, slug + ".txt"), "w", encoding="utf-8") as fh:
        fh.write(ep.get("caption", "").strip() + "\n")
    print(f"[{slug}] prêt : {out}", flush=True)
    return out


def transition(a, b, k, kind):
    e = R.ease(k)
    if kind == "flash":
        out = b.copy()
        white = Image.new("RGBA", (W, H), (255, 255, 255, 255))
        return Image.blend(white, out, min(1.0, k * 1.3))
    # whip : l'ancienne scène file à gauche, la nouvelle arrive de droite, flou de bougé
    off = int(W * e)
    out = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    blur = lambda im: im.resize((W // 12, H), Image.BILINEAR).resize((W, H), Image.BILINEAR) if 0.1 < k < 0.9 else im
    out.alpha_composite(blur(a), (-off, 0))
    out.alpha_composite(blur(b), (W - off, 0))
    return out


def scene_frame(sc, bg, t, ep, fi, dur):
    ts = t - sc["s0"]
    img = bg.copy()
    # éléments
    for e in sc["els"]:
        if t < e["t0"] or (e["t1"] is not None and t > e["t1"] + 0.25):
            continue
        k = (t - e["t0"]) / e.get("dur", 0.45)
        out_k = (t - e["t1"]) / 0.25 if e["t1"] is not None and t > e["t1"] else 0.0
        x, y = e.get("x", 540), e.get("y", 600)
        anim = e.get("anim", "pop")
        sc_ = elastic(k) if anim == "pop" else back(k) if anim in ("fly", "drop") else 1.0
        rot = e.get("rot", 0.0)
        alpha = 1.0 - min(1.0, out_k)
        if anim == "stamp":
            sc_ = 1.0 + 1.2 * (1 - R.ease(min(1.0, k * 1.6)))
            alpha *= min(1.0, k * 3)
        if anim == "fly":
            fx_, fy_ = e.get("from", [x, H + 300])
            x, y = fx_ + (x - fx_) * back(k), fy_ + (y - fy_) * back(k)
            sc_ = 1.0
        if anim == "drop":
            y = -300 + (y + 300) * back(k)
            sc_ = 1.0
        if e.get("float"):
            y += 14 * math.sin(2.2 * t + x / 100)
            rot += 4 * math.sin(1.7 * t + y / 120)
        typ = e.get("type", "emoji")
        if typ == "emoji":
            sp = R.emoji_img(e["emoji"], e.get("size", 260))
            if sp:
                paste_c(img, sp, x, y, sc_, rot, alpha)
        elif typ == "sticker":
            paste_c(img, sticker_img(e["text"], e.get("color", "#ffd23c"), e.get("fg", "#1a1a24"), e.get("size", 74),
                                     e.get("maxw", 900)), x, y, sc_, rot, alpha)
        elif typ == "stamp":
            paste_c(img, stamp_img(e["text"], e.get("color", "#d0222a"), e.get("size", 70)), x, y, sc_, rot, alpha)
        elif typ == "kiwibird":
            bob = 8 * abs(math.sin(t * 6)) if e.get("walk") else 0
            xx = x + (e.get("walk", 0) * (t - e["t0"]))
            paste_c(img, kiwibird_img(e.get("size", 400)), xx, y - bob, sc_, 3 * math.sin(t * 6) if e.get("walk") else 0, alpha)
        elif typ == "cross":
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            kk = min(1.0, k * 2)
            hw, hh = e.get("w", 420) / 2, e.get("h", 140) / 2
            d.line([(x - hw, y - hh), (x - hw + 2 * hw * kk, y - hh + 2 * hh * kk)], fill=(220, 30, 40, 255), width=22)
            if k > 0.5:
                k2 = min(1.0, (k - 0.5) * 2)
                d.line([(x + hw, y - hh), (x + hw - 2 * hw * k2, y - hh + 2 * hh * k2)], fill=(220, 30, 40, 255), width=22)
            img.alpha_composite(layer)
        elif typ == "bars":
            bars_draw(img, e, (t - e["t0"]) / 1.2)
    # Gustave
    gs = sc.get("gustave", {})
    if gs.get("show", True):
        sp = gustave_sprite(t)
        if gs.get("flip"):
            sp = sp.transpose(Image.FLIP_LEFT_RIGHT)
        s = gs.get("scale", 1.2)
        gx, gy = gs.get("x", 640), gs.get("y", 1560)
        enter = gs.get("enter", "jump")
        ke = ts / 0.45
        if enter == "jump":
            gy += (1 - back(ke)) * 900
        elif enter == "slide":
            gx += (1 - back(ke)) * (W if not gs.get("flip") else -W)
        elif enter == "fall":
            gy -= (1 - back(ke)) * 1700
        rot = 0.0
        if gs.get("float"):
            gy += 18 * math.sin(t * 2.0)
            rot = 5 * math.sin(t * 1.4)
        for rt in sc["reacts"]:  # réaction : sursaut + tremblement
            dt = t - rt
            if 0 <= dt < 0.7:
                gy -= 70 * math.sin(math.pi * min(1.0, dt / 0.35)) if dt < 0.35 else 0
                gx += 12 * math.sin(dt * 70) * (1 - dt / 0.7)
                s *= 1 + 0.06 * math.sin(math.pi * min(1.0, dt / 0.35))
        paste_c(img, sp, gx, gy, s, rot)
        for rt in sc["reacts"]:  # « !! » au-dessus de la tête
            dt = t - rt
            if 0 <= dt < 1.1:
                ex = R.emoji_img("‼️", 120)
                if ex:
                    sgn = -1 if gs.get("flip") else 1
                    hx = gx + (760 - (GBOX[0] + GBOX[2]) / 2) * s * sgn  # centre de la tête
                    hy = gy + (1080 - (GBOX[1] + GBOX[3]) / 2) * s
                    paste_c(img, ex, hx - 150 * s * sgn, hy - 170 * s, elastic(dt / 0.4), -10 * sgn,
                            min(1.0, (1.1 - dt) / 0.25))
    # en-tête de marque + compteur de faits + barre de progression
    d = ImageDraw.Draw(img)
    if sc.get("badge"):
        bk = (t - sc["s0"]) / 0.4
        paste_c(img, sticker_img(sc["badge"], "#ff3d7f", "#ffffff", 60), 540, 300, elastic(bk), -4)
    hf = R.font("bold", 40)
    head = ep.get("brand", "M. GUSTAVE")
    hw = R.text_len(d, head, hf)
    d.rounded_rectangle((540 - hw / 2 - 26, 150, 540 + hw / 2 + 26, 212), 30, fill=(25, 25, 35, 200))
    R.draw_text(img, d, (540 - hw / 2, 156), head, hf, (255, 230, 120, 255), shadow=False)
    d.rectangle((0, 0, W, 14), fill=(0, 0, 0, 120))
    d.rectangle((0, 0, int(W * t / dur), 14), fill=(255, 210, 40, 255))
    G.subtitles(img, t)
    # caméra : zoom lent + « punch » sur les révélations + secousse
    z = 1.0 + sc.get("zoom", 0.04) * min(1.0, ts / max(0.5, sc["s1"] - sc["s0"]))
    sx = sy = 0.0
    for pt in sc["punches"]:
        dt = t - pt
        if 0 <= dt < 0.6:
            z += 0.09 * math.sin(math.pi * min(1.0, dt / 0.18)) if dt < 0.18 else 0.09 * (1 - (dt - 0.18) / 0.42)
            sx += 10 * math.sin(dt * 80) * (1 - dt / 0.6)
            sy += 8 * math.cos(dt * 70) * (1 - dt / 0.6)
    if z > 1.001 or sx or sy:
        cw, ch = W / z, H / z
        cx, cy = W / 2 + sx, H * 0.48 + sy
        img = img.crop((int(cx - cw / 2), int(cy - ch * 0.48), int(cx + cw / 2), int(cy + ch * 0.52))).resize((W, H), Image.BILINEAR)
    fade = min(1.0, (dur - t) / 0.3)
    if fade < 1:
        img = Image.blend(Image.new("RGBA", (W, H), (0, 0, 0, 255)), img, max(0.0, fade))
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("episodes", nargs="+")
    ap.add_argument("--out-dir", default="videos/gustave")
    a = ap.parse_args()
    os.makedirs(a.out_dir, exist_ok=True)
    for p in a.episodes:
        with open(p, encoding="utf-8") as fh:
            render(json.load(fh), a.out_dir)


if __name__ == "__main__":
    main()
