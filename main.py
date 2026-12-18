#!/usr/bin/env python3
"""Draw a tiny flour-dusted kitchen robot proudly presenting a lopsided
sourdough loaf.  Pure Python 3 standard library: the scene is rasterised
by hand on a supersampled canvas and encoded as PNG with zlib/struct.

Writes /output/entry.png (1024x1024, well under 1 MiB), deterministically.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024
SS = 2                      # supersampling factor for smooth edges
W = SIZE * SS

# ---- palette -------------------------------------------------------------
INK = (66, 44, 38)          # warm dark brown outline
CREAM = (255, 246, 226)
PAPER = (255, 252, 244)
TEAL = (38, 166, 154)
TEAL_D = (24, 116, 110)
TEAL_L = (120, 216, 200)
CORAL = (244, 96, 76)
CORAL_D = (205, 66, 54)
MUSTARD = (246, 178, 62)
ORANGE = (240, 128, 52)
PINK = (250, 150, 140)
SKY = (168, 220, 240)
SKY_D = (110, 190, 226)
WOOD = (176, 116, 70)
WOOD_D = (128, 80, 46)
WOOD_L = (214, 160, 104)
CRUST = (214, 138, 62)
CRUST_D = (160, 92, 38)
CRUST_L = (244, 188, 104)
SCORE = (252, 228, 178)
FLOUR = (255, 253, 248)
GREY = (150, 158, 164)
GREY_D = (104, 112, 120)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    """A tiny RGB rasteriser.  All coordinates are in 1024-space."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    # -- low level ---------------------------------------------------------
    def _span(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0 + 1
        if alpha >= 0.999:
            self.buf[base:base + n * 3] = bytes(color) * n
        else:
            ia = 1.0 - alpha
            r, g, b = color
            buf = self.buf
            for i in range(base, base + n * 3, 3):
                buf[i] = int(buf[i] * ia + r * alpha)
                buf[i + 1] = int(buf[i + 1] * ia + g * alpha)
                buf[i + 2] = int(buf[i + 2] * ia + b * alpha)

    # -- primitives --------------------------------------------------------
    def rect(self, x, y, w, h, color, alpha=1.0):
        for yy in range(round(y * SS), round((y + h) * SS)):
            self._span(yy, round(x * SS), round((x + w) * SS) - 1, color, alpha)

    def vgrad(self, x, y, w, h, top, bottom):
        rows = round(h * SS)
        for i in range(rows):
            c = lerp(top, bottom, i / max(1, rows - 1))
            self._span(round(y * SS) + i, round(x * SS),
                       round((x + w) * SS) - 1, c)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
        if rot == 0.0:
            for yy in range(round((cy - ry) * SS), round((cy + ry) * SS) + 1):
                dy = (yy / SS - cy) / ry
                if abs(dy) > 1:
                    continue
                dx = rx * math.sqrt(1 - dy * dy)
                self._span(yy, round((cx - dx) * SS),
                            round((cx + dx) * SS), color, alpha)
            return
        a = math.radians(rot)
        ca, sa = math.cos(a), math.sin(a)
        ext = math.hypot(rx, ry)
        for yy in range(round((cy - ext) * SS), round((cy + ext) * SS) + 1):
            py = yy / SS - cy
            # solve for x range: rotate point (px, py) into ellipse frame
            # u = px*ca + py*sa, v = -px*sa + py*ca ; (u/rx)^2+(v/ry)^2<=1
            A = (ca / rx) ** 2 + (sa / ry) ** 2
            B = 2 * py * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
            C = (py * sa / rx) ** 2 + (py * ca / ry) ** 2 - 1
            disc = B * B - 4 * A * C
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A)
            x1 = cx + (-B + sq) / (2 * A)
            self._span(yy, round(x0 * SS), round(x1 * SS), color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def rrect(self, x, y, w, h, rad, color, alpha=1.0):
        rad = min(rad, w / 2, h / 2)
        for yy in range(round(y * SS), round((y + h) * SS)):
            py = yy / SS
            inset = 0.0
            if py < y + rad:
                d = (y + rad) - py
                inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
            elif py > y + h - rad:
                d = py - (y + h - rad)
                inset = rad - math.sqrt(max(0.0, rad * rad - d * d))
            self._span(yy, round((x + inset) * SS),
                       round((x + w - inset) * SS) - 1, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        ys = [p[1] for p in pts]
        for yy in range(round(min(ys) * SS), round(max(ys) * SS) + 1):
            py = yy / SS
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= py < y2) or (y2 <= py < y1):
                    xs.append(x1 + (py - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self._span(yy, round(xs[i] * SS), round(xs[i + 1] * SS),
                           color, alpha)

    def capsule(self, x1, y1, x2, y2, width, color, alpha=1.0):
        r = width / 2
        dx, dy = x2 - x1, y2 - y1
        length2 = dx * dx + dy * dy or 1.0
        for yy in range(round((min(y1, y2) - r) * SS),
                        round((max(y1, y2) + r) * SS) + 1):
            py = yy / SS
            lo, hi = None, None
            for xx in range(round((min(x1, x2) - r) * SS),
                            round((max(x1, x2) + r) * SS) + 1):
                px = xx / SS
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / length2))
                ddx = px - (x1 + t * dx)
                ddy = py - (y1 + t * dy)
                if ddx * ddx + ddy * ddy <= r * r:
                    if lo is None:
                        lo = xx
                    hi = xx
            if lo is not None:
                self._span(yy, lo, hi, color, alpha)

    def arc(self, cx, cy, r, width, a0, a1, color, alpha=1.0):
        """Thick arc; angles in degrees, 0 = east, growing clockwise."""
        ext = r + width / 2
        for yy in range(round((cy - ext) * SS), round((cy + ext) * SS) + 1):
            py = yy / SS - cy
            lo, hi = None, None
            for xx in range(round((cx - ext) * SS), round((cx + ext) * SS) + 1):
                px = xx / SS - cx
                if abs(math.hypot(px, py) - r) <= width / 2:
                    ang = math.degrees(math.atan2(py, px)) % 360
                    if a0 <= a1:
                        ok = a0 <= ang <= a1
                    else:
                        ok = ang >= a0 or ang <= a1
                    if ok:
                        if lo is None:
                            lo = xx
                        hi = xx
            if lo is not None:
                self._span(yy, lo, hi, color, alpha)

    def sparkle(self, cx, cy, r, color, alpha=1.0):
        pts = []
        for i in range(8):
            ang = math.pi / 2 + i * math.pi / 4
            rad = r if i % 2 == 0 else r * 0.28
            pts.append((cx + rad * math.cos(ang), cy - rad * math.sin(ang)))
        self.polygon(pts, color, alpha)

    # -- output ------------------------------------------------------------
    def downsample(self):
        out = bytearray(SIZE * SIZE * 3)
        buf = self.buf
        for y in range(SIZE):
            row0 = (2 * y) * W * 3
            row1 = (2 * y + 1) * W * 3
            dst = y * SIZE * 3
            for x in range(SIZE):
                i0 = row0 + 6 * x
                i1 = row1 + 6 * x
                j = dst + 3 * x
                out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) // 4
                out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4] + 2) // 4
                out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5] + 2) // 4
        return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---- scene ---------------------------------------------------------------

def draw_background(c):
    c.vgrad(0, 0, SIZE, SIZE, (255, 243, 218), (255, 205, 160))
    # faint wallpaper dots
    for row, yy in enumerate(range(46, 640, 74)):
        for xx in range(40 + (row % 2) * 37, SIZE, 74):
            c.circle(xx, yy, 5, (244, 196, 150), 0.35)

    # bunting across the top
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((-10 + 1044 * t, 26 + 66 * math.sin(math.pi * t)))
    for i in range(len(pts) - 1):
        c.capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 4, INK, 0.55)
    flag_cols = [CORAL, TEAL, MUSTARD, ORANGE, TEAL_L]
    for i in range(9):
        t = 0.06 + i * 0.11
        x = -10 + 1044 * t
        y = 26 + 66 * math.sin(math.pi * t)
        c.polygon([(x - 30, y), (x + 30, y + 4), (x + 2, y + 58)],
                  flag_cols[i % len(flag_cols)])

    # window, upper left
    c.rrect(78, 118, 262, 348, 26, WOOD_D)
    c.rrect(92, 132, 234, 320, 18, SKY)
    c.vgrad(92, 132, 234, 320, SKY, SKY_D)
    c.circle(258, 196, 34, (255, 226, 120))
    c.circle(258, 196, 46, (255, 226, 120), 0.30)
    # rolling hills, sampled as polygons clipped inside the window frame
    for hcx, hcy, hrx, hry, hcol in [(150, 452, 120, 66, (128, 196, 128)),
                                     (300, 460, 110, 58, (104, 178, 116))]:
        hill = []
        for i in range(25):
            ang = math.pi + i * math.pi / 24
            hill.append((min(326, max(92, hcx + hrx * math.cos(ang))),
                         min(452, hcy + hry * math.sin(ang))))
        hill += [(326, 452), (92, 452)]
        c.polygon(hill, hcol)
    c.ellipse(168, 214, 44, 17, PAPER, 0.9)
    c.ellipse(206, 204, 34, 14, PAPER, 0.9)
    # redraw the frame over the hills so nothing spills outside the window
    c.rect(78, 118, 262, 16, WOOD_D)
    c.rect(78, 450, 262, 16, WOOD_D)
    c.rect(78, 118, 16, 348, WOOD_D)
    c.rect(326, 118, 16, 348, WOOD_D)
    c.rect(202, 132, 12, 320, WOOD_D)
    c.rect(92, 282, 234, 12, WOOD_D)
    # curtains
    c.polygon([(84, 124), (146, 124), (128, 330), (96, 452), (84, 452)], CORAL)
    c.polygon([(334, 124), (276, 124), (294, 330), (324, 452), (334, 452)], CORAL)
    c.capsule(112, 140, 108, 430, 7, CORAL_D, 0.6)
    c.capsule(308, 140, 314, 430, 7, CORAL_D, 0.6)
    # flower pot on the sill
    c.rect(66, 462, 286, 18, WOOD)
    c.polygon([(176, 462), (238, 462), (228, 424), (186, 424)], CORAL_D)
    for dx, dy, col in [(-18, -34, CORAL), (0, -46, MUSTARD), (20, -32, PINK),
                        (-6, -24, TEAL_L), (12, -20, CORAL)]:
        c.capsule(207, 428, 207 + dx, 428 + dy + 12, 5, (84, 160, 96))
        c.circle(207 + dx, 424 + dy, 11, col)
        c.circle(207 + dx, 424 + dy, 4, CREAM)

    # shelf with jars, upper right
    c.rect(688, 232, 292, 16, WOOD)
    c.rect(688, 248, 292, 6, WOOD_D)
    c.polygon([(712, 254), (736, 254), (712, 286)], WOOD_D)
    c.polygon([(956, 254), (932, 254), (956, 286)], WOOD_D)
    jars = [(706, 150, 56, 82, (250, 214, 150)), (774, 168, 48, 64, (196, 228, 214)),
            (834, 142, 60, 90, (250, 196, 170)), (906, 172, 46, 60, (214, 200, 240))]
    for x, y, w, h, col in jars:
        c.rrect(x, y, w, h, 12, col)
        c.rrect(x + 6, y + 10, 10, h - 26, 5, PAPER, 0.55)
        c.rrect(x - 3, y - 14, w + 6, 16, 6, WOOD_D)
    # hanging utensils under the shelf
    c.capsule(716, 318, 952, 318, 6, GREY_D)
    c.capsule(756, 318, 756, 398, 9, GREY)
    c.ellipse(756, 428, 24, 32, GREY)
    c.ellipse(756, 428, 15, 22, (196, 202, 208))
    c.capsule(848, 318, 848, 386, 9, WOOD)
    for dx in (-20, -7, 7, 20):
        c.capsule(848, 386, 848 + dx, 452, 5, GREY)
    c.arc(848, 420, 24, 5, 20, 160, GREY)
    c.capsule(926, 318, 926, 392, 9, CORAL_D)
    c.rrect(904, 392, 44, 62, 10, CORAL)

    # counter / cabinets
    c.rect(0, 652, SIZE, 372, TEAL_D)
    c.vgrad(0, 686, SIZE, 338, (30, 128, 122), (18, 92, 90))
    c.rect(0, 640, SIZE, 20, WOOD_L)
    c.rect(0, 660, SIZE, 8, WOOD)
    for x in (36, 286, 536, 786):
        c.rrect(x, 712, 202, 196, 14, (16, 84, 84))
        c.rrect(x + 12, 724, 178, 172, 10, (26, 116, 112))
        c.circle(x + 101, 742, 9, MUSTARD)
    # checker floor strip at the very bottom
    for i in range(16):
        col = (250, 232, 204) if i % 2 == 0 else (232, 170, 128)
        c.rect(i * 64, 972, 64, 52, col)
    c.rect(0, 968, SIZE, 6, WOOD_D)

    # mixing bowl and eggs on the counter, left
    c.ellipse(196, 646, 96, 20, INK, 0.18)
    c.polygon([(104, 576), (288, 576), (262, 640), (130, 640)], CORAL)
    c.ellipse(196, 576, 92, 18, CORAL_D)
    c.ellipse(196, 574, 80, 14, (252, 236, 196))
    c.capsule(238, 566, 292, 500, 13, WOOD)
    c.ellipse(296, 494, 15, 22, WOOD_L)
    for ex, ey in [(322, 624), (352, 632), (338, 606)]:
        c.ellipse(ex, ey, 17, 22, PAPER)
        c.ellipse(ex - 5, ey - 7, 6, 9, CREAM)
    # rolling pin and small jar, right
    c.ellipse(848, 646, 118, 16, INK, 0.18)
    c.capsule(772, 622, 924, 600, 40, WOOD_L)
    c.capsule(736, 630, 776, 621, 17, WOOD_D)
    c.capsule(920, 601, 960, 592, 17, WOOD_D)
    c.rrect(946, 540, 52, 100, 12, (196, 228, 214))
    c.rrect(942, 526, 60, 16, 6, WOOD_D)
    c.ellipse(972, 596, 18, 30, FLOUR, 0.85)


def draw_stool_and_sack(c):
    # rug
    c.ellipse(516, 962, 372, 54, CORAL, 0.85)
    c.ellipse(516, 962, 316, 42, (250, 170, 140))
    c.ellipse(516, 962, 252, 31, CORAL, 0.7)

    # toppled flour sack, lower left
    c.ellipse(212, 948, 150, 26, INK, 0.20)
    c.ellipse(196, 940, 128, 30, FLOUR, 0.95)          # spilled flour
    c.ellipse(300, 952, 66, 18, FLOUR, 0.9)
    c.polygon([(100, 946), (104, 856), (140, 812), (196, 792), (258, 820),
               (296, 892), (284, 946)], (238, 222, 192))
    c.polygon([(140, 812), (196, 792), (258, 820), (240, 862), (158, 852)],
               (222, 200, 164))                          # folded-down cuff
    c.capsule(150, 850, 244, 860, 7, (196, 168, 124))    # cuff seam
    c.ellipse(200, 812, 46, 17, FLOUR)                  # flour in the mouth
    c.ellipse(252, 872, 20, 42, FLOUR, 0.65, rot=24)    # flour down the side
    c.circle(196, 892, 34, CORAL)
    c.circle(196, 892, 26, CREAM)
    for dx in (-12, 0, 12):                             # wheat-ish sprig
        c.capsule(196, 908, 196 + dx, 880, 5, MUSTARD)
        c.ellipse(196 + dx, 876, 6, 10, MUSTARD)
    c.capsule(118, 862, 132, 928, 6, (206, 182, 140))
    # dust puffs
    for cx, cy, r, a in [(322, 902, 30, 0.75), (352, 926, 22, 0.65),
                         (306, 866, 20, 0.6), (96, 900, 24, 0.6),
                         (70, 932, 17, 0.55)]:
        c.circle(cx, cy, r, FLOUR, a)

    # stool the robot stands on
    c.ellipse(516, 986, 168, 22, INK, 0.22)
    for x1, x2 in [(448, 408), (584, 628), (486, 470), (548, 566)]:
        c.capsule(x1, 908, x2, 984, 20, WOOD_D)
    c.capsule(428, 954, 606, 954, 13, WOOD)
    c.ellipse(516, 902, 156, 34, WOOD_D)
    c.ellipse(516, 894, 156, 34, WOOD_L)
    c.ellipse(516, 890, 118, 23, (228, 182, 124))
    c.ellipse(470, 886, 40, 10, FLOUR, 0.8)             # floury footprints
    c.ellipse(566, 892, 34, 9, FLOUR, 0.8)


def draw_robot(c):
    # legs and shoes (tiptoe on the stool); pale legs read against the
    # dark cabinets behind them
    c.capsule(466, 742, 458, 858, 48, INK)
    c.capsule(566, 742, 584, 846, 48, INK)
    c.capsule(466, 742, 458, 858, 36, (252, 238, 214))
    c.capsule(566, 742, 584, 846, 36, (252, 238, 214))
    c.capsule(460, 826, 459, 838, 37, CORAL)            # sock stripes
    c.capsule(579, 814, 582, 826, 37, CORAL)
    c.ellipse(452, 878, 52, 24, INK)                    # left shoe, flat
    c.ellipse(452, 872, 52, 24, CORAL)
    c.ellipse(418, 872, 20, 18, PAPER)                  # toe cap
    c.ellipse(594, 876, 50, 22, INK, rot=34)            # right shoe, tiptoe
    c.ellipse(592, 868, 50, 22, CORAL, rot=34)
    c.ellipse(618, 888, 18, 15, PAPER, rot=34)

    # body (short enough to leave the legs room to show)
    c.rrect(386, 492, 252, 282, 78, INK)
    c.rrect(394, 500, 236, 266, 72, TEAL)
    c.rrect(394, 500, 236, 110, 72, TEAL_L, 0.55)
    c.ellipse(512, 770, 104, 22, TEAL_D, 0.55)
    # apron (mostly hidden behind the loaf, skirt + straps visible)
    c.polygon([(452, 540), (572, 540), (602, 758), (422, 758)], PAPER)
    c.polygon([(452, 540), (572, 540), (580, 600), (444, 600)], (244, 232, 210))
    c.capsule(452, 540, 470, 502, 16, PAPER)
    c.capsule(572, 540, 554, 502, 16, PAPER)
    c.rect(424, 716, 176, 14, CORAL)
    c.polygon([(600, 723), (638, 700), (640, 744)], CORAL)   # apron bow
    c.polygon([(600, 723), (632, 754), (604, 758)], CORAL_D)
    c.circle(600, 723, 11, CORAL_D)
    # rivets
    for rx, ry in [(420, 540), (604, 540), (416, 726)]:
        c.circle(rx, ry, 7, TEAL_D)

    # arms bent at the elbow, reaching round the loaf
    # (hands drawn later, over the crust)
    for sx, sy, ex, ey, hx, hy in [(402, 574, 336, 596, 356, 640),
                                   (622, 574, 700, 612, 712, 686)]:
        c.capsule(sx, sy, ex, ey, 62, INK)
        c.capsule(ex, ey, hx, hy, 56, INK)
        c.capsule(sx, sy, ex, ey, 50, TEAL)
        c.capsule(ex, ey, hx, hy, 44, TEAL)
        c.circle(ex, ey, 27, TEAL_D)
        c.circle(ex, ey, 13, TEAL_L)
    c.circle(402, 574, 34, TEAL_D)
    c.circle(622, 574, 34, TEAL_D)
    c.circle(402, 574, 16, TEAL_L)
    c.circle(622, 574, 16, TEAL_L)

    # neck + head
    c.rect(486, 470, 52, 44, GREY_D)
    c.rect(486, 482, 52, 8, GREY)
    c.circle(364, 402, 30, INK)                         # ear knobs
    c.circle(660, 402, 30, INK)
    c.circle(364, 402, 26, ORANGE)
    c.circle(660, 402, 26, ORANGE)
    c.circle(364, 402, 12, MUSTARD)
    c.circle(660, 402, 12, MUSTARD)
    c.rrect(366, 266, 292, 242, 96, INK)
    c.rrect(374, 274, 276, 226, 90, (252, 238, 214))
    c.rrect(398, 298, 228, 182, 76, (255, 248, 232))
    # rosy cheeks
    c.ellipse(428, 436, 30, 18, PINK, 0.75)
    c.ellipse(596, 436, 30, 18, PINK, 0.75)
    # left eye: wide open, gazing up at the loaf
    c.ellipse(462, 384, 34, 42, INK)
    c.ellipse(462, 384, 30, 38, PAPER)
    c.circle(472, 372, 19, INK)
    c.circle(479, 364, 7, PAPER)
    c.circle(464, 382, 3.5, PAPER)
    # right eye: proud squint
    c.ellipse(562, 390, 32, 26, INK)
    c.ellipse(562, 390, 28, 22, PAPER)
    c.circle(570, 386, 13, INK)
    c.circle(575, 381, 4.5, PAPER)
    c.capsule(528, 378, 598, 370, 13, (252, 238, 214))  # heavy proud lid
    c.arc(562, 392, 30, 7, 195, 345, INK)
    # brows: one up in delight, one gently smug
    c.arc(462, 352, 36, 9, 205, 325, INK)
    c.capsule(530, 350, 594, 344, 10, INK)
    # nose + proud grin
    c.ellipse(514, 416, 9, 7, ORANGE)
    c.ellipse(514, 446, 33, 25, INK)
    c.rect(476, 422, 76, 18, (255, 248, 232))           # flatten the top
    c.ellipse(514, 458, 18, 11, CORAL)                  # tongue
    c.arc(514, 442, 33, 7, 15, 165, INK)
    # flour dusted over the face
    c.ellipse(420, 330, 30, 20, FLOUR, 0.9)
    c.ellipse(446, 318, 20, 13, FLOUR, 0.85)
    c.ellipse(606, 452, 22, 14, FLOUR, 0.8)
    for fx, fy, fr in [(404, 360, 6), (438, 352, 5), (592, 330, 6),
                       (618, 356, 5), (492, 316, 5), (540, 322, 4)]:
        c.circle(fx, fy, fr, FLOUR, 0.9)

    # chef hat, knocked askew
    puffs = [(428, 238, 62), (496, 204, 76), (570, 196, 70), (630, 228, 54),
             (462, 262, 52), (596, 252, 50)]
    for cx, cy, r in puffs:
        c.circle(cx, cy, r + 7, INK)
    for cx, cy, r in puffs:
        c.circle(cx, cy, r, PAPER)
    for cx, cy, r in [(470, 216, 30), (548, 196, 26), (612, 222, 20)]:
        c.circle(cx, cy, r, (238, 232, 220), 0.55)
    band = [(398, 292), (634, 244), (646, 302), (410, 350)]
    c.polygon([(x, y + 8) for x, y in band], INK)
    c.polygon(band, PAPER)
    c.capsule(430, 306, 448, 338, 7, (226, 218, 202))
    c.capsule(520, 288, 538, 320, 7, (226, 218, 202))
    c.capsule(606, 270, 622, 300, 7, (226, 218, 202))
    c.ellipse(452, 196, 26, 16, FLOUR, 0.95)            # flour on the hat
    c.circle(584, 168, 8, FLOUR, 0.9)
    c.circle(520, 158, 6, FLOUR, 0.9)


def draw_loaf(c):
    # the gloriously lopsided sourdough, sagging to the robot's left;
    # big enough to be the joke, small enough to leave face and apron clear
    c.ellipse(552, 716, 186, 30, INK, 0.22)            # shadow on apron
    c.ellipse(548, 618, 208, 130, CRUST_D, rot=12)      # dark outline mass
    c.ellipse(692, 678, 104, 84, CRUST_D, rot=28)       # sagging bulge outline
    c.ellipse(548, 611, 199, 122, CRUST, rot=12)
    c.ellipse(690, 671, 96, 77, CRUST, rot=28)
    c.ellipse(526, 562, 160, 86, CRUST_L, 0.75, rot=12)    # top light
    c.ellipse(672, 632, 68, 46, CRUST_L, 0.6, rot=28)
    c.ellipse(562, 686, 172, 54, CRUST_D, 0.45, rot=12)    # toasted base
    # scored crown: three pale slashes following the lean
    slashes = [((402, 566), (478, 528)), ((488, 598), (570, 556)),
               ((578, 630), (662, 588))]
    for (x1, y1), (x2, y2) in slashes:
        mx, my = (x1 + x2) / 2, (y1 + y2) / 2 - 12
        c.capsule(x1, y1, mx, my, 28, CRUST_D)
        c.capsule(mx, my, x2, y2, 28, CRUST_D)
        c.capsule(x1, y1, mx, my, 18, SCORE)
        c.capsule(mx, my, x2, y2, 18, SCORE)
    # flour dusting + speckles (seeded, deterministic)
    c.ellipse(448, 530, 54, 22, FLOUR, 0.55, rot=12)
    c.ellipse(622, 574, 46, 19, FLOUR, 0.45, rot=12)
    c.ellipse(724, 646, 34, 17, FLOUR, 0.4, rot=28)
    rng = random.Random(20261218)
    for _ in range(80):
        ang = rng.uniform(0, 2 * math.pi)
        rad = math.sqrt(rng.uniform(0, 1))
        px = 548 + 185 * rad * math.cos(ang)
        py = 611 + 110 * rad * math.sin(ang) + (px - 548) * 0.21
        c.circle(px, py, rng.uniform(2.5, 5.5), CRUST_D, 0.35)

    # hands gripping the crust
    for hx, hy, flip in [(356, 644, 1), (722, 696, -1)]:
        c.circle(hx, hy, 40, INK)
        c.circle(hx, hy, 35, (252, 238, 214))
        for i, dy in enumerate((-24, -8, 8, 24)):
            c.capsule(hx, hy + dy, hx + flip * 34, hy + dy * 1.25, 17, INK)
            c.capsule(hx, hy + dy, hx + flip * 34, hy + dy * 1.25, 12,
                      (252, 238, 214))
        c.ellipse(hx - flip * 8, hy - 14, 16, 10, FLOUR, 0.9)

    # flour handprints: one on the teal hip, one dusty print on the apron
    for hx, hy, col in [(408, 742, FLOUR), (470, 746, (233, 206, 164))]:
        c.ellipse(hx, hy, 15, 13, col, 0.95)
        for dx in (-14, -5, 5, 14):
            c.capsule(hx + dx * 0.6, hy - 8, hx + dx, hy - 26, 7, col, 0.95)
    # little heart badge pinned to the apron skirt
    c.circle(560, 742, 10, CORAL)
    c.circle(576, 742, 10, CORAL)
    c.polygon([(551, 748), (585, 748), (568, 770)], CORAL)

    # steam curls + sparkles of pride
    for sx, sy in [(326, 548), (768, 556)]:
        c.arc(sx, sy, 24, 9, 300, 130, PAPER, 0.85)
        c.arc(sx + 6, sy - 42, 18, 8, 130, 320, PAPER, 0.7)
    for sx, sy, r in [(300, 452, 24), (822, 520, 28), (782, 408, 19),
                      (272, 612, 17), (852, 660, 17)]:
        c.sparkle(sx, sy, r, MUSTARD)
        c.circle(sx, sy, 4, PAPER)


def main():
    c = Canvas()
    draw_background(c)
    draw_stool_and_sack(c)
    draw_robot(c)
    draw_loaf(c)
    os.makedirs("/output", exist_ok=True)
    size = write_png("/output/entry.png", c.downsample())
    print(f"wrote /output/entry.png ({size} bytes, {SIZE}x{SIZE})")


if __name__ == "__main__":
    main()
