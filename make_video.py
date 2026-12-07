#!/usr/bin/env python3
"""Procedural 80s New Age space magic pilot. Original art and sound only."""
import math
import os
import random
import struct
import subprocess
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 720, 1280
FPS = 18
DURATION = 60
FRAMES = FPS * DURATION
ROOT = os.path.dirname(os.path.abspath(__file__))
VIDEO = os.path.join(ROOT, "video.mp4")
AUDIO = os.path.join(ROOT, ".astral-audio.wav")
SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
rng = random.Random(1984)
STARS = [(rng.random(), rng.random(), rng.random()) for _ in range(420)]


def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def lerp(a, b, t):
    return a + (b - a) * t


def mix(c1, c2, t):
    return tuple(int(lerp(a, b, t)) for a, b in zip(c1, c2))


def font(path, size):
    return ImageFont.truetype(path, size)


def glow_layer():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def paste_glow(base, layer, blur=18):
    small = layer.resize((W // 4, H // 4), Image.BILINEAR)
    soft = small.filter(ImageFilter.GaussianBlur(max(2, blur // 4)))
    base.alpha_composite(soft.resize((W, H), Image.BICUBIC))
    base.alpha_composite(layer)


def nebula(seed, top, mid, bottom, blobs):
    r = random.Random(seed)
    small_w, small_h = 180, 320
    y = np.linspace(0, 1, small_h)[:, None]
    x = np.linspace(0, 1, small_w)[None, :]
    arr = np.zeros((small_h, small_w, 3), dtype=np.float32)
    for ch in range(3):
        upper = top[ch] * (1 - y) + mid[ch] * y
        lower = mid[ch] * (1 - y) + bottom[ch] * y
        arr[:, :, ch] = np.where(y < 0.55, upper, lower)
    for cx, cy, rad, col, strength in blobs:
        d2 = ((x - cx) * 1.35) ** 2 + (y - cy) ** 2
        glow = np.exp(-d2 / (2 * rad * rad)) * strength
        for ch in range(3):
            arr[:, :, ch] += glow * col[ch]
    noise = np.random.default_rng(seed).normal(0, 2.2, arr.shape[:2])
    arr += noise[:, :, None]
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    return img.resize((W, H), Image.BICUBIC).convert("RGBA")


def draw_stars(img, t, drift=10, alpha=230):
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for sx, sy, sz in STARS:
        x = (sx * W + math.sin(t * 0.11 + sz * 9) * drift) % W
        y = (sy * H + t * (2 + sz * 7)) % H
        tw = 0.55 + 0.45 * math.sin(t * (1.5 + sz * 3) + sz * 40)
        a = int(alpha * tw * (0.35 + sz * 0.65))
        rad = 0.7 + sz * 2.1
        col = (210, 240, 255, a) if sz > 0.45 else (255, 225, 170, a)
        d.ellipse([x - rad, y - rad, x + rad, y + rad], fill=col)
        if sz > 0.93:
            d.line([x - 9, y, x + 9, y], fill=col, width=1)
            d.line([x, y - 9, x, y + 9], fill=col, width=1)
    img.alpha_composite(layer)


def chrome_ring(img, cx, cy, rad, t, width=16, tilt=1.0):
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    box = [cx - rad, cy - rad * tilt, cx + rad, cy + rad * tilt]
    for off, col, wid in [(10, (40, 220, 255, 70), width + 14),
                          (4, (245, 250, 255, 235), width),
                          (0, (105, 130, 190, 255), max(3, width // 3))]:
        d.ellipse([box[0] + off, box[1] + off, box[2] - off, box[3] - off],
                  outline=col, width=wid)
    for i in range(24):
        a = t * 0.22 + i * math.tau / 24
        x = cx + math.cos(a) * rad
        y = cy + math.sin(a) * rad * tilt
        r = 7 if i % 6 == 0 else 3.5
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 214, 110, 255))
    paste_glow(img, layer, 10)


def sigil(img, cx, cy, rad, t, col=(120, 245, 255)):
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    pulse = 1 + 0.035 * math.sin(t * 2.4)
    rr = rad * pulse
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=col + (210,), width=3)
    d.ellipse([cx - rr * 0.72, cy - rr * 0.72, cx + rr * 0.72, cy + rr * 0.72],
              outline=(255, 205, 105, 190), width=2)
    pts = []
    for i in range(7):
        a = -math.pi / 2 + t * 0.18 + i * math.tau * 3 / 7
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    d.line(pts + [pts[0]], fill=col + (220,), width=3, joint="curve")
    for i in range(12):
        a = i * math.tau / 12 - t * 0.1
        x1, y1 = cx + math.cos(a) * rr * 0.82, cy + math.sin(a) * rr * 0.82
        x2, y2 = cx + math.cos(a) * rr * 1.08, cy + math.sin(a) * rr * 1.08
        d.line([x1, y1, x2, y2], fill=(255, 230, 160, 210), width=3)
    paste_glow(img, layer, 12)


def crystal(d, x, y, w, h, col, edge):
    pts = [(x, y - h), (x + w * 0.55, y - h * 0.35), (x + w * 0.35, y),
           (x - w * 0.35, y), (x - w * 0.55, y - h * 0.35)]
    d.polygon(pts, fill=col, outline=edge)
    d.line([(x, y - h), (x, y)], fill=edge, width=2)
    d.line([(x, y - h), (x + w * 0.35, y)], fill=(255, 255, 255, 130), width=2)


def planet(img, cx, cy, rad, t, base=(44, 92, 170), band=(255, 150, 190)):
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for i in range(28):
        yy = cy - rad + i * 2 * rad / 27
        half = math.sqrt(max(0, rad * rad - (yy - cy) ** 2))
        shade = 0.55 + 0.45 * math.cos((yy - cy) / rad * 1.4)
        col = mix(base, band, 0.22 + 0.2 * math.sin(i * 0.8 + t * 0.2))
        col = tuple(int(c * shade) for c in col)
        d.line([cx - half, yy, cx + half, yy], fill=col + (255,),
               width=max(3, int(2 * rad / 27) + 3))
    d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad],
              outline=(190, 235, 255, 220), width=3)
    paste_glow(img, layer, 8)
    ring = glow_layer()
    rd = ImageDraw.Draw(ring)
    for k, wid in enumerate([13, 7, 3]):
        rr = rad * (1.45 + k * 0.16)
        rd.arc([cx - rr, cy - rr * 0.28, cx + rr, cy + rr * 0.28],
               start=8, end=172, fill=(255, 220, 150, 220 - k * 45), width=wid)
    paste_glow(img, ring, 7)


def vesper(img, cx, cy, scale, t, flip=1, hold_star=False):
    """Original moth-winged star cartographer, drawn as a layered silhouette."""
    bob = math.sin(t * 1.7) * 8 * scale
    cy += bob
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    flap = math.sin(t * 3.2) * 0.10
    for side in (-1, 1):
        for k, (ww, hh, col) in enumerate([
                (205, 285, (255, 176, 72, 205)),
                (165, 215, (255, 105, 175, 180)),
                (118, 150, (110, 225, 255, 165))]):
            x0 = cx + side * 18 * scale
            y0 = cy - 88 * scale
            x1 = cx + side * ww * scale
            y1 = cy - (hh + k * 18) * scale + flap * side * 55 * scale
            x2 = cx + side * (ww * 0.72) * scale
            y2 = cy + 92 * scale
            d.polygon([(x0, y0), (x1, y1), (x2, y2), (cx + side * 28 * scale, cy + 42 * scale)],
                      fill=col, outline=(255, 240, 190, 230))
            d.line([(x0, y0), (x1, y1)], fill=(255, 255, 255, 170), width=max(2, int(3 * scale)))
            ex = cx + side * ww * 0.58 * scale
            ey = cy - hh * 0.48 * scale
            er = 24 * scale
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill=(35, 24, 92, 230),
                      outline=(255, 230, 150, 255), width=max(2, int(3 * scale)))
            d.ellipse([ex - er * 0.35, ey - er * 0.35, ex + er * 0.35, ey + er * 0.35],
                      fill=(130, 245, 255, 255))
    cloak = [(cx - 74 * scale, cy + 235 * scale), (cx - 48 * scale, cy - 72 * scale),
             (cx, cy - 118 * scale), (cx + 52 * scale, cy - 70 * scale),
             (cx + 82 * scale, cy + 235 * scale), (cx + 28 * scale, cy + 190 * scale),
             (cx, cy + 248 * scale), (cx - 30 * scale, cy + 190 * scale)]
    d.polygon(cloak, fill=(7, 64, 82, 255), outline=(120, 245, 230, 255))
    inner = [(cx - 42 * scale, cy + 205 * scale), (cx - 24 * scale, cy - 55 * scale),
             (cx + 26 * scale, cy - 55 * scale), (cx + 46 * scale, cy + 205 * scale),
             (cx, cy + 150 * scale)]
    d.polygon(inner, fill=(22, 24, 92, 255), outline=(255, 190, 95, 220))
    for i in range(9):
        sx = cx + math.sin(i * 2.7) * 34 * scale
        sy = cy + (-20 + i * 24) * scale
        d.ellipse([sx - 3 * scale, sy - 3 * scale, sx + 3 * scale, sy + 3 * scale],
                  fill=(255, 235, 170, 255))
    paste_glow(img, layer, 9)
    top = glow_layer()
    d = ImageDraw.Draw(top)
    hr = 54 * scale
    d.ellipse([cx - hr, cy - 190 * scale, cx + hr, cy - 82 * scale],
              fill=(16, 18, 58, 255), outline=(255, 214, 130, 255), width=max(2, int(4 * scale)))
    d.pieslice([cx - hr, cy - 198 * scale, cx + hr, cy - 82 * scale], 180, 360,
               fill=(88, 36, 145, 255))
    for side in (-1, 1):
        x1 = cx + side * 24 * scale
        y1 = cy - 178 * scale
        x2 = cx + side * 82 * scale
        y2 = cy - 252 * scale + math.sin(t * 2 + side) * 6 * scale
        d.line([(x1, y1), (x2, y2)], fill=(255, 220, 140, 255), width=max(2, int(4 * scale)))
        d.ellipse([x2 - 9 * scale, y2 - 9 * scale, x2 + 9 * scale, y2 + 9 * scale],
                  fill=(120, 245, 255, 255), outline=(255, 255, 255, 255))
    eye_x = cx + flip * 20 * scale
    eye_y = cy - 132 * scale
    d.ellipse([eye_x - 8 * scale, eye_y - 5 * scale, eye_x + 8 * scale, eye_y + 5 * scale],
              fill=(160, 250, 255, 255))
    d.arc([cx - 18 * scale, cy - 128 * scale, cx + 24 * scale, cy - 96 * scale],
          15, 150, fill=(255, 210, 160, 255), width=max(2, int(3 * scale)))
    hand_x = cx + flip * 92 * scale
    hand_y = cy + 28 * scale
    d.line([(cx + flip * 38 * scale, cy - 28 * scale), (hand_x, hand_y)],
           fill=(10, 70, 88, 255), width=max(5, int(17 * scale)))
    if hold_star:
        sigil(top, hand_x, hand_y - 28 * scale, 48 * scale, t, (255, 220, 120))
        d.polygon([(hand_x, hand_y - 82 * scale), (hand_x + 13 * scale, hand_y - 40 * scale),
                   (hand_x + 52 * scale, hand_y - 34 * scale), (hand_x + 20 * scale, hand_y - 14 * scale),
                   (hand_x + 30 * scale, hand_y + 24 * scale), (hand_x, hand_y + 2 * scale),
                   (hand_x - 30 * scale, hand_y + 24 * scale), (hand_x - 20 * scale, hand_y - 14 * scale),
                   (hand_x - 52 * scale, hand_y - 34 * scale), (hand_x - 13 * scale, hand_y - 40 * scale)],
                  fill=(255, 238, 165, 255), outline=(255, 255, 255, 255))
    else:
        d.ellipse([hand_x - 34 * scale, hand_y - 34 * scale, hand_x + 34 * scale, hand_y + 34 * scale],
                  fill=(18, 30, 92, 255), outline=(255, 214, 110, 255), width=max(2, int(4 * scale)))
        crystal(d, hand_x, hand_y + 22 * scale, 34 * scale, 58 * scale,
                (105, 235, 255, 235), (255, 255, 255, 255))
    paste_glow(img, top, 7)


BACKGROUNDS = [
    nebula(11, (18, 8, 62), (86, 24, 132), (8, 24, 72),
           [(0.25, 0.22, 0.34, (120, 30, 80), 0.85), (0.78, 0.38, 0.30, (0, 90, 110), 0.8),
            (0.52, 0.72, 0.38, (90, 30, 120), 0.7)]),
    nebula(22, (8, 30, 78), (24, 92, 132), (42, 12, 88),
           [(0.18, 0.30, 0.32, (0, 110, 120), 0.8), (0.82, 0.20, 0.28, (130, 45, 95), 0.75),
            (0.55, 0.78, 0.36, (30, 70, 130), 0.75)]),
    nebula(33, (34, 10, 76), (112, 38, 112), (10, 42, 82),
           [(0.50, 0.25, 0.36, (150, 70, 40), 0.65), (0.16, 0.68, 0.30, (0, 100, 115), 0.8),
            (0.86, 0.72, 0.30, (110, 35, 130), 0.8)]),
    nebula(44, (10, 18, 70), (48, 48, 140), (72, 20, 96),
           [(0.78, 0.24, 0.34, (40, 120, 150), 0.8), (0.22, 0.55, 0.34, (140, 45, 110), 0.8),
            (0.55, 0.86, 0.30, (80, 60, 150), 0.7)]),
    nebula(55, (24, 8, 58), (96, 28, 128), (12, 54, 92),
           [(0.30, 0.28, 0.38, (150, 55, 105), 0.85), (0.78, 0.62, 0.34, (0, 115, 125), 0.8),
            (0.45, 0.88, 0.30, (100, 45, 140), 0.7)]),
    nebula(66, (8, 24, 66), (36, 78, 128), (58, 18, 104),
           [(0.50, 0.34, 0.40, (20, 110, 140), 0.8), (0.14, 0.78, 0.28, (140, 55, 95), 0.75),
            (0.88, 0.82, 0.28, (90, 45, 150), 0.75)]),
    nebula(77, (42, 12, 72), (128, 42, 104), (10, 36, 88),
           [(0.24, 0.24, 0.32, (170, 80, 45), 0.7), (0.76, 0.34, 0.34, (120, 35, 145), 0.85),
            (0.50, 0.76, 0.38, (0, 105, 130), 0.8)]),
    nebula(88, (16, 10, 64), (82, 30, 138), (8, 30, 76),
           [(0.22, 0.20, 0.34, (135, 40, 105), 0.85), (0.80, 0.28, 0.30, (0, 110, 130), 0.85),
            (0.52, 0.74, 0.40, (95, 35, 135), 0.75)]),
]


def scene_opening(t, p):
    img = BACKGROUNDS[0].copy()
    draw_stars(img, t, 14)
    planet(img, 118, 205, 74, t, (36, 76, 150), (255, 130, 190))
    chrome_ring(img, 360, 520, 292, t, 18)
    sigil(img, 360, 520, 205, t)
    vesper(img, 345, 585, 1.18, t, flip=1)
    d = ImageDraw.Draw(img)
    d.ellipse([-180, 930, 900, 1320], fill=(18, 18, 72, 210),
              outline=(120, 240, 255, 180), width=3)
    for i in range(7):
        y = 1010 + i * 32
        d.line([35, y, 685, y], fill=(80, 230, 255, 105 - i * 10), width=3)
    for i in range(-5, 6):
        d.line([360 + i * 28, 985, 360 + i * 105, 1280],
               fill=(255, 130, 215, 72), width=2)
    return img


def scene_comet(t, p):
    img = BACKGROUNDS[1].copy()
    draw_stars(img, t, 22)
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for k in range(5):
        pts = []
        for i in range(42):
            u = i / 41
            x = -60 + u * 840
            y = 760 - u * 330 + math.sin(u * 7 + t * 1.4 + k) * 26 + k * 17
            pts.append((x, y))
        d.line(pts, fill=[(120, 245, 255, 220), (255, 130, 210, 190),
                          (255, 215, 120, 190), (150, 160, 255, 170),
                          (255, 255, 255, 150)][k], width=7 - k)
    paste_glow(img, layer, 12)
    d = ImageDraw.Draw(img)
    for x, y, w, h in [(92, 1110, 120, 250), (205, 1165, 88, 185),
                       (505, 1135, 105, 225), (625, 1085, 82, 300)]:
        crystal(d, x, y, w, h, (48, 150, 190, 225), (190, 250, 255, 255))
        crystal(d, x + 42, y + 25, w * 0.55, h * 0.55,
                (170, 80, 190, 220), (255, 220, 245, 255))
    planet(img, 610, 205, 92, t, (70, 48, 150), (255, 170, 110))
    vesper(img, 360 + math.sin(p * math.tau) * 34, 560 - p * 70, 1.02, t, flip=1)
    return img


def scene_pyramid(t, p):
    img = BACKGROUNDS[2].copy()
    draw_stars(img, t, 12)
    d = ImageDraw.Draw(img)
    apex = (360, 205)
    left = (58, 1010)
    right = (662, 1010)
    d.polygon([apex, left, (360, 1010)], fill=(36, 48, 112, 255),
              outline=(210, 240, 255, 255))
    d.polygon([apex, (360, 1010), right], fill=(92, 42, 128, 255),
              outline=(255, 220, 170, 255))
    for i in range(1, 9):
        u = i / 9
        y = lerp(205, 1010, u)
        xl = lerp(360, 58, u)
        xr = lerp(360, 662, u)
        d.line([xl, y, xr, y], fill=(130, 235, 255, 95), width=2)
    door_w = 74 + p * 92
    d.polygon([(360 - door_w, 1010), (360, 610), (360 + door_w, 1010)],
              fill=(255, 205, 105, 235), outline=(255, 255, 255, 255))
    d.polygon([(360 - door_w * 0.55, 1010), (360, 700), (360 + door_w * 0.55, 1010)],
              fill=(120, 245, 255, 235))
    chrome_ring(img, 360, 205, 92, t, 10)
    sigil(img, 360, 205, 62, t, (255, 220, 120))
    vesper(img, 360, 850, 0.72, t, flip=-1)
    return img


def scene_constellation(t, p):
    img = BACKGROUNDS[3].copy()
    draw_stars(img, t, 16)
    planet(img, 360, 330, 190, t, (34, 82, 165), (255, 145, 200))
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    pts = [(105, 760), (205, 650), (330, 715), (455, 590), (575, 675), (635, 540)]
    reveal = clamp(p * 1.35)
    shown = max(2, int(len(pts) * reveal))
    d.line(pts[:shown], fill=(150, 250, 255, 235), width=4, joint="curve")
    for x, y in pts[:shown]:
        sigil(layer, x, y, 30, t + x * 0.01)
    paste_glow(img, layer, 10)
    d = ImageDraw.Draw(img)
    for x, y, w, h in [(80, 1190, 95, 260), (175, 1225, 70, 180),
                       (545, 1215, 82, 220), (640, 1175, 100, 320)]:
        crystal(d, x, y, w, h, (55, 145, 200, 230), (205, 250, 255, 255))
    vesper(img, 360, 890, 0.92, t, flip=1)
    return img


def scene_profile(t, p):
    img = BACKGROUNDS[4].copy()
    draw_stars(img, t, 10)
    chrome_ring(img, 520, 330, 205, t, 13)
    sigil(img, 520, 330, 132, t, (255, 205, 120))
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for k in range(9):
        pts = []
        for i in range(36):
            u = i / 35
            x = 250 - u * 210 + math.sin(u * 6 + t + k) * 24
            y = 360 + u * 560 + k * 24
            pts.append((x, y))
        d.line(pts, fill=[(255, 120, 205, 170), (110, 230, 255, 165),
                          (150, 120, 255, 170)][k % 3], width=13)
    paste_glow(img, layer, 16)
    vesper(img, 405, 690, 1.55, t, flip=1)
    return img


def scene_orrery(t, p):
    img = BACKGROUNDS[5].copy()
    draw_stars(img, t, 13)
    cx, cy = 360, 500
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for rad, tilt, col in [(285, 0.42, (120, 240, 255, 190)),
                           (225, 0.58, (255, 150, 215, 180)),
                           (160, 0.76, (255, 220, 140, 190))]:
        d.ellipse([cx - rad, cy - rad * tilt, cx + rad, cy + rad * tilt],
                  outline=col, width=4)
    paste_glow(img, layer, 9)
    sigil(img, cx, cy, 105, t, (255, 225, 140))
    planets = [(285, 0.42, 0.25, 42, (70, 160, 220), (255, 150, 200)),
               (225, 0.58, 2.4, 34, (130, 70, 190), (255, 205, 120)),
               (160, 0.76, 4.4, 27, (35, 150, 165), (180, 255, 225))]
    for rad, tilt, phase, pr, base, band in planets:
        a = phase + t * (0.22 + 90 / rad * 0.12)
        planet(img, cx + math.cos(a) * rad, cy + math.sin(a) * rad * tilt,
               pr, t, base, band)
    d = ImageDraw.Draw(img)
    d.polygon([(360, 720), (250, 1130), (470, 1130)], fill=(28, 38, 105, 255),
              outline=(180, 240, 255, 255))
    for x, y, w, h in [(92, 1195, 92, 245), (180, 1230, 64, 165),
                       (545, 1225, 72, 190), (635, 1185, 96, 285)]:
        crystal(d, x, y, w, h, (50, 145, 195, 225), (205, 250, 255, 255))
    vesper(img, 360, 875, 0.86, t, flip=-1)
    return img


def scene_return(t, p):
    img = BACKGROUNDS[6].copy()
    draw_stars(img, t, 26)
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    for side in (-1, 1):
        for k in range(6):
            pts = []
            for i in range(30):
                u = i / 29
                x = 360 + side * (80 + u * 330)
                y = 180 + u * 760 + math.sin(u * 9 + t * 1.6 + k) * 42 + k * 28
                pts.append((x, y))
            d.line(pts, fill=[(120, 240, 255, 180), (255, 130, 210, 165),
                              (255, 220, 140, 170)][k % 3], width=8)
    paste_glow(img, layer, 14)
    chrome_ring(img, 360, 545, 278, t, 17)
    sigil(img, 360, 545, 190, t, (255, 220, 130))
    vesper(img, 345, 610, 1.12, t, flip=1, hold_star=True)
    return img


def scene_poster(t, p):
    img = BACKGROUNDS[7].copy()
    draw_stars(img, t, 12)
    planet(img, 105, 285, 68, t, (42, 92, 165), (255, 150, 205))
    planet(img, 625, 250, 54, t, (105, 58, 165), (255, 210, 125))
    chrome_ring(img, 360, 560, 292, t, 18)
    sigil(img, 360, 560, 205, t)
    vesper(img, 345, 625, 1.16, t, flip=1, hold_star=True)
    layer = glow_layer()
    d = ImageDraw.Draw(layer)
    title = "VESPER"
    sub = "OF THE ASTRAL AGE"
    f1 = font(SERIF, 76)
    f2 = font(SANS, 31)
    for txt, fnt, y, col in [(title, f1, 1005, (255, 238, 190, 255)),
                             (sub, f2, 1102, (155, 245, 255, 255))]:
        box = d.textbbox((0, 0), txt, font=fnt)
        x = (W - (box[2] - box[0])) / 2
        d.text((x + 3, y + 3), txt, font=fnt, fill=(35, 10, 80, 255))
        d.text((x, y), txt, font=fnt, fill=col)
    paste_glow(img, layer, 5)
    return img


SCENES = [scene_opening, scene_comet, scene_pyramid, scene_constellation,
          scene_profile, scene_orrery, scene_return, scene_poster]


_yy, _xx = np.mgrid[0:H, 0:W]
_dist = ((_xx - W / 2) / (W * 0.72)) ** 2 + ((_yy - H / 2) / (H * 0.62)) ** 2
VIGNETTE = np.clip(1.08 - _dist * 0.34, 0.58, 1.05).astype(np.float32)
GRAIN = np.random.default_rng(7000).normal(0, 1.35, (H, W, 1)).astype(np.float32)


def finish_frame(img, frame):
    arr = np.asarray(img.convert("RGB")).astype(np.float32)
    arr *= VIGNETTE[:, :, None]
    arr += np.roll(GRAIN, frame * 37, axis=0)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")


def render_frame(frame):
    t = frame / FPS
    scene_len = DURATION / len(SCENES)
    idx = min(len(SCENES) - 1, int(t // scene_len))
    local = t - idx * scene_len
    p = local / scene_len
    img = SCENES[idx](t, p)
    fade = 0.75
    if idx < len(SCENES) - 1 and local > scene_len - fade:
        u = (local - (scene_len - fade)) / fade
        nxt = SCENES[idx + 1](t, 0)
        img = Image.blend(img, nxt, clamp(u))
    opening = clamp(t / 0.45)
    if opening < 1:
        img = Image.blend(Image.new("RGBA", (W, H), (8, 4, 32, 255)), img, opening)
    return finish_frame(img, frame)


def write_audio():
    rate = 44100
    total = rate * DURATION
    chords = [(110.0, 164.81, 261.63, 329.63),
              (98.0, 146.83, 246.94, 293.66),
              (87.31, 130.81, 220.0, 349.23),
              (82.41, 123.47, 196.0, 329.63)]
    samples = np.zeros(total, dtype=np.float64)
    tt = np.arange(total) / rate
    for bar in range(15):
        start = bar * 4 * rate
        end = min(total, start + 4 * rate)
        seg_t = tt[start:end] - bar * 4
        env = np.minimum(1, seg_t / 0.7) * np.minimum(1, (4 - seg_t) / 0.9)
        chord = chords[bar % len(chords)]
        seg = np.zeros(end - start)
        for j, freq in enumerate(chord):
            seg += np.sin(2 * np.pi * freq * seg_t + j * 0.7) * (0.16 / (j + 1))
            seg += np.sin(2 * np.pi * freq * 2.003 * seg_t) * 0.025
        arp_notes = [523.25, 659.25, 783.99, 1046.5, 783.99, 659.25]
        for n, freq in enumerate(arp_notes):
            ns = int(n * 0.62 * rate)
            ne = min(len(seg), ns + int(0.55 * rate))
            if ns < ne:
                nt = np.arange(ne - ns) / rate
                seg[ns:ne] += np.sin(2 * np.pi * freq * nt) * np.exp(-nt * 5) * 0.075
        samples[start:end] += seg * env
    samples *= np.minimum(1, tt / 1.2) * np.minimum(1, (DURATION - tt) / 2.0)
    samples = np.tanh(samples * 1.35) * 0.72
    pcm = (samples * 32767).astype(np.int16)
    with wave.open(AUDIO, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(pcm.tobytes())


def main():
    write_audio()
    cmd = ["ffmpeg", "-v", "error", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-i", AUDIO,
           "-c:v", "libx264", "-pix_fmt", "yuv420p",
           "-profile:v", "high", "-level", "4.1",
           "-crf", "19", "-preset", "medium",
           "-c:a", "aac", "-b:a", "160k",
           "-movflags", "+faststart", "-shortest", VIDEO]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for frame in range(FRAMES):
            proc.stdin.write(render_frame(frame).tobytes())
            if frame % (FPS * 5) == 0:
                print(f"frame {frame}/{FRAMES}", flush=True)
    finally:
        proc.stdin.close()
    code = proc.wait()
    if os.path.exists(AUDIO):
        os.remove(AUDIO)
    if code != 0:
        raise SystemExit(code)
    print(VIDEO)


if __name__ == "__main__":
    main()













