#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Pure-stdlib procedural illustration: shapes are rasterised at 2x and
box-downsampled to a 1024x1024 PNG written to /output/entry.png.
Deterministic: no randomness, no clock, no external assets.
"""
import math
import os
import struct
import zlib

W = 1024
S = 2                # supersampling factor
CW = W * S           # canvas width/height in device pixels
buf = bytearray(CW * CW * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def blend(i, col, a):
    if a >= 1.0:
        buf[i], buf[i + 1], buf[i + 2] = col[0], col[1], col[2]
    elif a > 0.0:
        ia = 1.0 - a
        buf[i] = clamp(buf[i] * ia + col[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * ia + col[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * ia + col[2] * a)


def put(x, y, col, a=1.0):
    xi, yi = int(x * S), int(y * S)
    if 0 <= xi < CW and 0 <= yi < CW:
        blend((yi * CW + xi) * 3, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0, clip=None, rot=0.0):
    """Filled (optionally rotated) ellipse, optional circular clip."""
    cr, sr = math.cos(rot), math.sin(rot)
    ext = max(rx, ry) + 2
    x0, x1 = int((cx - ext) * S), int((cx + ext) * S)
    y0, y1 = int((cy - ext) * S), int((cy + ext) * S)
    for yi in range(max(0, y0), min(CW, y1)):
        y = yi / S - cy
        row = yi * CW
        for xi in range(max(0, x0), min(CW, x1)):
            x = xi / S - cx
            u = (x * cr + y * sr) / rx
            v = (-x * sr + y * cr) / ry
            if u * u + v * v <= 1.0:
                if clip is not None:
                    dx, dy = xi / S - clip[0], yi / S - clip[1]
                    if dx * dx + dy * dy > clip[2] * clip[2]:
                        continue
                blend((row + xi) * 3, col, a)


def circle(cx, cy, r, col, a=1.0, clip=None):
    ellipse(cx, cy, r, r, col, a, clip)


def ring(cx, cy, r, wdt, col, a=1.0, a0=0.0, a1=6.2832, clip=None):
    """Arc/ring stroke of given width between angles a0..a1 (radians)."""
    ext = r + wdt
    x0, x1 = int((cx - ext) * S), int((cx + ext) * S)
    y0, y1 = int((cy - ext) * S), int((cy + ext) * S)
    lo, hi = (r - wdt / 2) ** 2, (r + wdt / 2) ** 2
    for yi in range(max(0, y0), min(CW, y1)):
        y = yi / S - cy
        row = yi * CW
        for xi in range(max(0, x0), min(CW, x1)):
            x = xi / S - cx
            d2 = x * x + y * y
            if lo <= d2 <= hi:
                ang = math.atan2(y, x)
                if ang < 0:
                    ang += 6.283185307
                s, e = a0 % 6.283185307, a1 % 6.283185307
                inside = True if a1 - a0 >= 6.2831 else ((s <= ang <= e) if s <= e else (ang >= s or ang <= e))
                if inside:
                    if clip is not None:
                        dx, dy = xi / S - clip[0], yi / S - clip[1]
                        if dx * dx + dy * dy > clip[2] * clip[2]:
                            continue
                    blend((row + xi) * 3, col, a)


def polygon(pts, col, a=1.0, clip=None):
    """Filled polygon via even-odd scanline spans."""
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * S), int(max(ys) * S)
    n = len(pts)
    for yi in range(max(0, y0), min(CW, y1)):
        y = yi / S
        xs = []
        for i in range(n):
            x1, y1p = pts[i]
            x2, y2p = pts[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        row = yi * CW
        for k in range(0, len(xs) - 1, 2):
            xa, xb = int(xs[k] * S), int(xs[k + 1] * S)
            for xi in range(max(0, xa), min(CW, xb)):
                if clip is not None:
                    dx, dy = y and (xi / S - clip[0]), y - clip[1]
                    if dx * dx + dy * dy > clip[2] * clip[2]:
                        continue
                blend((row + xi) * 3, col, a)


def capsule(x1, y1, x2, y2, wdt, col, a=1.0):
    """Thick line segment with round caps."""
    ext = wdt / 2 + 2
    x0 = int((min(x1, x2) - ext) * S)
    x3 = int((max(x1, x2) + ext) * S)
    y0 = int((min(y1, y2) - ext) * S)
    y3 = int((max(y1, y2) + ext) * S)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy or 1.0
    r2 = (wdt / 2) ** 2
    for yi in range(max(0, y0), min(CW, y3)):
        y = yi / S
        row = yi * CW
        for xi in range(max(0, x0), min(CW, x3)):
            x = xi / S
            t = ((x - x1) * dx + (y - y1) * dy) / l2
            t = 0.0 if t < 0 else 1.0 if t > 1 else t
            px, py = x1 + t * dx - x, y1 + t * dy - y
            if px * px + py * py <= r2:
                blend((row + xi) * 3, col, a)


def bezier(p0, p1, p2, p3, wdt, col, a=1.0, steps=60):
    """Cubic Bezier stroke built from short capsules."""
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        mt = 1 - t
        x = (mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
             + 3 * mt * t * t * p2[0] + t ** 3 * p3[0])
        y = (mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
             + 3 * mt * t * t * p2[1] + t ** 3 * p3[1])
        capsule(prev[0], prev[1], x, y, wdt, col, a)
        prev = (x, y)


def rrect(cx, cy, w, h, r, col, a=1.0):
    """Rounded rectangle centred at (cx, cy)."""
    polygon([(cx - w / 2 + r, cy - h / 2), (cx + w / 2 - r, cy - h / 2),
             (cx + w / 2, cy - h / 2 + r), (cx + w / 2, cy + h / 2 - r),
             (cx + w / 2 - r, cy + h / 2), (cx - w / 2 + r, cy + h / 2),
             (cx - w / 2, cy + h / 2 - r), (cx - w / 2, cy - h / 2 + r)],
            col, a)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, col, a)


# palette
INK = (43, 32, 54)
NAVY_T, NAVY_B = (16, 24, 58), (38, 52, 96)
WALL = (52, 66, 104)
STEEL = (150, 166, 190)
STEEL_D = (92, 108, 138)
BRASS = (232, 176, 84)
ORANGE = (238, 146, 62)
ORANGE_D = (205, 108, 38)
CREAM = (255, 243, 222)
WHITE = (250, 251, 255)
SUIT_SH = (196, 208, 228)
PINK = (244, 150, 158)
RED = (214, 58, 62)
NOODLE = (250, 205, 105)
NOODLE_D = (226, 168, 66)
BROTH = (196, 104, 44)


def background():
    for yi in range(CW):
        t = yi / CW
        col = tuple(clamp(NAVY_T[i] + (NAVY_B[i] - NAVY_T[i]) * t)
                    for i in range(3))
        row = bytes(col) * CW
        buf[yi * CW * 3:(yi + 1) * CW * 3] = row
    # cabin wall panels (subtle) + rivets
    for x in (86, 938):
        capsule(x, 0, x, 1024, 5, WALL, 0.55)
    for y in (120, 904):
        capsule(0, y, 1024, y, 5, WALL, 0.4)
    for x in (86, 938):
        for y in range(60, 1000, 118):
            circle(x, y, 7, STEEL_D, 0.8)
            circle(x - 2, y - 2, 2.5, STEEL, 0.9)
    # stars (fixed pseudo-random layout from a tiny LCG)
    seed = 1234567
    for _ in range(150):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = seed % 1024
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.2 + (seed % 20) / 9.0
        circle(x, y, r, (255, 255, 240), 0.35 + (seed % 50) / 90.0)


def porthole():
    cx, cy, r = 706, 348, 292
    clip = (cx, cy, r - 26)
    circle(cx, cy, r + 16, INK)                 # outer shadow edge
    circle(cx, cy, r, STEEL_D)
    circle(cx, cy, r - 14, STEEL)
    circle(cx, cy, r - 26, (10, 18, 48))        # space inside
    seed = 987654
    for _ in range(90):                          # window stars
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = cx - 260 + seed % 520
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = cy - 260 + seed % 400
        if (x - cx) ** 2 + (y - cy) ** 2 < (r - 40) ** 2:
            circle(x, y, 2.2, WHITE, 0.9)
    # Earth: big blue limb rising into the window
    ex, ey, er = 762, 714, 374
    circle(ex, ey, er, (46, 116, 214), 1.0, clip)
    circle(ex - 90, ey - 60, er - 60, (70, 150, 232), 0.55, clip)
    land = (86, 184, 110)
    for (lx, ly, lrx, lry, rot) in [
            (620, 452, 78, 34, -0.4), (742, 420, 64, 30, 0.3),
            (856, 478, 72, 38, 0.5), (676, 528, 92, 34, -0.15),
            (818, 562, 62, 28, -0.5)]:
        ellipse(lx, ly, lrx, lry, land, 0.95, clip, rot)
        ellipse(lx - 18, ly - 12, lrx * 0.55, lry * 0.6,
                (120, 205, 130), 0.8, clip, rot)
    for (lx, ly, lrx, rot) in [(600, 416, 92, -0.3), (786, 452, 104, 0.2),
                               (700, 506, 118, -0.1), (884, 420, 64, 0.4)]:
        ellipse(lx, ly, lrx, 20, WHITE, 0.75, clip, rot)   # cloud bands
    ring(ex, ey, er - 4, 10, (150, 220, 255), 0.9, 0.0, 6.2832, clip)          # atmosphere
    # glass sheen + rim bolts
    ellipse(cx - 130, cy - 150, 150, 60, WHITE, 0.10, clip, -0.6)
    ring(cx, cy, r - 7, 5, (210, 222, 240), 0.8, 3.6, 5.6)
    for k in range(12):
        ang = k * math.pi / 6 + 0.13
        bx, by = cx + (r - 7) * math.cos(ang), cy + (r - 7) * math.sin(ang)
        circle(bx, by, 9, STEEL_D)
        circle(bx - 3, by - 3, 3, (220, 230, 245))


def corgi_body():
    # wagging tail peeking out left
    bezier((272, 812), (176, 838), (146, 756), (186, 700), 58, ORANGE)
    
    circle(186, 700, 31, CREAM)
    # backpack
    rrect(238, 668, 120, 250, 42, (196, 84, 70))
    rrect(238, 668, 96, 226, 34, (222, 110, 88))
    circle(238, 600, 20, BRASS)
    rrect(238, 706, 62, 74, 14, CREAM, 0.9)
    # kicking legs + boots (zero-g paddle)
    capsule(360, 858, 300, 952, 92, WHITE)
    capsule(360, 858, 300, 952, 92, SUIT_SH, 0.25)
    ellipse(282, 966, 62, 36, RED, 1.0, None, -0.35)
    ellipse(282, 954, 62, 22, (240, 110, 104), 1.0, None, -0.35)
    capsule(548, 862, 632, 938, 92, WHITE)
    ellipse(652, 950, 62, 36, RED, 1.0, None, 0.3)
    ellipse(652, 938, 62, 22, (240, 110, 104), 1.0, None, 0.3)
    # suit torso: plump rounded body
    ellipse(452, 726, 238, 216, INK)
    ellipse(452, 720, 232, 210, WHITE)
    ellipse(452, 786, 214, 150, SUIT_SH, 0.45)
    ellipse(392, 648, 150, 120, WHITE, 0.9)
    # belly panel + chest controls
    ellipse(452, 762, 138, 122, (238, 244, 252))
    rrect(452, 716, 150, 96, 22, STEEL_D)
    rrect(452, 712, 140, 86, 18, (64, 80, 112))
    circle(408, 696, 15, RED)
    circle(452, 696, 15, (84, 200, 120))
    circle(496, 696, 15, BRASS)
    for i, c in enumerate([(120, 200, 255), (255, 220, 120), (150, 240, 180)]):
        rrect(416 + i * 36, 736, 26, 12, 5, c)
    # mission patch: tiny ramen planet
    circle(330, 788, 36, (38, 70, 140))
    ring(330, 788, 36, 5, BRASS)
    ellipse(330, 794, 21, 9, NOODLE)
    capsule(318, 780, 346, 766, 5, CREAM)
    capsule(324, 784, 352, 772, 5, CREAM)
    # suit seams, zipper and pockets so the white torso has craft
    bezier((452, 776), (452, 806), (452, 822), (452, 838), 7, STEEL_D, 0.7)
    rrect(564, 798, 74, 52, 14, (226, 236, 248))
    rrect(564, 786, 74, 20, 9, SUIT_SH)
    ring(452, 726, 226, 5, SUIT_SH, 0.5, 0.35, 2.8)
    # belt + hose to helmet
    capsule(362, 848, 544, 848, 26, ORANGE_D)
    capsule(362, 841, 544, 841, 10, BRASS)
    rrect(452, 848, 54, 34, 9, STEEL_D)
    rrect(452, 848, 38, 20, 6, BRASS)
    bezier((560, 640), (668, 600), (676, 500), (614, 452), 26, STEEL)
    bezier((560, 640), (668, 600), (676, 500), (614, 452), 10, STEEL_D, 0.5)


def corgi_arms():
    # left arm raised, paw batting a soup droplet
    capsule(292, 668, 196, 540, 84, INK)
    capsule(292, 668, 196, 540, 76, WHITE)
    capsule(292, 668, 220, 574, 76, SUIT_SH, 0.35)
    circle(188, 522, 46, INK)
    circle(188, 522, 42, ORANGE)
    for dx, dy in [(-30, -30), (0, -40), (30, -28)]:
        circle(188 + dx, 522 + dy, 17, ORANGE)
        circle(188 + dx, 522 + dy, 8, PINK)
    ellipse(188, 534, 20, 15, PINK)
    # right arm reaching up to grip the chopsticks (paw drawn later,
    # over the sticks, so the grip reads clearly)
    capsule(612, 706, 726, 528, 84, INK)
    capsule(612, 706, 726, 528, 76, WHITE)
    capsule(624, 690, 714, 548, 60, SUIT_SH, 0.35)


def paw_grip():
    circle(742, 500, 45, INK)
    circle(742, 500, 41, ORANGE)
    for dx, dy in [(-30, -24), (0, -38), (30, -22)]:
        circle(742 + dx, 500 + dy, 16, ORANGE)
        circle(742 + dx, 500 + dy, 7, PINK)
    ellipse(742, 512, 19, 14, PINK)


def corgi_head():
    cx, cy = 440, 398
    # ears (big corgi triangles, rounded tips)
    for sgn in (-1, 1):
        ex = cx + sgn * 168
        polygon([(ex - sgn * 78, cy - 96), (ex + sgn * 30, cy - 268),
                 (ex + sgn * 96, cy - 70)], INK)
        polygon([(ex - sgn * 66, cy - 100), (ex + sgn * 28, cy - 246),
                 (ex + sgn * 80, cy - 78)], ORANGE)
        polygon([(ex - sgn * 30, cy - 112), (ex + sgn * 26, cy - 208),
                 (ex + sgn * 54, cy - 96)], PINK)
    # head
    ellipse(cx, cy, 218, 196, INK)
    ellipse(cx, cy, 212, 190, ORANGE)
    ellipse(cx - 60, cy - 70, 150, 110, (248, 172, 92), 0.8)
    # white blaze + muzzle
    ellipse(cx, cy - 96, 62, 104, CREAM)
    ellipse(cx, cy + 84, 138, 102, CREAM)
    ellipse(cx - 118, cy + 62, 74, 72, (250, 196, 130), 0.85)
    ellipse(cx + 118, cy + 62, 74, 72, (250, 196, 130), 0.85)
    # cheeks
    ellipse(cx - 148, cy + 66, 42, 26, PINK, 0.75)
    ellipse(cx + 148, cy + 66, 42, 26, PINK, 0.75)
    # eyes: delighted, glancing right toward the noodles
    for sgn in (-1, 1):
        ex, ey = cx + sgn * 96, cy - 18
        ellipse(ex, ey, 30, 38, INK)
        ellipse(ex + 9, ey - 2, 24, 32, (58, 38, 44))
        circle(ex + 14, ey - 14, 10, WHITE)
        circle(ex + 2, ey + 12, 5, WHITE, 0.9)
        bezier((ex - 34, ey - 56), (ex - 10, ey - 72),
               (ex + 22, ey - 70), (ex + 38, ey - 50), 11, ORANGE_D)
    # nose + slurping mouth (open O, noodle goes in)
    ellipse(cx + 34, cy + 52, 44, 30, INK)
    ellipse(cx + 22, cy + 42, 16, 9, (120, 100, 120))
    ellipse(cx + 66, cy + 118, 34, 40, (122, 44, 52))
    ellipse(cx + 66, cy + 132, 24, 24, (196, 84, 96))
    bezier((cx - 58, cy + 104), (cx - 20, cy + 132),
           (cx + 18, cy + 130), (cx + 40, cy + 112), 10, INK)
    # freckles
    for dx, dy in [(-120, 96), (-96, 110), (-140, 116), (150, 100), (128, 118)]:
        circle(cx + dx, cy + dy, 4.5, ORANGE_D, 0.8)


def helmet():
    cx, cy, r = 440, 382, 298
    # glass dome behind/around head: rim + sheen, visor open at the front
    ring(cx, cy, r, 16, STEEL, 0.95)
    ring(cx, cy, r - 12, 5, (225, 238, 252), 0.9, 2.7, 5.9)
    ellipse(cx - 150, cy - 214, 78, 24, WHITE, 0.15, None, -0.65)
    ellipse(cx - 196, cy - 158, 38, 13, WHITE, 0.12, None, -0.65)
    # collar ring where dome meets suit
    ellipse(cx, cy + 250, 188, 34, INK)
    ellipse(cx, cy + 245, 182, 30, STEEL)
    ellipse(cx, cy + 240, 170, 24, (206, 220, 238))
    for k in range(9):
        ang = math.pi * (0.12 + 0.095 * k)
        bx = cx + 174 * math.cos(ang)
        by = cy + 245 + 27 * math.sin(ang)
        circle(bx, by, 7, STEEL_D)


def noodle_strand(pts, wdt=13):
    """One glossy noodle through four control points."""
    bezier(pts[0], pts[1], pts[2], pts[3], wdt + 5, NOODLE_D)
    bezier(pts[0], pts[1], pts[2], pts[3], wdt, NOODLE)
    bezier(pts[0], pts[1], pts[2], pts[3], max(3, wdt // 3),
           (255, 232, 160), 0.8)


def ramen():
    # floating instant-ramen cup, tilted as it drifts
    cx, cy = 772, 726
    polygon([(cx - 128, cy - 78), (cx + 128, cy - 96), (cx + 92, cy + 118),
             (cx - 84, cy + 128)], INK)
    polygon([(cx - 120, cy - 74), (cx + 120, cy - 92), (cx + 86, cy + 110),
             (cx - 78, cy + 120)], RED)
    polygon([(cx - 120, cy - 74), (cx - 30, cy - 80), (cx - 34, cy + 118),
             (cx - 78, cy + 120)], (238, 96, 92))
    # cup label: cream band + swirl
    polygon([(cx - 108, cy - 6), (cx + 108, cy - 22), (cx + 98, cy + 52),
             (cx - 96, cy + 66)], CREAM)
    ring(cx, cy + 22, 30, 9, RED)
    ring(cx, cy + 22, 16, 7, ORANGE)
    circle(cx, cy + 22, 6, RED)
    for dx in (-72, 72):
        capsule(cx + dx, cy + 4, cx + dx, cy + 40, 8, RED, 0.8)
    # broth surface + noodle nest
    ellipse(cx, cy - 84, 126, 34, INK)
    ellipse(cx, cy - 86, 120, 30, BROTH)
    ellipse(cx, cy - 90, 104, 24, (224, 140, 62))
    for i in range(7):
        yy = cy - 100 + i * 6
        bezier((cx - 92, yy), (cx - 40, yy - 14), (cx + 40, yy + 12),
               (cx + 92, yy - 6), 9, NOODLE if i % 2 else NOODLE_D)
    # toppings in the cup
    ellipse(cx - 58, cy - 96, 30, 17, WHITE)
    circle(cx - 58, cy - 98, 11, (250, 176, 52))
    circle(cx + 62, cy - 92, 19, WHITE)
    ring(cx + 62, cy - 92, 10, 6, PINK)
    for dx, dy in [(-16, -104), (24, -98), (86, -84)]:
        ring(cx + dx, cy + dy, 8, 5, (92, 190, 96))


def chopsticks_and_noodles():
    # lifted noodle bundle hanging from the chopstick tips
    tip = (668, 512)
    for i, dx in enumerate((-38, -18, 2, 22, 40)):
        noodle_strand([(tip[0] + dx, tip[1] + 6),
                       (tip[0] + dx - 26, tip[1] + 96),
                       (tip[0] + dx + 30, tip[1] + 150),
                       (742 + dx, 646)], 12)
    # the hero strand: from bundle straight into the slurping mouth
    noodle_strand([(652, 540), (612, 486), (566, 540), (512, 518)], 15)
    noodle_strand([(664, 556), (624, 512), (578, 556), (516, 530)], 11)
    # chopsticks (drawn over noodles, under paw fingers)
    capsule(806, 452, 668, 520, 15, INK)
    capsule(806, 452, 668, 520, 10, (150, 96, 52))
    capsule(826, 492, 682, 542, 15, INK)
    capsule(826, 492, 682, 542, 10, (176, 118, 64))
    capsule(806, 452, 772, 468, 12, RED)
    capsule(826, 492, 794, 504, 12, RED)


def floating_bits():
    # escaped noodle looping into one clean heart above the helmet:
    # a single strand rises from the cup, traces the heart, and ends
    # at its bottom point.
    noodle_strand([(706, 642), (776, 440), (726, 258), (624, 196)], 12)
    heart = [((624, 196), (648, 116), (560, 84), (512, 150)),
             ((512, 150), (464, 84), (376, 116), (400, 196)),
             ((400, 196), (420, 262), (478, 286), (512, 308)),
             ((512, 308), (546, 286), (604, 262), (624, 196))]
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 17, NOODLE_D)
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 12, NOODLE)
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 4, (255, 232, 160), 0.8)
    # soup droplets: glossy spheres drifting
    for (x, y, r) in [(150, 430, 20), (238, 330, 13), (880, 560, 17),
                      (928, 660, 12), (612, 420, 11), (120, 620, 12),
                      (842, 300, 10), (300, 150, 11)]:
        circle(x, y, r, (232, 140, 56), 0.92)
        circle(x - r * 0.35, y - r * 0.35, r * 0.32, (255, 236, 190), 0.95)
    # drifting toppings
    ellipse(150, 250, 40, 28, WHITE, 1.0, None, 0.5)      # egg half
    circle(150, 250, 16, (250, 176, 52))
    circle(144, 244, 5, (255, 220, 140))
    circle(930, 596, 27, WHITE)                            # narutomaki
    ring(930, 596, 15, 8, PINK)
    ring(930, 596, 6, 5, (232, 110, 130))
    for (x, y) in [(148, 148), (888, 772), (168, 764), (96, 356)]:
        ring(x, y, 13, 7, (92, 190, 96))                   # spring onion
    # motion arcs by the kicking boots
    ring(250, 920, 84, 7, (170, 205, 255), 0.55, 2.4, 3.6)
    ring(700, 910, 84, 7, (170, 205, 255), 0.55, 5.6, 0.7)
    # sparkle stars
    for (x, y, r) in [(330, 96, 20), (934, 170, 24), (96, 520, 16),
                      (640, 96, 15)]:
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                 (x + r * 0.28, y + r * 0.28), (x, y + r),
                 (x - r * 0.28, y + r * 0.28), (x - r, y),
                 (x - r * 0.28, y - r * 0.28)], (255, 238, 170), 0.95)


def vignette():
    for yi in range(CW):
        y = yi / S
        for xi in range(0, CW, 2):
            x = xi / S
            d = math.hypot(x - 512, y - 512) / 724.0
            if d > 0.72:
                a = min(0.34, (d - 0.72) * 0.9)
                i = (yi * CW + xi) * 3
                blend(i, (6, 10, 30), a)
                blend(i + 3, (6, 10, 30), a)


def render():
    background()
    porthole()
    corgi_body()
    corgi_head()
    helmet()
    ramen()
    corgi_arms()
    chopsticks_and_noodles()
    paw_grip()
    floating_bits()
    vignette()


def write_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        r0 = (2 * y) * CW * 3
        r1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            for c in range(3):
                raw.append((buf[i0 + c] + buf[i0 + 3 + c]
                            + buf[i1 + c] + buf[i1 + 3 + c] + 2) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    render()
    write_png(os.environ.get("ENTRY_OUT", "/output/entry.png"))
