"""Deny Everything: The Cat on the Keyboard - pure stdlib rasterizer."""
import math
import os
import struct
import zlib

OUT_W = 1024
OUT_H = 1024
SS = 2
W = OUT_W * SS
H = OUT_H * SS
OUT_PATH = "/output/entry.png"

# Color palette (R, G, B)
OUTLINE = (24, 15, 13)
BG_DARK = (11, 31, 43)
BG_MID = (19, 53, 68)
BG_GLOW = (40, 114, 128)
DESK_TOP = (44, 34, 38)
DESK_FRONT = (32, 24, 28)
DESK_EDGE = (68, 53, 58)
DESK_BOUNCE = (46, 92, 102)

MON_BEZEL = (37, 45, 58)
MON_RIM = (56, 68, 86)
MON_STAND = (31, 38, 49)
MON_STAND_HI = (48, 58, 74)
SCR_BASE = (194, 244, 241)
SCR_GLOW = (224, 253, 251)
SCR_BAR = (132, 206, 208)
SCR_HILITE = (255, 236, 130)
SCR_TEXT = (12, 34, 46)
SCR_CURSOR = (14, 38, 52)
LED_GREEN = (76, 234, 138)

NOTE_YEL = (255, 224, 96)
NOTE_FOLD = (226, 184, 52)
NOTE_INK = (128, 98, 42)

KB_BODY = (66, 75, 90)
KB_LIP = (42, 48, 59)
KB_WELL = (30, 35, 44)
KEY_TOP = (244, 238, 228)
KEY_SIDE = (182, 173, 160)
KEY_DOWN = (142, 148, 160)
KEY_DOWN_SIDE = (96, 102, 114)

CAT_ORG = (242, 132, 42)
CAT_ORG_HI = (255, 166, 74)
CAT_ORG_SH = (212, 100, 26)
CAT_STRIPE = (168, 62, 18)
CAT_CREAM = (255, 241, 214)
CAT_CREAM_SH = (238, 218, 184)
CAT_PINK = (244, 136, 154)
CAT_PINK_DK = (222, 104, 124)
EYE_WHITE = (255, 255, 255)
EYE_GREEN = (98, 192, 74)
EYE_GREEN_DK = (62, 142, 48)
EYE_PUPIL = (18, 14, 14)

MUG_BODY = (245, 238, 226)
MUG_SH = (214, 202, 188)
MUG_BAND = (226, 82, 68)
MUG_IN = (54, 28, 20)
COFFEE = (68, 34, 20)
COFFEE_HI = (118, 72, 48)


class Canvas:
    """Fast planar RGB rasterizer with 2x supersampling."""

    def __init__(self, width=W, height=H, bg=BG_DARK):
        self.w = width
        self.h = height
        n = width * height
        self.r = bytearray([bg[0]]) * n
        self.g = bytearray([bg[1]]) * n
        self.b = bytearray([bg[2]]) * n
        self._solid = {}
        self._luts = {}

    def _get_solid(self, col):
        row = self._solid.get(col)
        if row is None:
            w = self.w
            row = (bytes([col[0]]) * w, bytes([col[1]]) * w, bytes([col[2]]) * w)
            self._solid[col] = row
        return row

    def _get_lut(self, col, alpha):
        key = (col, alpha)
        lut = self._luts.get(key)
        if lut is None:
            inv = 255 - alpha
            lr = bytes((v * inv + col[0] * alpha) // 255 for v in range(256))
            lg = bytes((v * inv + col[1] * alpha) // 255 for v in range(256))
            lb = bytes((v * inv + col[2] * alpha) // 255 for v in range(256))
            lut = (lr, lg, lb)
            self._luts[key] = lut
        return lut

    def span(self, y, x0, x1, col, alpha=255):
        if y < 0 or y >= self.h:
            return
        if x0 < 0:
            x0 = 0
        if x1 > self.w:
            x1 = self.w
        if x0 >= x1:
            return
        off = y * self.w
        i0 = off + x0
        i1 = off + x1
        if alpha >= 255:
            sr, sg, sb = self._get_solid(col)
            n = x1 - x0
            self.r[i0:i1] = sr[:n]
            self.g[i0:i1] = sg[:n]
            self.b[i0:i1] = sb[:n]
        elif alpha > 0:
            lr, lg, lb = self._get_lut(col, alpha)
            self.r[i0:i1] = self.r[i0:i1].translate(lr)
            self.g[i0:i1] = self.g[i0:i1].translate(lg)
            self.b[i0:i1] = self.b[i0:i1].translate(lb)

    def fill_rect(self, x0, y0, x1, y1, col, alpha=255):
        ix0 = int(round(x0 * SS))
        ix1 = int(round(x1 * SS))
        iy0 = max(0, int(round(y0 * SS)))
        iy1 = min(self.h, int(round(y1 * SS)))
        for y in range(iy0, iy1):
            self.span(y, ix0, ix1, col, alpha)

    def fill_rrect(self, x0, y0, x1, y1, rad, col, alpha=255):
        sx0, sy0, sx1, sy1 = x0 * SS, y0 * SS, x1 * SS, y1 * SS
        r = min(rad * SS, (sx1 - sx0) * 0.5, (sy1 - sy0) * 0.5)
        iy0 = max(0, int(math.floor(sy0)))
        iy1 = min(self.h, int(math.ceil(sy1)))
        for y in range(iy0, iy1):
            py = y + 0.5
            if py < sy0 or py > sy1:
                continue
            if py < sy0 + r:
                dy = (sy0 + r) - py
                dx = math.sqrt(max(0.0, r * r - dy * dy))
                lx, rx = sx0 + r - dx, sx1 - r + dx
            elif py > sy1 - r:
                dy = py - (sy1 - r)
                dx = math.sqrt(max(0.0, r * r - dy * dy))
                lx, rx = sx0 + r - dx, sx1 - r + dx
            else:
                lx, rx = sx0, sx1
            self.span(y, int(round(lx)), int(round(rx)), col, alpha)

    def fill_ellipse(self, cx, cy, rx, ry, col, alpha=255):
        scx, scy, srx, sry = cx * SS, cy * SS, rx * SS, ry * SS
        if srx <= 0 or sry <= 0:
            return
        iy0 = max(0, int(math.floor(scy - sry)))
        iy1 = min(self.h, int(math.ceil(scy + sry)))
        inv_ry = 1.0 / sry
        for y in range(iy0, iy1):
            t = (y + 0.5 - scy) * inv_ry
            if abs(t) >= 1.0:
                continue
            dx = srx * math.sqrt(1.0 - t * t)
            self.span(y, int(round(scx - dx)), int(round(scx + dx)), col, alpha)

    def fill_rot_ellipse(self, cx, cy, rx, ry, deg, col, alpha=255):
        scx, scy, srx, sry = cx * SS, cy * SS, rx * SS, ry * SS
        if srx <= 0 or sry <= 0:
            return
        th = math.radians(deg)
        c, s = math.cos(th), math.sin(th)
        c2, s2, cs = c * c, s * s, c * s
        irx2, iry2 = 1.0 / (srx * srx), 1.0 / (sry * sry)
        a_coef = c2 * irx2 + s2 * iry2
        bk = 2.0 * cs * (irx2 - iry2)
        prod = irx2 * iry2
        dy_max = math.sqrt(c2 * sry * sry + s2 * srx * srx)
        iy0 = max(0, int(math.floor(scy - dy_max)))
        iy1 = min(self.h, int(math.ceil(scy + dy_max)))
        inv_2a = 0.5 / a_coef
        for y in range(iy0, iy1):
            dy = y + 0.5 - scy
            disc = 4.0 * (a_coef - prod * dy * dy)
            if disc <= 0.0:
                continue
            mid = scx - bk * dy * inv_2a
            half = math.sqrt(disc) * inv_2a
            self.span(y, int(round(mid - half)), int(round(mid + half)), col, alpha)

    def fill_poly(self, pts, col, alpha=255):
        n = len(pts)
        if n < 3:
            return
        spts = [(p[0] * SS, p[1] * SS) for p in pts]
        ys = [p[1] for p in spts]
        iy0 = max(0, int(math.floor(min(ys))))
        iy1 = min(self.h, int(math.ceil(max(ys))))
        edges = [(spts[i], spts[(i + 1) % n]) for i in range(n)]
        for y in range(iy0, iy1):
            py = y + 0.5
            xs = []
            for (x0, y0), (x1, y1) in edges:
                if (y0 <= py < y1) or (y1 <= py < y0):
                    xs.append(x0 + (py - y0) * (x1 - x0) / (y1 - y0))
            if len(xs) < 2:
                continue
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, int(round(xs[k])), int(round(xs[k + 1])), col, alpha)

    def thick_line(self, x0, y0, x1, y1, width, col, alpha=255):
        r = width * 0.5
        dx, dy = x1 - x0, y1 - y0
        dist = math.hypot(dx, dy)
        if dist < 1e-4:
            self.fill_ellipse(x0, y0, r, r, col, alpha)
            return
        nx, ny = -dy * r / dist, dx * r / dist
        quad = [
            (x0 + nx, y0 + ny),
            (x1 + nx, y1 + ny),
            (x1 - nx, y1 - ny),
            (x0 - nx, y0 - ny),
        ]
        self.fill_poly(quad, col, alpha)
        self.fill_ellipse(x0, y0, r, r, col, alpha)
        self.fill_ellipse(x1, y1, r, r, col, alpha)

    def polyline(self, pts, width, col, closed=False, alpha=255):
        n = len(pts)
        if n < 2:
            return
        lim = n if closed else n - 1
        for i in range(lim):
            p0 = pts[i]
            p1 = pts[(i + 1) % n]
            self.thick_line(p0[0], p0[1], p1[0], p1[1], width, col, alpha)

    def outlined_rrect(self, x0, y0, x1, y1, rad, fill, out=OUTLINE, w=6.0):
        self.fill_rrect(x0 - w, y0 - w, x1 + w, y1 + w, rad + w, out)
        self.fill_rrect(x0, y0, x1, y1, rad, fill)

    def outlined_ellipse(self, cx, cy, rx, ry, fill, out=OUTLINE, w=6.0):
        self.fill_ellipse(cx, cy, rx + w, ry + w, out)
        self.fill_ellipse(cx, cy, rx, ry, fill)

    def outlined_rot_ellipse(self, cx, cy, rx, ry, deg, fill, out=OUTLINE, w=6.0):
        self.fill_rot_ellipse(cx, cy, rx + w, ry + w, deg, out)
        self.fill_rot_ellipse(cx, cy, rx, ry, deg, fill)

    def outlined_poly(self, pts, fill, out=OUTLINE, w=6.0):
        self.fill_poly(pts, fill)
        self.polyline(pts, w, out, closed=True)


def quad_pts(p0, p1, p2, steps=20):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = u * u * p0[0] + 2.0 * u * t * p1[0] + t * t * p2[0]
        y = u * u * p0[1] + 2.0 * u * t * p1[1] + t * t * p2[1]
        pts.append((x, y))
    return pts


def cubic_pts(p0, p1, p2, p3, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        x = (
            u * u * u * p0[0]
            + 3.0 * u * u * t * p1[0]
            + 3.0 * u * t * t * p2[0]
            + t * t * t * p3[0]
        )
        y = (
            u * u * u * p0[1]
            + 3.0 * u * u * t * p1[1]
            + 3.0 * u * t * t * p2[1]
            + t * t * t * p3[1]
        )
        pts.append((x, y))
    return pts


FONT_5X7 = {
    "a": (0, 0, 14, 1, 15, 17, 15),
    "b": (16, 16, 30, 17, 17, 17, 30),
    "c": (0, 0, 14, 17, 16, 17, 14),
    "d": (1, 1, 15, 17, 17, 17, 15),
    "e": (0, 0, 14, 17, 31, 16, 14),
    "f": (6, 9, 8, 30, 8, 8, 8),
    "g": (0, 0, 15, 17, 15, 1, 14),
    "h": (16, 16, 30, 17, 17, 17, 17),
    "i": (4, 0, 12, 4, 4, 4, 14),
    "j": (2, 0, 6, 2, 2, 18, 12),
    "k": (16, 16, 18, 20, 24, 20, 18),
    "l": (12, 4, 4, 4, 4, 4, 14),
    "m": (0, 0, 26, 21, 21, 21, 17),
    "n": (0, 0, 30, 17, 17, 17, 17),
    "o": (0, 0, 14, 17, 17, 17, 14),
    "p": (0, 0, 30, 17, 30, 16, 16),
    "q": (0, 0, 15, 17, 15, 1, 1),
    "r": (0, 0, 22, 25, 16, 16, 16),
    "s": (0, 0, 15, 16, 14, 1, 30),
    "t": (8, 8, 30, 8, 8, 9, 6),
    "u": (0, 0, 17, 17, 17, 19, 13),
    "v": (0, 0, 17, 17, 17, 10, 4),
    "w": (0, 0, 17, 21, 21, 21, 10),
    "x": (0, 0, 17, 10, 4, 10, 17),
    "y": (0, 0, 17, 17, 15, 1, 14),
    "z": (0, 0, 31, 2, 4, 8, 31),
    ";": (0, 4, 4, 0, 4, 4, 8),
    ",": (0, 0, 0, 0, 4, 4, 8),
}


def draw_text(c, x, y, text, scale, col):
    pitch = scale * 6.55
    pw = scale * 1.18
    ph = scale * 1.12
    cx = x
    for ch in text:
        glyph = FONT_5X7.get(ch)
        if glyph is not None:
            for row_i, bits in enumerate(glyph):
                if not bits:
                    continue
                ry0 = y + row_i * scale
                ry1 = ry0 + ph
                for col_i in range(5):
                    if bits & (16 >> col_i):
                        rx0 = cx + col_i * scale
                        c.fill_rect(rx0, ry0, rx0 + pw, ry1, col)
        cx += pitch


def draw_background(c):
    # Smooth radial teal-cyan glow behind the monitor
    for i in range(22):
        t = i / 21.0
        rx = 720.0 - t * 440.0
        ry = 560.0 - t * 340.0
        col = BG_MID if i < 8 else (BG_GLOW if i < 17 else SCR_BASE)
        alpha = 26 if i < 8 else (22 if i < 17 else 14)
        c.fill_ellipse(512, 310, rx, ry, col, alpha)

    # Desk surface in lower section
    c.fill_rect(0, 586, 1024, 1024, DESK_TOP)
    c.fill_rect(0, 586, 1024, 594, DESK_EDGE)
    c.fill_rect(0, 580, 1024, 587, OUTLINE)

    # Smooth cyan monitor light bounce on desk
    for i in range(8):
        t = i / 7.0
        c.fill_ellipse(512, 650, 440 - t * 200, 95 - t * 48, DESK_BOUNCE, 22)
    c.fill_ellipse(512, 634, 280, 48, SCR_BASE, 24)

    # Subtle desk front edge
    c.fill_rect(0, 968, 1024, 1024, DESK_FRONT)
    c.fill_rect(0, 964, 1024, 970, OUTLINE)


def draw_sticky_note(c):
    # Tilted yellow sticky note on left monitor bezel (no lettering)
    cx, cy = 98.0, 210.0
    ang = math.radians(-8.5)
    ca, sa = math.cos(ang), math.sin(ang)

    def xform(lx, ly):
        return (cx + lx * ca - ly * sa, cy + lx * sa + ly * ca)

    # Drop shadow
    sh = [xform(x + 6, y + 8) for x, y in [(-46, -45), (46, -45), (46, 45), (-46, 45)]]
    c.fill_poly(sh, OUTLINE, 95)

    # Main note body (with bottom-right corner cut for fold)
    body = [
        xform(-46, -45),
        xform(46, -45),
        xform(46, 20),
        xform(20, 45),
        xform(-46, 45),
    ]
    c.outlined_poly(body, NOTE_YEL, OUTLINE, 7.0)

    # Folded corner flap
    fold = [xform(46, 20), xform(20, 22), xform(20, 45)]
    c.outlined_poly(fold, NOTE_FOLD, OUTLINE, 5.5)

    # Abstract doodle squiggles (no letters!)
    for row_y, x1 in [(-20, 28), (0, 22), (20, 6)]:
        pts = [
            xform(-30, row_y),
            xform(-14, row_y - 4),
            xform(2, row_y + 3),
            xform(x1, row_y - 2),
        ]
        c.polyline(pts, 5.2, NOTE_INK)


def draw_monitor(c):
    # Monitor stand base and neck
    c.fill_ellipse(512, 628, 175, 22, OUTLINE, 90)
    c.outlined_rrect(368, 594, 656, 632, 14, MON_STAND, OUTLINE, 6.0)
    c.fill_rrect(384, 599, 640, 610, 5, MON_STAND_HI)
    neck = [(466, 524), (558, 524), (576, 606), (448, 606)]
    c.outlined_poly(neck, MON_STAND, OUTLINE, 6.0)
    c.fill_poly([(482, 530), (508, 530), (502, 600), (470, 600)], MON_STAND_HI)

    # Outer monitor bezel
    c.fill_rrect(114, 54, 922, 544, 30, OUTLINE, 95)
    c.outlined_rrect(112, 44, 912, 534, 28, MON_BEZEL, OUTLINE, 9.0)
    c.fill_rrect(122, 54, 902, 524, 22, MON_RIM)
    c.fill_rrect(128, 60, 896, 518, 18, MON_BEZEL)

    # Glowing pale cyan screen
    c.outlined_rrect(144, 76, 880, 492, 12, SCR_BASE, OUTLINE, 6.5)
    c.fill_ellipse(512, 284, 340, 190, SCR_GLOW, 95)
    c.fill_ellipse(512, 274, 240, 130, SCR_GLOW, 115)

    # Window title bar & traffic light dots
    c.fill_rrect(144, 76, 880, 112, 10, SCR_BAR)
    c.fill_rect(144, 98, 880, 114, SCR_BAR)
    c.fill_rect(144, 111, 880, 117, OUTLINE)
    for dx, col in [(168, MUG_BAND), (194, NOTE_YEL), (220, LED_GREEN)]:
        c.outlined_ellipse(dx, 94, 7.5, 7.5, col, OUTLINE, 3.0)

    # Highlighted line behind row 2
    c.fill_rrect(156, 236, 868, 294, 7, SCR_HILITE)

    # Bold paw-mashed home-row gibberish
    lines = [
        "asdfghjkl;lkjhgf",
        "qwertyuiop;asdfg",
        "sdfghjkl;;asdfgh",
        "zxcvbnm,,asdfg",
        "fghjkl;qwertyuio",
        "asdfghjkl;zxcvbn",
    ]
    tx, ty, sc = 168.0, 124.0, 6.2
    for idx, line in enumerate(lines):
        draw_text(c, tx, ty + idx * 59.0, line, sc, SCR_TEXT)

    # Bold block cursor at end of line 3
    cur_x = tx + len(lines[3]) * sc * 6.55 + 5.0
    cur_y = ty + 3 * 59.0 - 2.0
    c.fill_rect(cur_x, cur_y, cur_x + 32.0, cur_y + 48.0, SCR_CURSOR)

    # Green power LED on lower-right bezel
    c.outlined_ellipse(868, 513, 6.5, 6.5, LED_GREEN, OUTLINE, 3.0)
    draw_sticky_note(c)


def draw_coffee_mug(c):
    # Knocked-over coffee mug and spill on right side of desk
    # Coffee puddle spilling left from mug mouth + splash droplets
    c.fill_ellipse(772, 672, 70, 24, OUTLINE)
    c.fill_ellipse(814, 666, 48, 20, OUTLINE)
    c.fill_ellipse(736, 678, 36, 15, OUTLINE)
    c.outlined_ellipse(696, 670, 9, 5, COFFEE, OUTLINE, 4.5)
    c.outlined_ellipse(716, 654, 6.5, 4, COFFEE, OUTLINE, 4.0)
    c.fill_ellipse(772, 672, 63, 17, COFFEE)
    c.fill_ellipse(814, 666, 42, 14, COFFEE)
    c.fill_ellipse(736, 678, 29, 9, COFFEE)
    # Glossy highlights on coffee spill
    c.fill_rot_ellipse(758, 668, 22, 4.5, -4, COFFEE_HI)
    c.fill_rot_ellipse(802, 663, 14, 3.5, 5, COFFEE_HI)

    # Shadow under fallen mug
    c.fill_ellipse(892, 676, 70, 15, OUTLINE, 120)

    # C-shaped mug handle pointing upward (clean hole against background)
    c.outlined_ellipse(896, 600, 27, 23, MUG_BODY, OUTLINE, 7.0)
    c.outlined_ellipse(896, 602, 13, 10, DESK_TOP, OUTLINE, 6.0)

    # Mug body lying on its side (slight tilt)
    mug_pts = [(834, 604), (944, 596), (950, 668), (840, 676)]
    c.outlined_poly(mug_pts, MUG_BODY, OUTLINE, 7.5)
    # Rounded bottom end of mug (right side)
    c.outlined_rot_ellipse(946, 632, 16, 36, -4, MUG_SH, OUTLINE, 7.0)
    c.fill_poly([(840, 608), (940, 600), (944, 664), (844, 672)], MUG_BODY)
    # Lower shading on mug cylinder
    c.fill_poly([(844, 650), (943, 642), (945, 665), (845, 673)], MUG_SH)
    # Red-coral decorative band around mug
    band = [(878, 605), (904, 603), (908, 666), (882, 668)]
    c.fill_poly(band, MUG_BAND)
    c.polyline([(878, 605), (882, 668)], 5.0, OUTLINE)
    c.polyline([(904, 603), (908, 666)], 5.0, OUTLINE)
    # Re-stroke top and bottom edges cleanly
    c.polyline([(834, 604), (944, 596)], 7.5, OUTLINE)
    c.polyline([(840, 676), (950, 668)], 7.5, OUTLINE)

    # Open mouth of mug on left + liquid spilling out
    c.outlined_rot_ellipse(837, 640, 17, 36, -4, MUG_IN, OUTLINE, 7.0)
    c.fill_rot_ellipse(836, 658, 12, 16, -4, COFFEE)
    c.fill_ellipse(825, 667, 16, 10, COFFEE)


def _kb_pt(u, v):
    y = 704.0 + v * 230.0
    lx = 104.0 - v * 60.0
    rx = 920.0 + v * 60.0
    return (lx + u * (rx - lx), y)


def _rounded_quad(pts, frac=0.18):
    out = []
    for i in range(4):
        p_prev = pts[(i - 1) % 4]
        p_cur = pts[i]
        p_next = pts[(i + 1) % 4]
        out.append((
            p_cur[0] + (p_prev[0] - p_cur[0]) * frac,
            p_cur[1] + (p_prev[1] - p_cur[1]) * frac,
        ))
        out.append((
            p_cur[0] + (p_next[0] - p_cur[0]) * frac,
            p_cur[1] + (p_next[1] - p_cur[1]) * frac,
        ))
    return out


def _draw_keycap(c, u0, u1, v0, v1, state=0):
    quad = [_kb_pt(u0, v0), _kb_pt(u1, v0), _kb_pt(u1, v1), _kb_pt(u0, v1)]
    dy = 11.5 if state == 1 else (4.0 if abs(state) == 2 else 0.0)
    side_h = 2.0 if state == 1 else 9.5
    if abs(state) == 2:
        ang = math.radians(16.0 if state > 0 else -16.0)
        ca, sa = math.cos(ang), math.sin(ang)
        cx = sum(p[0] for p in quad) * 0.25
        cy = sum(p[1] for p in quad) * 0.25
        quad = [
            (cx + (x - cx) * ca - (y - cy) * sa, cy + (x - cx) * sa + (y - cy) * ca)
            for x, y in quad
        ]
    top_q = [(x, y + dy - side_h) for x, y in quad]
    bot_q = [(x, y + dy) for x, y in quad]
    top_r = _rounded_quad(top_q, 0.16)
    bot_r = _rounded_quad(bot_q, 0.16)
    side_col = KEY_DOWN_SIDE if state == 1 else KEY_SIDE
    top_col = KEY_DOWN if state == 1 else KEY_TOP
    c.outlined_poly(bot_r, side_col, OUTLINE, 4.8)
    c.outlined_poly(top_r, top_col, OUTLINE, 3.8)


def draw_keyboard(c):
    # Soft drop shadow beneath keyboard
    sh = [(96, 718), (936, 718), (996, 976), (34, 976)]
    c.fill_poly(sh, OUTLINE, 125)

    # Front lip of keyboard chassis
    lip = [(44, 932), (980, 932), (976, 962), (48, 962)]
    c.outlined_poly(_rounded_quad(lip, 0.05), KB_LIP, OUTLINE, 8.5)

    # Main top deck of keyboard
    deck = [_kb_pt(0.0, 0.0), _kb_pt(1.0, 0.0), _kb_pt(1.0, 1.0), _kb_pt(0.0, 1.0)]
    c.outlined_poly(_rounded_quad(deck, 0.04), KB_BODY, OUTLINE, 8.5)

    # Recessed dark well behind keys
    well = [_kb_pt(0.03, 0.06), _kb_pt(0.97, 0.06), _kb_pt(0.97, 0.93), _kb_pt(0.03, 0.93)]
    c.fill_poly(_rounded_quad(well, 0.03), KB_WELL)

    # 5 rows of keycaps: (v0, v1, list of relative key widths)
    row_defs = [
        (0.09, 0.23, [1.0] * 13 + [1.6]),
        (0.26, 0.40, [1.4] + [1.0] * 12 + [1.2]),
        (0.43, 0.57, [1.7] + [1.0] * 11 + [1.9]),
        (0.60, 0.74, [2.1] + [1.0] * 10 + [2.5]),
        (0.77, 0.90, [1.5, 1.3, 1.3, 6.2, 1.3, 1.3, 1.7]),
    ]
    # Keys pressed (1) or tilted (-2 / 2) under cat's paw and rump
    special = {
        (0, 5): 1, (0, 6): 1, (0, 7): 1, (0, 8): 1,
        (1, 4): -2, (1, 5): 1, (1, 6): 1, (1, 7): 1, (1, 8): 2,
        (2, 3): -2, (2, 4): 1, (2, 5): 1, (2, 6): 1, (2, 7): 1, (2, 8): 2,
        (3, 2): -2, (3, 3): 1, (3, 4): 1, (3, 5): 2, (3, 6): 1,
        (4, 3): 1,
    }
    u_min, u_max = 0.045, 0.955
    gap = 0.008
    for r_idx, (v0, v1, widths) in enumerate(row_defs):
        total = sum(widths)
        usable = (u_max - u_min) - gap * (len(widths) - 1)
        u = u_min
        for k_idx, kw in enumerate(widths):
            du = usable * (kw / total)
            st = special.get((r_idx, k_idx), 0)
            _draw_keycap(c, u, u + du, v0, v1, st)
            u += du + gap


def _offset_curve(pts, dist):
    out = []
    n = len(pts)
    for i in range(n):
        p0 = pts[max(0, i - 1)]
        p1 = pts[min(n - 1, i + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d, dx / d
        out.append((pts[i][0] + nx * dist, pts[i][1] + ny * dist))
    return out


def draw_cat_tail(c):
    # Shadow under tail on keyboard/desk
    c.fill_ellipse(276, 800, 82, 20, OUTLINE, 85)

    # Smooth S-curved plush tail curling out to the left
    pts = cubic_pts((395, 792), (275, 838), (186, 772), (232, 682), steps=28)
    c.polyline(pts, 56.0, OUTLINE)
    c.polyline(pts, 43.0, CAT_ORG)

    # Bold rust-brown tabby rings spanning full tail width
    for idx in (6, 11, 16, 21, 25):
        p0 = pts[max(0, idx - 1)]
        p1 = pts[min(len(pts) - 1, idx + 1)]
        dx, dy = p1[0] - p0[0], p1[1] - p0[1]
        d = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / d, dx / d
        px, py = pts[idx]
        c.thick_line(px - nx * 19, py - ny * 19, px + nx * 19, py + ny * 19, 13.0, CAT_STRIPE)

    # Cream tip on tail
    tip = pts[-1]
    c.fill_ellipse(tip[0], tip[1], 21.0, 21.0, CAT_CREAM)

    # Crisp bold outer contour along both sides of tail and around tip
    c.polyline(_offset_curve(pts, 25.0), 8.8, OUTLINE)
    c.polyline(_offset_curve(pts, -25.0), 8.8, OUTLINE)
    # Cap arc around tip
    p_end = pts[-1]
    p_prev = pts[-2]
    base_ang = math.atan2(p_end[1] - p_prev[1], p_end[0] - p_prev[0])
    arc = [
        (p_end[0] + math.cos(base_ang + a) * 25.0, p_end[1] + math.sin(base_ang + a) * 25.0)
        for a in [math.pi * (-0.5 + k / 10.0) for k in range(11)]
    ]
    c.polyline(arc, 8.8, OUTLINE)


def draw_cat_body(c):
    # Contact shadow under cat on keyboard
    c.fill_ellipse(504, 840, 156, 40, OUTLINE, 115)

    # Smooth pear-shaped sitting body outline
    left_side = cubic_pts((418, 566), (354, 650), (344, 776), (402, 836), steps=18)
    bottom = quad_pts((402, 836), (504, 862), (608, 834), steps=14)
    right_side = cubic_pts((608, 834), (656, 770), (636, 646), (576, 566), steps=18)
    body_pts = left_side + bottom[1:] + right_side[1:]

    c.outlined_poly(body_pts, CAT_ORG, OUTLINE, 9.0)

    # Warm flank shadow on lower-right haunch
    c.fill_rot_ellipse(588, 754, 44, 78, 12, CAT_ORG_SH, 175)
    c.fill_ellipse(504, 822, 108, 28, CAT_ORG_SH, 130)

    # Bold curved body tabby stripes on left and right flanks
    flank_stripes = [
        [(372, 668), (398, 676), (422, 686)],
        [(360, 718), (392, 726), (420, 734)],
        [(366, 768), (398, 772), (424, 776)],
        [(622, 668), (596, 678), (572, 686)],
        [(632, 718), (602, 728), (574, 734)],
        [(624, 768), (594, 774), (568, 778)],
    ]
    for p0, p1, p2 in flank_stripes:
        c.polyline(quad_pts(p0, p1, p2, 10), 14.5, CAT_STRIPE)

    # Re-stroke body silhouette cleanly over stripes
    c.polyline(body_pts, 9.0, OUTLINE, closed=True)

    # Fluffy cream chest & belly patch
    c.fill_ellipse(496, 676, 62, 102, CAT_CREAM)
    c.fill_ellipse(466, 728, 34, 46, CAT_CREAM)
    c.fill_ellipse(526, 728, 34, 46, CAT_CREAM)
    c.fill_ellipse(496, 752, 42, 34, CAT_CREAM_SH, 95)

    # Tucked back-right hind paw resting on keyboard
    c.outlined_rot_ellipse(602, 826, 40, 23, -6, CAT_CREAM, OUTLINE, 8.0)
    c.thick_line(598, 818, 603, 843, 5.5, OUTLINE)
    c.thick_line(618, 816, 623, 839, 5.5, OUTLINE)


def draw_cat_paws(c):
    # --- Planted front paw (viewer's left) mashing keys ---
    c.fill_ellipse(374, 868, 62, 19, OUTLINE, 140)
    leg_l = quad_pts((418, 616), (382, 728), (376, 836), steps=16)
    l_in = _offset_curve(leg_l, -27.0)
    l_out = _offset_curve(leg_l, 27.0)
    # Seamless orange fill from left shoulder into foreleg
    c.fill_ellipse(404, 650, 34, 36, CAT_ORG)
    c.fill_poly(l_out + list(reversed(l_in)), CAT_ORG)
    # Bold tabby wrist stripes on planted leg
    c.thick_line(369, 714, 405, 722, 12.0, CAT_STRIPE)
    c.thick_line(362, 754, 400, 761, 12.0, CAT_STRIPE)
    # Bold side outlines
    c.polyline(l_out[2:], 8.5, OUTLINE)
    c.polyline(l_in[4:], 8.5, OUTLINE)
    # Larger cream planted paw firmly mashing depressed keys
    c.outlined_rot_ellipse(372, 844, 53, 28, 4, CAT_CREAM, OUTLINE, 8.5)
    c.thick_line(352, 836, 348, 866, 6.0, OUTLINE)
    c.thick_line(379, 836, 379, 868, 6.0, OUTLINE)

    # --- Raised front paw (viewer's right): "Who, me?" ---
    arm_r = quad_pts((584, 632), (648, 642), (688, 598), steps=16)
    r_top = _offset_curve(arm_r, -24.0)
    r_bot = _offset_curve(arm_r, 24.0)
    # Seamless orange shoulder blend so body contour doesn't cut across arm
    c.fill_ellipse(602, 638, 32, 28, CAT_ORG)
    c.fill_poly(r_top + list(reversed(r_bot)), CAT_ORG)
    # Tabby stripes on raised forearm (kept strictly inside arm bounds)
    c.thick_line(622, 620, 630, 650, 11.0, CAT_STRIPE)
    c.thick_line(648, 608, 660, 634, 11.0, CAT_STRIPE)
    # Bold side outlines
    c.polyline(r_top[3:], 8.5, OUTLINE)
    c.polyline(r_bot[2:], 8.5, OUTLINE)

    # Raised cream palm facing viewer (clear of enlarged whiskers)
    c.fill_rot_ellipse(702, 586, 52, 57, 20, OUTLINE)
    for tx, ty in [(676, 552), (702, 541), (727, 555)]:
        c.fill_ellipse(tx, ty, 22, 22, OUTLINE)
    c.fill_rot_ellipse(702, 586, 43, 48, 20, CAT_CREAM)
    for tx, ty in [(676, 552), (702, 541), (727, 555)]:
        c.fill_ellipse(tx, ty, 14, 14, CAT_CREAM)

    # Bigger pink toe beans on raised palm for thumbnail readability
    c.fill_rot_ellipse(700, 600, 19, 16, 18, CAT_PINK_DK)
    c.fill_rot_ellipse(700, 598, 17, 14, 18, CAT_PINK)
    for bx, by, deg in [(679, 568, -12), (702, 558, 10), (724, 570, 28)]:
        c.fill_rot_ellipse(bx, by, 9.5, 12.0, deg, CAT_PINK_DK)
        c.fill_rot_ellipse(bx, by - 1, 8.0, 10.5, deg, CAT_PINK)


def draw_cat_head(c):
    # Drop shadow of head onto chest
    c.fill_ellipse(494, 594, 114, 26, OUTLINE, 95)

    # Slightly flattened "innocent/airplane" ears angled outward and back
    ear_l = [(364, 444), (298, 348), (434, 376)]
    ear_r = [(624, 444), (690, 348), (554, 376)]
    c.outlined_poly(ear_l, CAT_ORG, OUTLINE, 9.5)
    c.outlined_poly(ear_r, CAT_ORG, OUTLINE, 9.5)
    # Soft inner pink ears
    c.fill_poly([(372, 424), (324, 364), (418, 386)], CAT_PINK)
    c.fill_poly([(616, 424), (664, 364), (570, 386)], CAT_PINK)
    c.fill_poly([(376, 416), (346, 376), (406, 390)], CAT_PINK_DK, 95)
    c.fill_poly([(612, 416), (642, 376), (582, 390)], CAT_PINK_DK, 95)

    # Enlarged round cartoon head silhouette (cranium + chubby cheeks)
    c.fill_ellipse(494, 470, 151, 125, OUTLINE)
    c.fill_ellipse(494, 506, 159, 98, OUTLINE)
    c.fill_ellipse(494, 470, 141, 115, CAT_ORG)
    c.fill_ellipse(494, 506, 149, 88, CAT_ORG)

    # Warm highlight on top of head + soft chin shading
    c.fill_ellipse(494, 402, 94, 36, CAT_ORG_HI, 155)
    c.fill_ellipse(494, 568, 102, 26, CAT_ORG_SH, 115)

    # Bold forehead tabby stripes (classic M pattern)
    c.polyline(quad_pts((494, 358), (494, 386), (494, 412), 8), 14.0, CAT_STRIPE)
    c.polyline(quad_pts((460, 362), (466, 388), (474, 410), 8), 12.5, CAT_STRIPE)
    c.polyline(quad_pts((528, 362), (522, 388), (514, 410), 8), 12.5, CAT_STRIPE)

    # Bold cheek tabby stripes reaching cleanly to cheek contour
    for y0, y1 in [(494, 500), (524, 526)]:
        c.thick_line(350, y0, 398, y1, 12.0, CAT_STRIPE)
        c.thick_line(638, y0, 590, y1, 12.0, CAT_STRIPE)

    # Huge wide innocent eyes looking UP toward the viewer (thumbnail hero!)
    for ex in (436.0, 552.0):
        ey = 472.0
        # Bold dark rim & crisp white sclera
        c.outlined_ellipse(ex, ey, 43.0, 47.0, EYE_WHITE, OUTLINE, 7.0)
        # Vibrant emerald green iris (shifted upward)
        c.fill_ellipse(ex, ey - 6.0, 33.5, 36.5, EYE_GREEN_DK)
        c.fill_ellipse(ex, ey - 4.0, 30.0, 32.5, EYE_GREEN)
        # Huge dilated innocent pupil looking up
        c.fill_ellipse(ex, ey - 10.0, 22.0, 25.0, EYE_PUPIL)
        # Oversized crisp dual white catchlights
        c.fill_ellipse(ex - 11.5, ey - 21.5, 12.0, 12.0, EYE_WHITE)
        c.fill_ellipse(ex + 11.0, ey + 3.5, 5.5, 5.5, EYE_WHITE)

    # Bold innocent slightly raised eyebrow marks
    c.polyline(quad_pts((398, 418), (426, 402), (458, 408), 8), 7.0, OUTLINE)
    c.polyline(quad_pts((530, 408), (562, 402), (590, 418), 8), 7.0, OUTLINE)

    # Plump cream muzzle pads & chin
    c.fill_ellipse(494, 554, 34, 21, CAT_CREAM_SH)
    c.fill_ellipse(494, 549, 30, 18, CAT_CREAM)
    c.fill_ellipse(469, 530, 35, 25, CAT_CREAM)
    c.fill_ellipse(519, 530, 35, 25, CAT_CREAM)
    c.fill_ellipse(494, 521, 27, 17, CAT_CREAM)

    # Cute pink inverted-triangle nose with highlight
    nose = [(476, 508), (512, 508), (494, 528)]
    c.outlined_poly(nose, CAT_PINK, OUTLINE, 5.5)
    c.fill_ellipse(488, 514, 5.2, 3.2, EYE_WHITE, 200)

    # Bold innocent closed ':3' cat mouth
    c.thick_line(494, 528, 494, 539, 5.8, OUTLINE)
    c.polyline(quad_pts((494, 539), (480, 549), (466, 537), 10), 5.8, OUTLINE)
    c.polyline(quad_pts((494, 539), (508, 549), (522, 537), 10), 5.8, OUTLINE)

    # Bold curved whiskers (3 per side, trimmed to clear raised paw)
    whiskers = [
        ((440, 524), (370, 510), (302, 502)),
        ((438, 536), (368, 536), (298, 544)),
        ((444, 548), (378, 560), (320, 578)),
        ((548, 524), (610, 510), (674, 502)),
        ((550, 536), (608, 534), (662, 536)),
        ((544, 548), (592, 557), (634, 570)),
    ]
    for p0, p1, p2 in whiskers:
        c.polyline(quad_pts(p0, p1, p2, 12), 5.4, OUTLINE)


def _avg_row(ch, o0, o1, m_hi, m_lo, m_rnd):
    a = int.from_bytes(ch[o0 : o0 + W : 2], "little")
    b = int.from_bytes(ch[o0 + 1 : o0 + W : 2], "little")
    d0 = int.from_bytes(ch[o1 : o1 + W : 2], "little")
    d1 = int.from_bytes(ch[o1 + 1 : o1 + W : 2], "little")
    hi = (
        ((a & m_hi) >> 2)
        + ((b & m_hi) >> 2)
        + ((d0 & m_hi) >> 2)
        + ((d1 & m_hi) >> 2)
    )
    lo = (((a & m_lo) + (b & m_lo) + (d0 & m_lo) + (d1 & m_lo) + m_rnd) >> 2) & m_lo
    return (hi + lo).to_bytes(OUT_W, "little")


def _png_chunk(ctype, data):
    crc = zlib.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def save_png(c, path):
    m_hi = int.from_bytes(b"\xfc" * OUT_W, "little")
    m_lo = int.from_bytes(b"\x03" * OUT_W, "little")
    m_rnd = int.from_bytes(b"\x02" * OUT_W, "little")
    rows = []
    buf = bytearray(1 + OUT_W * 3)
    for y in range(OUT_H):
        o0 = (2 * y) * W
        o1 = o0 + W
        buf[0] = 0
        buf[1::3] = _avg_row(c.r, o0, o1, m_hi, m_lo, m_rnd)
        buf[2::3] = _avg_row(c.g, o0, o1, m_hi, m_lo, m_rnd)
        buf[3::3] = _avg_row(c.b, o0, o1, m_hi, m_lo, m_rnd)
        rows.append(bytes(buf))
    raw = b"".join(rows)
    ihdr = struct.pack(">IIBBBBB", OUT_W, OUT_H, 8, 2, 0, 0, 0)
    idat = zlib.compress(raw, level=9)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", ihdr)
        + _png_chunk(b"IDAT", idat)
        + _png_chunk(b"IEND", b"")
    )
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "wb") as f:
        f.write(png)


def main():
    c = Canvas()
    draw_background(c)
    draw_monitor(c)
    draw_coffee_mug(c)
    draw_keyboard(c)
    draw_cat_tail(c)
    draw_cat_body(c)
    draw_cat_paws(c)
    draw_cat_head(c)
    save_png(c, OUT_PATH)


if __name__ == "__main__":
    main()
