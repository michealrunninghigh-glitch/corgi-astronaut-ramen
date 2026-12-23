#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

Pure-stdlib procedural illustration, rasterised at 2x and box-downsampled
to a 1024x1024 PNG at /output/entry.png. Deterministic: fixed LCG seeds,
no clock, no external assets.

Composition (chosen from three rendered variants, then iterated):
a big cheerful corgi head in a glass helmet, tiny suit body kicking
below, chopsticks raised over a floating ramen cup, one long glossy
noodle stretching into its slurping mouth and one escaped strand
looping into a heart inside the big porthole over Earth. One glance
reads: dog + spacesuit + window/Earth + ramen.
"""
import math
import os
import struct
import zlib

W = 1024
S = 2
CW = W * S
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


def ellipse(cx, cy, rx, ry, col, a=1.0, clip=None, rot=0.0):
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
                s0, e0 = a0 % 6.283185307, a1 % 6.283185307
                inside = True if a1 - a0 >= 6.2831 else (
                    (s0 <= ang <= e0) if s0 <= e0 else (ang >= s0 or ang <= e0))
                if inside:
                    if clip is not None:
                        dx, dy = xi / S - clip[0], yi / S - clip[1]
                        if dx * dx + dy * dy > clip[2] * clip[2]:
                            continue
                    blend((row + xi) * 3, col, a)


def polygon(pts, col, a=1.0, clip=None):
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
                    dx, dy = xi / S - clip[0], y - clip[1]
                    if dx * dx + dy * dy > clip[2] * clip[2]:
                        continue
                blend((row + xi) * 3, col, a)


def capsule(x1, y1, x2, y2, wdt, col, a=1.0):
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


def bezier(p0, p1, p2, p3, wdt, col, a=1.0, steps=56):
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
    polygon([(cx - w / 2 + r, cy - h / 2), (cx + w / 2 - r, cy - h / 2),
             (cx + w / 2, cy - h / 2 + r), (cx + w / 2, cy + h / 2 - r),
             (cx + w / 2 - r, cy + h / 2), (cx - w / 2 + r, cy + h / 2),
             (cx - w / 2, cy + h / 2 - r), (cx - w / 2, cy - h / 2 + r)], col, a)
    for sx in (-1, 1):
        for sy in (-1, 1):
            circle(cx + sx * (w / 2 - r), cy + sy * (h / 2 - r), r, col, a)


# palette
INK = (38, 30, 58)
WALL_T, WALL_B = (24, 34, 74), (52, 58, 110)
STEEL = (168, 184, 208)
STEEL_D = (96, 112, 146)
BRASS = (240, 182, 88)
ORANGE = (242, 150, 64)
ORANGE_L = (252, 182, 104)
ORANGE_D = (208, 108, 36)
CREAM = (255, 244, 224)
WHITE = (252, 252, 255)
SUIT_SH = (198, 210, 232)
PINK = (246, 152, 160)
RED = (218, 60, 64)
NOODLE = (252, 208, 108)
NOODLE_D = (228, 168, 64)
BROTH = (198, 106, 44)


def background():
    for yi in range(CW):
        t = yi / CW
        col = tuple(clamp(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t)
                    for i in range(3))
        buf[yi * CW * 3:(yi + 1) * CW * 3] = bytes(col) * CW
    # warm cabin glow upper-left, cool fill lower-right
    for (gx, gy, gr, col, a) in [(180, 120, 460, (255, 190, 110), 0.10),
                                  (900, 940, 500, (90, 140, 255), 0.10)]:
        for k in range(5, 0, -1):
            ellipse(gx, gy, gr * k / 5, gr * 0.8 * k / 5, col, a / 3)
    # faint rivet columns only; no grid lines competing with the scene
    for x in (64, 960):
        for y in range(48, 1000, 128):
            circle(x, y, 6, STEEL_D, 0.7)
            circle(x - 2, y - 2, 2, STEEL, 0.9)


def porthole(cx, cy, r):
    clip = (cx, cy, r - 30)
    circle(cx, cy + 10, r + 18, (10, 14, 36), 0.55)      # drop shadow
    circle(cx, cy, r + 14, INK)
    circle(cx, cy, r, STEEL_D)
    circle(cx, cy, r - 16, STEEL)
    circle(cx, cy, r - 30, (8, 16, 46))                  # space
    seed = 987654
    for _ in range(110):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = cx - r + seed % (2 * r)
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = cy - r + seed % int(r * 1.15)
        if (x - cx) ** 2 + (y - cy) ** 2 < (r - 48) ** 2:
            circle(x, y, 2.0 + (seed % 3) * 0.7, WHITE, 0.85)
    # Earth: vivid limb filling the lower half of the window
    ex, ey, er = cx + r * 0.10, cy + r * 1.02, r * 1.18
    circle(ex, ey, er, (38, 108, 212), 1.0, clip)
    circle(ex - er * 0.28, ey - er * 0.30, er * 0.82, (74, 156, 238), 0.5, clip)
    land = (76, 178, 104)
    # irregular continent clusters: overlapping lobes of varied size
    for (fx, fy, fr, rot) in [(-0.56, -0.64, 0.20, -0.5), (-0.40, -0.72, 0.13, 0.3),
                              (-0.34, -0.54, 0.11, -0.2), (0.02, -0.78, 0.17, 0.4),
                              (0.16, -0.66, 0.10, -0.4), (0.46, -0.60, 0.19, 0.55),
                              (0.60, -0.46, 0.11, 0.2), (-0.22, -0.38, 0.15, -0.15),
                              (0.28, -0.34, 0.14, -0.5)]:
        lx, ly = ex + fx * er, ey + fy * er
        ellipse(lx, ly, fr * er, fr * er * 0.62, land, 0.95, clip, rot)
        ellipse(lx + fr * er * 0.55, ly + fr * er * 0.28, fr * er * 0.62,
                fr * er * 0.42, land, 0.95, clip, rot + 0.5)
        ellipse(lx - fr * er * 0.45, ly - fr * er * 0.22, fr * er * 0.55,
                fr * er * 0.36, (122, 208, 132), 0.85, clip, rot - 0.4)
    # cloud puffs: small clustered ellipses
    for (fx, fy) in [(-0.48, -0.86), (0.22, -0.86), (-0.14, -0.56), (0.54, -0.38)]:
        for (ox, oy, orr) in [(-0.10, 0.0, 0.075), (0.0, -0.025, 0.095),
                              (0.11, 0.005, 0.07)]:
            ellipse(ex + (fx + ox) * er, ey + (fy + oy) * er, orr * er,
                    orr * er * 0.42, WHITE, 0.75, clip, -0.08)
    ring(ex, ey, er - 5, 12, (156, 224, 255), 0.95, 0.0, 6.2832, clip)
    ring(ex, ey, er + 7, 16, (110, 190, 255), 0.30, 0.0, 6.2832, clip)
    # glass sheen + rim highlight + bolts
    ellipse(cx - r * 0.42, cy - r * 0.52, r * 0.48, r * 0.17, WHITE, 0.10, clip, -0.6)
    ring(cx, cy, r - 8, 6, (222, 234, 250), 0.85, 3.5, 5.7)
    for k in range(12):
        ang = k * math.pi / 6 + 0.13
        bx, by = cx + (r - 8) * math.cos(ang), cy + (r - 8) * math.sin(ang)
        circle(bx, by, 9, STEEL_D)
        circle(bx - 3, by - 3, 3, (226, 236, 250))


def paw(x, y, s=1.0):
    for dx, dy in [(-27, -22), (0, -34), (27, -20)]:
        circle(x + dx * s, y + dy * s, 19 * s, INK)
    circle(x, y, 44 * s, INK)
    circle(x, y, 40 * s, ORANGE)
    for dx, dy in [(-27, -22), (0, -34), (27, -20)]:
        circle(x + dx * s, y + dy * s, 15 * s, ORANGE)
        circle(x + dx * s, y + dy * s, 7 * s, PINK)
    ellipse(x, y + 12 * s, 19 * s, 14 * s, PINK)


def arm(sx, sy, px, py):
    capsule(sx, sy, px, py, 88, INK)
    capsule(sx, sy, px, py, 78, WHITE)
    capsule(sx, sy, (sx + px) / 2, (sy + py) / 2, 78, SUIT_SH, 0.30)
    ring(px, py, 46, 10, ORANGE_D)          # cuff stripe


def corgi_body(bx, by):
    """Suit torso centred (bx, by); head sits above it."""
    # tail wagging out to the left, cream tip
    bezier((bx - 170, by + 90), (bx - 290, by + 120),
           (bx - 330, by + 20), (bx - 292, by - 52), 62, INK)
    bezier((bx - 170, by + 90), (bx - 290, by + 120),
           (bx - 330, by + 20), (bx - 292, by - 52), 52, ORANGE)
    circle(bx - 292, by - 52, 30, CREAM)
    # backpack peeking behind the left shoulder
    rrect(bx - 212, by - 30, 116, 252, 40, INK)
    rrect(bx - 212, by - 30, 104, 240, 36, (204, 88, 72))
    rrect(bx - 212, by - 30, 80, 216, 28, (226, 114, 90))
    circle(bx - 212, by - 104, 19, BRASS)
    rrect(bx - 212, by + 24, 56, 68, 12, CREAM, 0.92)
    # short kicking legs + red boots (zero-g paddle, asymmetric)
    capsule(bx - 96, by + 150, bx - 168, by + 258, 94, INK)
    capsule(bx - 96, by + 150, bx - 168, by + 258, 84, WHITE)
    ellipse(bx - 188, by + 278, 64, 37, INK, 1.0, None, -0.4)
    ellipse(bx - 188, by + 274, 58, 32, RED, 1.0, None, -0.4)
    ellipse(bx - 196, by + 262, 50, 18, (242, 116, 108), 1.0, None, -0.4)
    capsule(bx + 104, by + 148, bx + 196, by + 232, 94, INK)
    capsule(bx + 104, by + 148, bx + 196, by + 232, 84, WHITE)
    ellipse(bx + 222, by + 248, 64, 37, INK, 1.0, None, 0.35)
    ellipse(bx + 222, by + 244, 58, 32, RED, 1.0, None, 0.35)
    ellipse(bx + 214, by + 232, 50, 18, (242, 116, 108), 1.0, None, 0.35)
    # plump but clearly smaller than the head
    ellipse(bx, by, 222, 204, INK)
    ellipse(bx, by - 4, 214, 196, WHITE)
    ellipse(bx + 30, by + 74, 196, 132, SUIT_SH, 0.42)
    ellipse(bx - 66, by - 76, 138, 104, WHITE, 0.92)
    # belly + chest control panel
    ellipse(bx, by + 44, 130, 116, (240, 246, 253))
    rrect(bx, by - 6, 152, 98, 22, INK)
    rrect(bx, by - 10, 142, 88, 18, (62, 78, 112))
    circle(bx - 46, by - 28, 16, RED)
    circle(bx, by - 28, 16, (86, 204, 124))
    circle(bx + 46, by - 28, 16, BRASS)
    for i, c in enumerate([(122, 204, 255), (255, 222, 122), (152, 242, 182)]):
        rrect(bx - 38 + i * 38, by + 14, 28, 13, 5, c)
    # mission patch: ramen planet
    circle(bx - 128, by + 72, 37, (36, 68, 140))
    ring(bx - 128, by + 72, 37, 6, BRASS)
    ellipse(bx - 128, by + 78, 22, 10, NOODLE)
    capsule(bx - 140, by + 64, bx - 112, by + 50, 5, CREAM)
    capsule(bx - 134, by + 68, bx - 106, by + 56, 5, CREAM)
    # pocket, zipper, belt
    rrect(bx + 118, by + 84, 76, 54, 14, (228, 238, 250))
    rrect(bx + 118, by + 72, 76, 20, 9, SUIT_SH)
    bezier((bx, by + 58), (bx, by + 92), (bx, by + 108), (bx, by + 124),
           7, STEEL_D, 0.7)
    capsule(bx - 92, by + 132, bx + 92, by + 132, 28, ORANGE_D)
    capsule(bx - 92, by + 125, bx + 92, by + 125, 10, BRASS)
    rrect(bx, by + 132, 56, 36, 9, STEEL_D)
    rrect(bx, by + 132, 40, 22, 6, BRASS)
    # suit seams so the white belly is not a blank shell
    ring(bx, by + 20, 196, 5, SUIT_SH, 0.65, 0.5, 2.65)
    bezier((bx - 168, by + 96), (bx - 120, by + 140), (bx - 70, by + 156),
           (bx - 30, by + 158), 6, SUIT_SH, 0.8)
    bezier((bx + 168, by + 96), (bx + 120, by + 140), (bx + 70, by + 156),
           (bx + 30, by + 158), 6, SUIT_SH, 0.8)


def corgi_head(cx, cy, look=(14, -6)):
    """Big cheerful head; returns the slurping-mouth point."""
    # ears: tall corgi triangles with rounded tips, inside the helmet
    for sgn in (-1, 1):
        ex = cx + sgn * 172
        polygon([(ex - sgn * 84, cy - 92), (ex + sgn * 26, cy - 282),
                 (ex + sgn * 100, cy - 62)], INK)
        polygon([(ex - sgn * 72, cy - 96), (ex + sgn * 24, cy - 258),
                 (ex + sgn * 86, cy - 70)], ORANGE)
        polygon([(ex - sgn * 34, cy - 108), (ex + sgn * 22, cy - 214),
                 (ex + sgn * 56, cy - 92)], PINK)
    ellipse(cx, cy, 226, 204, INK)
    ellipse(cx, cy, 218, 196, ORANGE)
    ellipse(cx - 64, cy - 76, 152, 112, ORANGE_L, 0.85)
    # white blaze + muzzle
    ellipse(cx + 6, cy - 104, 60, 102, CREAM)
    ellipse(cx + 14, cy + 88, 142, 104, CREAM)
    ellipse(cx - 122, cy + 62, 76, 74, (250, 198, 132), 0.85)
    ellipse(cx + 136, cy + 62, 72, 70, (250, 198, 132), 0.85)
    ellipse(cx - 156, cy + 70, 44, 27, PINK, 0.8)      # blush
    ellipse(cx + 162, cy + 70, 40, 25, PINK, 0.8)
    # eyes glancing toward the noodles, raised happy brows
    for sgn in (-1, 1):
        ex, ey = cx + sgn * 98, cy - 22
        ellipse(ex, ey, 32, 42, INK)
        ellipse(ex + look[0] * 0.4, ey + look[1] * 0.4, 25, 34, (56, 36, 42))
        circle(ex + look[0] + 4, ey + look[1] - 14, 11, WHITE)
        circle(ex + look[0] - 8, ey + look[1] + 14, 5.5, WHITE, 0.9)
        bezier((ex - 38, ey - 62), (ex - 12, ey - 82),
               (ex + 24, ey - 80), (ex + 42, ey - 56), 12, ORANGE_D)
    # nose + wide-open slurping mouth with tongue
    ellipse(cx + 42, cy + 48, 47, 32, INK)
    ellipse(cx + 28, cy + 37, 17, 9, (128, 108, 128))
    mx, my = cx + 86, cy + 122
    ellipse(mx, my, 40, 46, (110, 36, 48))
    ellipse(mx, my + 18, 29, 27, (204, 92, 104))
    ellipse(mx - 8, my + 26, 16, 12, (232, 140, 148))
    bezier((cx - 66, cy + 104), (cx - 26, cy + 138),
           (cx + 16, cy + 138), (cx + 44, cy + 116), 11, INK)
    for dx, dy in [(-128, 98), (-102, 114), (-148, 118), (168, 104)]:
        circle(cx + dx, cy + dy, 4.5, ORANGE_D, 0.8)
    return (mx + 18, my - 16)


def helmet(cx, cy, r):
    """Glass dome rim + sheen over the head, collar at the neck."""
    ring(cx, cy, r, 15, STEEL, 0.95)
    ring(cx, cy, r - 11, 5, (228, 240, 254), 0.9, 2.7, 5.9)
    ellipse(cx - r * 0.52, cy - r * 0.72, r * 0.27, r * 0.085,
            WHITE, 0.16, None, -0.65)
    ellipse(cx - r * 0.68, cy - r * 0.52, r * 0.13, r * 0.045,
            WHITE, 0.13, None, -0.65)
    ellipse(cx, cy + r * 0.86, r * 0.66, 36, INK)
    ellipse(cx, cy + r * 0.845, r * 0.63, 31, STEEL)
    ellipse(cx, cy + r * 0.83, r * 0.58, 24, (210, 224, 242))
    for k in range(9):
        ang = math.pi * (0.12 + 0.095 * k)
        circle(cx + r * 0.60 * math.cos(ang),
               cy + r * 0.845 + 27 * math.sin(ang), 7, STEEL_D)


def noodle(pts, wdt=13):
    bezier(pts[0], pts[1], pts[2], pts[3], wdt + 6, NOODLE_D)
    bezier(pts[0], pts[1], pts[2], pts[3], wdt, NOODLE)
    bezier(pts[0], pts[1], pts[2], pts[3], max(3, wdt // 3),
           (255, 234, 164), 0.85)


def ramen_cup(cx, cy, s=1.0, tilt=0.0):
    """Instant-ramen cup, lid peeling back; returns broth centre."""
    def P(x, y):
        c, sn = math.cos(tilt), math.sin(tilt)
        return (cx + (x * c - y * sn) * s, cy + (x * sn + y * c) * s)
    # peeled foil lid flapping behind the rim
    polygon([P(-118, -84), P(-196, -168), P(-96, -196), P(-18, -104)], INK)
    polygon([P(-112, -86), P(-184, -160), P(-96, -184), P(-26, -102)],
            (226, 232, 242))
    polygon([P(-112, -86), P(-150, -132), P(-96, -184), P(-60, -96)],
            (188, 200, 220))
    # cup body
    polygon([P(-132, -80), P(132, -80), P(94, 124), P(-90, 124)], INK)
    polygon([P(-124, -76), P(124, -76), P(88, 116), P(-84, 116)], RED)
    polygon([P(-124, -76), P(-34, -76), P(-38, 116), P(-84, 116)],
            (240, 100, 94))
    polygon([P(60, -76), P(124, -76), P(88, 116), P(52, 116)],
            (188, 44, 52), 0.55)
    # cream label band + swirl emblem
    polygon([P(-112, -8), P(112, -8), P(102, 56), P(-100, 56)], CREAM)
    lx, ly = P(0, 24)
    ring(lx, ly, 31 * s, 10 * s, RED)
    ring(lx, ly, 17 * s, 8 * s, ORANGE)
    circle(lx, ly, 6 * s, RED)
    for dx in (-76, 76):
        a, b = P(dx, 2), P(dx, 44)
        capsule(a[0], a[1], b[0], b[1], 9 * s, RED, 0.85)
    # broth + noodle nest + toppings
    bx, by = P(0, -84)
    ellipse(bx, by, 130 * s, 36 * s, INK, 1.0, None, tilt)
    ellipse(bx, by - 3 * s, 123 * s, 32 * s, BROTH, 1.0, None, tilt)
    ellipse(bx, by - 7 * s, 106 * s, 25 * s, (228, 144, 64), 1.0, None, tilt)
    for i in range(7):
        yy = -102 + i * 7
        noodle([P(-94, yy), P(-40, yy - 15), P(42, yy + 12), P(94, yy - 6)],
               max(6, int(9 * s)))
    exx, eyy = P(-60, -98)
    ellipse(exx, eyy, 31 * s, 18 * s, WHITE, 1.0, None, tilt)
    circle(exx, eyy - 2 * s, 12 * s, (252, 178, 52))
    nx, ny = P(64, -94)
    circle(nx, ny, 20 * s, WHITE)
    ring(nx, ny, 11 * s, 6 * s, PINK)
    for dx, dy in [(-14, -106), (26, -100), (90, -86)]:
        gx, gy = P(dx, dy)
        ring(gx, gy, 8 * s, 5 * s, (92, 192, 96))
    return P(0, -96)


def chopsticks(tip, grip):
    """Two long sticks from grip past the tip; drawn over noodles.
    The butt ends stick well clear of the paw so the sticks read at
    thumbnail size."""
    for (ox, oy, col) in [(66, -118, (122, 74, 38)), (124, -72, (152, 98, 52))]:
        end = (grip[0] + ox, grip[1] + oy)
        capsule(end[0], end[1], tip[0], tip[1], 19, INK)
        capsule(end[0], end[1], tip[0], tip[1], 12, col)
        capsule(end[0], end[1], end[0] - 26, end[1] + 34, 15, RED)


def droplet(x, y, r):
    circle(x, y, r, (234, 142, 56), 0.94)
    circle(x - r * 0.36, y - r * 0.36, r * 0.34, (255, 238, 192), 0.95)
    ring(x, y, r - 2, 3, (255, 196, 110), 0.6, 3.4, 5.4)


def floating_bits(points):
    for (x, y, r) in points:
        droplet(x, y, r)


def sparkles(points):
    for (x, y, r) in points:
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                 (x + r * 0.28, y + r * 0.28), (x, y + r),
                 (x - r * 0.28, y + r * 0.28), (x - r, y),
                 (x - r * 0.28, y - r * 0.28)], (255, 240, 176), 0.95)


def steam(x, y):
    for dx in (-34, 0, 34):
        bezier((x + dx, y), (x + dx - 16, y - 34), (x + dx + 16, y - 58),
               (x + dx, y - 92), 9, WHITE, 0.35)


# ---- three composition variants; B is the shipped scene ----
def scene_a():
    background()
    porthole(716, 336, 288)
    corgi_body(404, 716)
    mouth = corgi_head(404, 402, look=(20, -8))
    helmet(404, 386, 296)
    arm(252, 652, 168, 512)
    paw(160, 492)
    arm(556, 680, 692, 512)
    broth = ramen_cup(788, 726, 1.0, -0.10)
    for dx in (-36, -14, 8, 30):
        noodle([(672 + dx, 516), (660 + dx, 606), (706 + dx, 640),
                (broth[0] + dx, broth[1] + 8)], 12)
    noodle([(664, 528), (606, 478), (556, 532), mouth], 16)
    noodle([(678, 544), (624, 506), (578, 550), (mouth[0] + 2, mouth[1] + 20)], 11)
    # escaped strand drifts up in a wave and loops into a heart
    noodle([(848, 636), (902, 540), (856, 448), (888, 356)], 11)
    noodle([(888, 356), (912, 288), (862, 252), (806, 238)], 11)
    heart = [((806, 238), (820, 186), (764, 164), (738, 202)),
             ((738, 202), (712, 164), (656, 186), (670, 238)),
             ((670, 238), (680, 280), (716, 298), (738, 314)),
             ((738, 314), (760, 298), (796, 280), (806, 238))]
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 16, NOODLE_D)
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 11, NOODLE)
    chopsticks((660, 522), (706, 492))
    paw(714, 486)
    floating_bits([(140, 420, 18), (876, 556, 15), (120, 636, 12),
                   (612, 404, 11), (724, 592, 10), (916, 664, 12),
                   (540, 452, 9), (576, 586, 8)])
    ellipse(116, 166, 40, 27, WHITE, 1.0, None, 0.5)     # egg half
    circle(116, 166, 16, (252, 178, 52))
    circle(110, 160, 5, (255, 222, 142))
    circle(922, 742, 25, WHITE)                          # narutomaki
    ring(922, 742, 14, 7, PINK)
    ring(922, 742, 5, 4, (232, 110, 130))
    ring(206, 918, 86, 7, (176, 210, 255), 0.55, 2.4, 3.6)
    ring(636, 900, 86, 7, (176, 210, 255), 0.55, 5.6, 0.7)
    sparkles([(312, 92, 19), (936, 158, 22), (92, 540, 15)])


def scene_c():
    background()
    porthole(512, 430, 428)
    corgi_body(512, 742)
    mouth = corgi_head(512, 408)
    helmet(512, 392, 300)
    arm(360, 690, 392, 806)
    arm(664, 690, 632, 806)
    broth = ramen_cup(512, 852, 1.05, 0.0)
    paw(388, 812)
    paw(636, 812)
    for dx in (-40, -16, 8, 32):
        noodle([(broth[0] + dx, broth[1]), (broth[0] + dx - 30, 640),
                (mouth[0] - 60 + dx, 600), mouth], 12)
    chopsticks((640, 700), (648, 756))
    floating_bits([(150, 300, 16), (874, 300, 16), (196, 640, 12),
                   (828, 640, 12)])
    sparkles([(150, 150, 20), (874, 150, 20)])


def scene_b():
    """Shipped: the cup escapes up-right; the corgi drifts after it."""
    background()
    porthole(700, 372, 330)
    # soft contact shadow under the drifting dog
    ellipse(392, 930, 300, 46, (8, 12, 34), 0.35)
    corgi_body(386, 700)
    mouth = corgi_head(398, 398, look=(16, -10))
    helmet(398, 382, 298)
    # left paw paddling in the air
    arm(240, 640, 142, 500)
    paw(134, 478)
    # right arm stretched high, gripping chopsticks near the cup
    arm(544, 648, 664, 430)
    broth = ramen_cup(822, 300, 0.94, 0.30)
    steam(806, 168)
    # noodles spilling from the escaping cup down to the stick tips
    tip = (688, 404)
    for dx in (-34, -12, 10, 32):
        noodle([(broth[0] - 30 + dx, broth[1] + 16),
                (broth[0] - 96 + dx, broth[1] + 92),
                (tip[0] - 18 + dx, tip[1] - 58),
                (tip[0] + dx, tip[1] + 14)], 12)
    # hero strand: one long glossy noodle from the bundle into the mouth
    noodle([(676, 428), (596, 402), (566, 486), mouth], 16)
    noodle([(688, 446), (618, 430), (584, 506), (mouth[0] + 4, mouth[1] + 18)], 11)
    # one escaped strand loops into a small heart, clear of the face
    noodle([(742, 392), (700, 500), (640, 560), (586, 596)], 11)
    heart = [((586, 596), (596, 548), (548, 530), (524, 566)),
             ((524, 566), (500, 530), (452, 548), (462, 596)),
             ((462, 596), (472, 634), (502, 650), (524, 664)),
             ((524, 664), (546, 650), (576, 634), (586, 596))]
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 16, NOODLE_D)
    for seg in heart:
        bezier(seg[0], seg[1], seg[2], seg[3], 11, NOODLE)
    chopsticks(tip, (676, 418))
    paw(684, 412)
    # zero-g comedy trail: droplets + toppings drifting off the cup
    floating_bits([(724, 520, 17), (636, 612, 12), (902, 470, 15),
                   (948, 586, 11), (148, 356, 15), (104, 640, 11),
                   (560, 250, 11), (330, 128, 12)])
    ellipse(196, 238, 42, 29, WHITE, 1.0, None, 0.5)     # egg half
    circle(196, 238, 17, (252, 178, 52))
    circle(190, 232, 5, (255, 222, 142))
    circle(936, 700, 28, WHITE)                          # narutomaki
    ring(936, 700, 16, 8, PINK)
    ring(936, 700, 6, 5, (232, 110, 130))
    for (x, y) in [(120, 150), (884, 806), (150, 820)]:
        ring(x, y, 13, 7, (92, 192, 96))
    # motion arcs by the kicking boots
    ring(196, 918, 86, 7, (176, 210, 255), 0.55, 2.4, 3.6)
    ring(650, 896, 86, 7, (176, 210, 255), 0.55, 5.6, 0.7)
    sparkles([(300, 84, 19), (952, 140, 23), (84, 520, 15)])


def vignette():
    for yi in range(CW):
        y = yi / S
        for xi in range(0, CW, 2):
            x = xi / S
            d = math.hypot(x - 512, y - 512) / 724.0
            if d > 0.74:
                a = min(0.30, (d - 0.74) * 0.85)
                i = (yi * CW + xi) * 3
                blend(i, (6, 10, 30), a)
                blend(i + 3, (6, 10, 30), a)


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
    {"a": scene_a, "b": scene_b, "c": scene_c}[
        os.environ.get("CORGI_SCHEME", "a")]()
    vignette()
    write_png(os.environ.get("ENTRY_OUT", "/output/entry.png"))
