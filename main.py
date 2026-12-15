#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A wordless cartoon: a golden retriever denies everything.

Pure standard library. Deterministic. Writes picture.png (1600x1200)
into MAKEFUN_OUTPUT_DIR (default /output).
"""
import math
import os
import random
import struct
import zlib

W, H = 1600, 1200


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, col):
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, col):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, x0, x1, col)

    def vgrad(self, y0, y1, top, bot):
        for y in range(int(y0), int(y1) + 1):
            self.span(y, 0, W - 1, mix(top, bot, (y - y0) / max(1, y1 - y0)))

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        ca, sa = math.cos(rot), math.sin(rot)
        ext = math.hypot(rx, ry) + 2
        for y in range(int(cy - ext), int(cy + ext) + 1):
            if y < 0 or y >= H:
                continue
            dy = y - cy
            run = None
            for x in range(int(cx - ext), int(cx + ext) + 2):
                dx = x - cx
                u = (dx * ca + dy * sa) / rx
                v = (-dx * sa + dy * ca) / ry
                now = u * u + v * v <= 1.0
                if now and run is None:
                    run = x
                elif not now and run is not None:
                    self.span(y, run, x - 1, col); run = None

    def ring(self, cx, cy, rx, ry, width, col, rot=0.0, a0=0.0, a1=math.tau):
        steps = max(24, int(max(rx, ry) * 2.2))
        ca, sa = math.cos(rot), math.sin(rot)
        prev = None
        for i in range(steps + 1):
            t = a0 + (a1 - a0) * i / steps
            ex, ey = rx * math.cos(t), ry * math.sin(t)
            p = (cx + ex * ca - ey * sa, cy + ex * sa + ey * ca)
            if prev:
                self.line(prev[0], prev[1], p[0], p[1], width, col)
            prev = p

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]; x2, y2 = pts[(i + 1) % n]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, math.ceil(nodes[i]), math.floor(nodes[i + 1]), col)

    def line(self, x1, y1, x2, y2, width, col):
        r = width / 2.0
        xlo, xhi = int(min(x1, x2) - r - 1), int(max(x1, x2) + r + 1)
        ylo, yhi = int(min(y1, y2) - r - 1), int(max(y1, y2) + r + 1)
        dx, dy = x2 - x1, y2 - y1
        L2 = dx * dx + dy * dy or 1.0
        for y in range(ylo, yhi + 1):
            if y < 0 or y >= H:
                continue
            run = None
            for x in range(xlo, xhi + 2):
                t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / L2))
                now = (x - (x1 + t * dx)) ** 2 + (y - (y1 + t * dy)) ** 2 <= r * r
                if now and run is None:
                    run = x
                elif not now and run is not None:
                    self.span(y, run, x - 1, col); run = None

    def polyline(self, pts, width, col, close=False):
        seq = list(pts) + ([pts[0]] if close else [])
        for a, b in zip(seq, seq[1:]):
            self.line(a[0], a[1], b[0], b[1], width, col)
        for p in pts:
            self.ellipse(p[0], p[1], width / 2, width / 2, col)

    def rrect(self, x0, y0, x1, y1, r, col):
        self.rect(x0 + r, y0, x1 - r, y1, col)
        self.rect(x0, y0 + r, x1, y1 - r, col)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.ellipse(cx, cy, r, r, col)

    def rrect_outline(self, x0, y0, x1, y1, r, width, col):
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -math.pi / 2), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, math.pi / 2), (x0 + r, y0 + r, math.pi)):
            for i in range(13):
                t = a0 + (math.pi / 2) * i / 12
                pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
        self.polyline(pts, width, col, close=True)

    def dashed(self, pts, width, col, dash=16, gap=11):
        for a, b in zip(pts, pts[1:]):
            d = math.hypot(b[0] - a[0], b[1] - a[1])
            s = 0.0
            while s < d:
                e = min(d, s + dash)
                self.line(a[0] + (b[0] - a[0]) * s / d, a[1] + (b[1] - a[1]) * s / d,
                          a[0] + (b[0] - a[0]) * e / d, a[1] + (b[1] - a[1]) * e / d,
                          width, col)
                s = e + gap


INK = (58, 42, 34)
WALL_T, WALL_B = (247, 233, 205), (238, 214, 176)
FLOOR_T, FLOOR_B = (176, 124, 82), (140, 92, 58)
TEAL, TEAL_D, TEAL_XD = (24, 128, 130), (16, 96, 102), (10, 68, 76)
TEAL_L = (52, 158, 156)
CREAM, CREAM_D, CREAM_S = (252, 244, 222), (236, 219, 182), (214, 190, 148)
GOLD, GOLD_D, GOLD_L = (222, 158, 74), (186, 118, 48), (243, 196, 118)
MUZZLE = (250, 226, 178)


def fluff(c, cx, cy, r, rng, shadow=True):
    """Stuffing: a cluster of uneven soft lobes, never one neat bubble."""
    lobes = [(0.0, 0.0, 0.8, 0.62)]
    for _ in range(rng.randint(4, 6)):
        a = rng.uniform(0, math.tau)
        d = rng.uniform(0.4, 0.88)
        lobes.append((math.cos(a) * d, math.sin(a) * d * 0.58,
                      rng.uniform(0.36, 0.62), rng.uniform(0.28, 0.5)))
    if shadow:
        for dx, dy, rx, ry in lobes:
            c.ellipse(cx + dx * r + r * 0.14, cy + dy * r + r * 0.20, rx * r, ry * r, CREAM_S)
    for dx, dy, rx, ry in lobes:
        c.ellipse(cx + dx * r, cy + dy * r, rx * r, ry * r, CREAM)
    for _ in range(3):
        a = rng.uniform(0, math.tau)
        x1 = cx + math.cos(a) * r * 0.2; y1 = cy + math.sin(a) * r * 0.16
        c.line(x1, y1, x1 + rng.uniform(-0.4, 0.4) * r, y1 + rng.uniform(-0.18, 0.18) * r,
               max(2.5, r * 0.055), CREAM_D)


def flap(c, pts):
    """Torn upholstery flap with its cream lining showing."""
    c.poly(pts, TEAL_D)
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    inner = []
    for i, p in enumerate(pts):
        k = 0.52 if i % 2 == 0 else 0.3
        inner.append((cx + (p[0] - cx) * k + (10 if i % 2 else -8),
                      cy + (p[1] - cy) * k + (-6 if i % 2 else 9)))
        q = pts[(i + 1) % len(pts)]
        inner.append((cx + ((p[0] + q[0]) / 2 - cx) * 0.68,
                      cy + ((p[1] + q[1]) / 2 - cy) * 0.68))
    c.poly(inner, CREAM_D)
    c.polyline(pts, 5, TEAL_XD, close=True)


def draw():
    c = Canvas()
    rng = random.Random(20261215)

    # ---- room ----
    c.vgrad(0, 900, WALL_T, WALL_B)
    c.vgrad(900, H - 1, FLOOR_T, FLOOR_B)
    c.rect(0, 884, W - 1, 906, (222, 198, 160))
    c.line(0, 884, W, 884, 4, (196, 168, 128))
    for y in range(952, H, 58):
        c.line(0, y, W, y, 3, (120, 78, 48))
    for x in range(90, W, 310):
        c.line(x, 906, x - 70, H, 3, (126, 84, 52))
    c.ellipse(800, 1085, 640, 105, (154, 62, 58))
    c.ellipse(800, 1085, 590, 88, (176, 82, 70))
    c.ring(800, 1085, 545, 74, 5, (222, 170, 110))

    # ---- pictures: the left one knocked crooked ----
    def picture(cx, cy, w, h, ang, sky, hill):
        ca, sa = math.cos(ang), math.sin(ang)
        def T(x, y):
            return (cx + x * ca - y * sa, cy + x * sa + y * ca)
        c.poly([T(-w/2-14, -h/2-8), T(w/2+14, -h/2-8),
                T(w/2+14, h/2+16), T(-w/2-14, h/2+16)], (120, 84, 50))
        c.poly([T(-w/2, -h/2), T(w/2, -h/2), T(w/2, h/2), T(-w/2, h/2)], sky)
        c.poly([T(-w/2, h/2), T(-w/6, -h/8), T(w/5, h/2)], hill)
        c.poly([T(-w/8, h/2), T(w/3, 0), T(w/2, h/2)], mix(hill, (0, 0, 0), 0.18))
        sx, sy = T(-w/3.4, -h/3.2)
        c.ellipse(sx, sy, 26, 26, (250, 205, 92))
    picture(300, 250, 330, 250, 0.135, (176, 216, 228), (96, 158, 110))
    picture(1315, 215, 200, 155, -0.045, (244, 214, 190), (196, 120, 92))

    c.ellipse(800, 1005, 610, 48, (112, 74, 48))          # sofa shadow

    # ---- sofa back ----
    c.rrect(215, 438, 1385, 800, 38, TEAL_D)
    c.rrect(215, 438, 1385, 520, 38, TEAL)
    for (x0, x1) in ((258, 610), (990, 1342)):           # side back cushions
        c.rrect(x0, 468, x1, 742, 58, TEAL)
        c.rrect(x0 + 18, 486, x1 - 18, 724, 46, TEAL_L)
        c.rrect(x0 + 18, 560, x1 - 18, 724, 46, TEAL)
        c.rrect_outline(x0 + 16, 484, x1 - 16, 726, 48, 6, TEAL_D)
        for fx in (0.34, 0.66):
            bx = x0 + (x1 - x0) * fx
            c.polyline([(bx, 520), (bx - 8, 610), (bx, 700)], 5, TEAL_D)
        c.ellipse((x0 + x1) / 2, 612, 12, 9, TEAL_XD)
    c.rrect(622, 486, 978, 740, 56, TEAL_D)              # centre back, slumped
    c.rrect(642, 504, 958, 722, 44, TEAL)
    c.rrect_outline(640, 502, 960, 724, 46, 6, TEAL_XD)

    # ---- arms and legs ----
    for (x0, x1) in ((185, 345), (1255, 1415)):
        c.rrect(x0, 585, x1, 965, 62, TEAL_D)
        c.rrect(x0 + 12, 597, x1 - 12, 800, 52, TEAL)
        c.ellipse((x0 + x1) / 2, 632, (x1 - x0) / 2 - 22, 30, TEAL_L)
        c.rrect_outline(x0 + 14, 610, x1 - 14, 945, 50, 6, TEAL_XD)
    for x in (300, 1245):
        c.poly([(x, 955), (x + 55, 955), (x + 44, 1035), (x + 10, 1035)], (92, 58, 36))

    # ---- seat base; front seam and stitching stay visible ----
    c.rrect(300, 800, 1300, 985, 34, TEAL_D)
    c.rect(300, 800, 1300, 905, TEAL)
    c.line(322, 918, 1278, 918, 6, TEAL_XD)
    c.dashed([(330, 938), (1270, 938)], 5, TEAL_L)
    c.line(322, 962, 1278, 962, 4, TEAL_XD)

    # ---- intact side seat cushions ----
    for (x0, x1) in ((322, 618), (982, 1278)):
        c.poly([(x0, 742), (x1, 742), (x1 + 8, 838), (x0 - 8, 838)], TEAL)
        c.ellipse((x0 + x1) / 2, 750, (x1 - x0) / 2 - 6, 22, mix(TEAL, TEAL_L, 0.55))
        c.line(x0 + 6, 832, x1 - 6, 832, 7, TEAL_D)
        c.dashed([(x0 + 14, 812), (x1 - 14, 812)], 4, TEAL_L, dash=13, gap=9)
        c.line(x0 + 10, 762, x0 + 4, 826, 5, TEAL_D)
        c.line(x1 - 10, 762, x1 - 4, 826, 5, TEAL_D)

    # ---- exploded centre cushion: a wide crater of stuffing ----
    c.poly([(548, 730), (1052, 730), (1070, 852), (530, 852)], TEAL_XD)
    c.ellipse(800, 795, 275, 82, (66, 46, 34))
    c.ellipse(800, 788, 252, 70, CREAM_D)
    for (fx, fy, fr) in ((590, 782, 66), (665, 752, 72), (735, 762, 74),
                         (820, 756, 80), (905, 766, 70), (985, 760, 68),
                         (1025, 800, 58), (700, 822, 56), (800, 820, 66),
                         (895, 822, 58)):
        fluff(c, fx, fy, fr, rng)
    for f in ([(560, 772), (596, 676), (664, 748), (622, 822)],
              [(648, 738), (700, 652), (752, 738), (692, 786)],
              [(852, 738), (912, 656), (962, 750), (900, 792)],
              [(952, 760), (1032, 688), (1052, 800), (972, 832)],
              [(566, 830), (652, 868), (624, 912), (536, 876)],
              [(950, 842), (1046, 868), (1018, 914), (928, 890)]):
        flap(c, f)
    for (tx, ty, s) in ((655, 735, 1), (945, 740, -1), (720, 868, 1), (905, 872, -1)):
        pts = [(tx + s * 26 * math.sin(t / 9.0), ty + t) for t in range(0, 62, 6)]
        c.polyline(pts, 4, CREAM)

    # ================= DOG =================
    c.polyline([(905, 800), (985, 820), (1045, 790)], 46, GOLD_D)   # tail
    c.polyline([(905, 796), (985, 814), (1042, 786)], 30, GOLD)
    c.ellipse(672, 782, 104, 92, GOLD_D, rot=0.5)                   # haunches
    c.ellipse(928, 782, 104, 92, GOLD_D, rot=-0.5)
    c.ellipse(678, 772, 88, 78, GOLD, rot=0.5)
    c.ellipse(922, 772, 88, 78, GOLD, rot=-0.5)
    for px in (588, 1012):                                          # hind paws
        c.ellipse(px, 856, 46, 25, GOLD_L)
        for t in (-22, 0, 22):
            c.line(px + t, 840, px + t, 862, 5, GOLD_D)
    c.poly([(688, 838), (700, 600), (742, 520), (858, 520), (900, 600), (912, 838)], GOLD)
    c.ellipse(800, 640, 112, 150, GOLD)
    c.ellipse(800, 700, 82, 118, MUZZLE)                            # pale chest
    for i in range(2):
        c.ring(800, 648 + i * 58, 52 - i * 6, 38, 5, GOLD_L,
               a0=0.5, a1=math.pi - 0.5)
    for lx in (716, 884):                                           # front legs
        c.rrect(lx - 34, 640, lx + 34, 856, 32, GOLD)
        c.line(lx - 30, 680, lx - 30, 830, 6, GOLD_D)
        c.ellipse(lx, 862, 43, 25, GOLD_L)
        for t in (-20, 0, 20):
            c.line(lx + t, 846, lx + t, 868, 5, GOLD_D)
    flap(c, [(826, 878), (920, 862), (958, 902), (862, 922)])       # under right paw
    c.ellipse(884, 862, 43, 25, GOLD_L)
    for t in (-20, 0, 20):
        c.line(884 + t, 846, 884 + t, 868, 5, GOLD_D)

    c.ellipse(664, 420, 62, 128, GOLD_D, rot=0.28)                  # ears
    c.ellipse(936, 420, 62, 128, GOLD_D, rot=-0.28)
    c.ellipse(672, 428, 42, 100, mix(GOLD_D, GOLD, 0.45), rot=0.28)
    c.ellipse(928, 428, 42, 100, mix(GOLD_D, GOLD, 0.45), rot=-0.28)
    c.ellipse(800, 408, 148, 132, GOLD)                             # head
    c.ellipse(800, 372, 128, 96, mix(GOLD, GOLD_L, 0.35))
    c.ellipse(700, 478, 62, 52, GOLD)
    c.ellipse(900, 478, 62, 52, GOLD)
    c.ellipse(800, 500, 92, 64, MUZZLE)                             # muzzle
    c.ellipse(800, 478, 70, 44, mix(MUZZLE, (255, 255, 255), 0.35))
    c.ellipse(800, 462, 40, 28, (52, 38, 34))                       # nose
    c.ellipse(786, 452, 13, 8, (120, 96, 88))
    fluff(c, 838, 448, 17, rng, shadow=False)                       # speck on nose
    c.line(800, 490, 800, 516, 6, INK)
    c.line(742, 524, 858, 524, 8, INK)                              # dead-straight mouth
    for ex in (722, 878):                                           # half-lidded side glance
        c.ellipse(ex, 404, 34, 30, (255, 252, 246))
        c.ellipse(ex + 20, 409, 14, 16, (40, 30, 26))
        c.ellipse(ex + 24, 402, 5, 6, (255, 255, 255))
        c.poly([(ex - 38, 404), (ex - 30, 376), (ex + 30, 376), (ex + 38, 404),
                (ex + 20, 396), (ex - 20, 396)], GOLD)
        c.line(ex - 36, 402, ex + 36, 402, 7, INK)
    c.line(684, 356, 756, 362, 11, GOLD_D)                          # flat brow
    c.polyline([(836, 344), (880, 326), (922, 340)], 11, GOLD_D)    # raised brow
    fluff(c, 806, 262, 40, rng, shadow=False)                       # tuft on head
    fluff(c, 756, 282, 26, rng, shadow=False)
    for (x1, y1, x2, y2) in ((742, 292, 724, 252), (858, 292, 880, 254),
                             (800, 282, 800, 240)):
        c.line(x1, y1, x2, y2, 7, GOLD_D)

    # ---- front rim of the crater, framing the dog ----
    c.ellipse(578, 800, 58, 36, (66, 46, 34))            # dark hole mouths
    c.ellipse(1022, 800, 58, 36, (66, 46, 34))
    for (fx, fy, fr) in ((588, 756, 60), (1012, 756, 60),
                         (596, 846, 52), (1004, 846, 52), (800, 884, 46)):
        fluff(c, fx, fy, fr, rng)
    for f in ([(540, 858), (612, 820), (642, 862), (676, 838), (652, 902), (566, 912)],
              [(1060, 858), (988, 820), (958, 862), (924, 838), (948, 902), (1034, 912)],
              [(688, 896), (764, 864), (812, 898), (876, 868), (912, 902), (800, 934)]):
        flap(c, f)
    for px in (552, 1048):                               # hind paws, clear of flaps
        c.ellipse(px, 884, 44, 24, GOLD_L)
        for t in (-20, 0, 20):
            c.line(px + t, 868, px + t, 890, 5, GOLD_D)
    for (tx, ty, sgn) in ((630, 884, 1), (972, 884, -1)):
        pts = [(tx + sgn * 24 * math.sin(t / 9.0), ty + t) for t in range(0, 58, 6)]
        c.polyline(pts, 4, CREAM)

    # ---- fluff everywhere: air, sofa, floor ----
    for (fx, fy, fr) in ((420, 330, 30), (520, 210, 24), (1085, 300, 34),
                         (1180, 430, 26), (360, 540, 28), (1245, 610, 30),
                         (610, 150, 22), (990, 160, 26), (470, 660, 24),
                         (1140, 700, 28)):
        fluff(c, fx, fy, fr, rng)
    for (fx, fy, fr) in ((430, 730, 36), (540, 700, 28), (1090, 725, 34),
                         (1190, 695, 26), (262, 640, 30), (1338, 645, 32),
                         (470, 800, 30), (1130, 805, 30)):
        fluff(c, fx, fy, fr, rng)
    for (fx, fy, fr) in ((330, 1015, 44), (520, 1060, 52), (720, 1030, 40),
                         (1010, 1055, 56), (1230, 1010, 46), (1350, 1085, 40),
                         (240, 1105, 38), (880, 1115, 44), (620, 1130, 34),
                         (1150, 1140, 36)):
        fluff(c, fx, fy, fr, rng)
    for _ in range(46):
        x = rng.uniform(180, 1420); y = rng.uniform(140, 1140)
        if 640 < x < 960 and 240 < y < 900:
            continue
        a = rng.uniform(0, math.tau); L = rng.uniform(14, 34)
        c.line(x, y, x + L * math.cos(a), y + L * math.sin(a) * 0.5, 4, CREAM)

    return c


def write_png(c, path):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += c.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out, exist_ok=True)
    write_png(draw(), os.path.join(out, "picture.png"))


if __name__ == "__main__":
    main()
