#!/usr/bin/env python3
"""Night Shift Operator: retro-futuristic mission patch.

Pure-stdlib program: draws one original 1024x1024 mission patch for an
autonomous night-shift AI operator and writes it to /output/entry.png
(falling back to ./entry.png when /output is not writable, e.g. locally).

The artwork is rendered with a small scanline rasterizer at 2x and
box-downsampled, so edges are anti-aliased and the output is fully
deterministic. Lettering is a hand-defined rounded stroke font, drawn
as vector polylines, so no font files or third-party libraries are
needed.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- palette
BG = (7, 18, 36)          # deep night navy (card ground)
NAVY = (13, 43, 82)       # patch ring band
SKY = (16, 49, 94)        # inner field
SKY2 = (11, 36, 72)       # inner field, lower band
CREAM = (244, 233, 208)   # embroidered cream thread
ORANGE = (242, 100, 48)   # signal orange
AMBER = (255, 197, 61)    # lamp amber
TEAL = (46, 196, 182)     # console teal
CYAN = (94, 225, 240)     # glowing eyes
INK = (8, 22, 44)         # outlines / visor
RED = (214, 48, 63)       # retro stripe red
DIM = (38, 74, 120)       # halftone dots

SS = 2                    # supersampling factor
SIZE = 1024
W = SIZE * SS


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w, self.h = w, h
        self.px = bytearray(bytes(bg) * (w * h))
        self.clip = None  # (cx, cy, r) in device px, or None

    def span(self, y, x0, x1, color):
        if y < 0 or y >= self.h:
            return
        if self.clip is not None:
            cx, cy, r = self.clip
            dy = y + 0.5 - cy
            if abs(dy) >= r:
                return
            half = math.sqrt(r * r - dy * dy)
            x0 = max(x0, int(math.ceil(cx - half)))
            x1 = min(x1, int(math.floor(cx + half)))
        x0 = max(x0, 0)
        x1 = min(x1, self.w - 1)
        if x1 < x0:
            return
        i = (y * self.w + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    # -- shapes (all coordinates in 1024-space, scaled by SS) -------------
    def circle(self, cx, cy, r, color):
        cx, cy, r = cx * SS, cy * SS, r * SS
        for y in range(int(cy - r), int(cy + r) + 1):
            dy = y + 0.5 - cy
            if abs(dy) < r:
                half = math.sqrt(r * r - dy * dy)
                self.span(y, int(math.ceil(cx - half)),
                          int(math.floor(cx + half)), color)

    def ring(self, cx, cy, r_out, r_in, color):
        cx, cy = cx * SS, cy * SS
        ro, ri = r_out * SS, r_in * SS
        for y in range(int(cy - ro), int(cy + ro) + 1):
            dy = y + 0.5 - cy
            if abs(dy) >= ro:
                continue
            ho = math.sqrt(ro * ro - dy * dy)
            if abs(dy) < ri:
                hi = math.sqrt(ri * ri - dy * dy)
                self.span(y, int(math.ceil(cx - ho)),
                          int(math.floor(cx - hi)), color)
                self.span(y, int(math.ceil(cx + hi)),
                          int(math.floor(cx + ho)), color)
            else:
                self.span(y, int(math.ceil(cx - ho)),
                          int(math.floor(cx + ho)), color)

    def polygon(self, pts, color):
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        for y in range(int(min(ys)), int(max(ys)) + 1):
            yc = y + 0.5
            xs = []
            n = len(pts)
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yc < y2) or (y2 <= yc < y1):
                    xs.append(x1 + (yc - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, int(math.ceil(xs[i])),
                          int(math.floor(xs[i + 1])), color)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self.span(y, int(x0 * SS), int(x1 * SS) - 1, color)

    def thick_line(self, p1, p2, width, color):
        (x1, y1), (x2, y2) = p1, p2
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color)
        self.circle(x1, y1, width / 2, color)
        self.circle(x2, y2, width / 2, color)

    def polyline(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.thick_line(a, b, width, color)

    def arc(self, cx, cy, r, a0, a1, width, color, steps=64):
        pts = [(cx + r * math.cos(a0 + (a1 - a0) * i / steps),
                cy + r * math.sin(a0 + (a1 - a0) * i / steps))
               for i in range(steps + 1)]
        self.polyline(pts, width, color)

    def rounded_rect(self, x0, y0, x1, y1, rad, color):
        pts = []
        for cx, cy, a0 in ((x1 - rad, y0 + rad, -90), (x1 - rad, y1 - rad, 0),
                           (x0 + rad, y1 - rad, 90), (x0 + rad, y0 + rad, 180)):
            for i in range(13):
                a = math.radians(a0 + 90 * i / 12)
                pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
        self.polygon(pts, color)

    def sparkle(self, cx, cy, r, color):
        """Four-point star."""
        pts = []
        for i in range(8):
            a = math.pi / 2 * (i // 2) + (math.pi / 4 if i % 2 else 0)
            rr = r if i % 2 == 0 else r * 0.22
            pts.append((cx + rr * math.cos(a - math.pi / 2),
                        cy + rr * math.sin(a - math.pi / 2)))
        self.polygon(pts, color)


# ---------------------------------------------------------------- lettering
def _arc_pts(cx, cy, rx, ry, a0, a1, n=14):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n)))
            for i in range(n + 1)]


# Rounded stroke glyphs on a 4-wide, 6-tall grid (y down). Each glyph is a
# list of polylines. Widths: most 4, I is 2, space 2.4.
GLYPHS = {
    "A": [[(0, 6), (2, 0), (4, 6)], [(0.85, 4.1), (3.15, 4.1)]],
    "C": [_arc_pts(2.15, 3, 1.95, 3, -52, -308)],
    "E": [[(4, 0), (0, 0), (0, 6), (4, 6)], [(0, 3), (3.1, 3)]],
    "F": [[(4, 0), (0, 0), (0, 6)], [(0, 3), (3.1, 3)]],
    "G": [_arc_pts(2.15, 3, 1.95, 3, -52, -330) + [(4, 3.4), (2.5, 3.4)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(1, 0), (1, 6)]],
    "M": [[(0, 6), (0, 0), (2, 3.4), (4, 0), (4, 6)]],
    "N": [[(0, 6), (0, 0), (4, 6), (4, 0)]],
    "O": [_arc_pts(2, 3, 2, 3, 0, 360, 28)],
    "P": [[(0, 6), (0, 0), (2.6, 0)] + _arc_pts(2.6, 1.6, 1.4, 1.6, -90, 90)
          + [(0, 3.2)]],
    "R": [[(0, 6), (0, 0), (2.6, 0)] + _arc_pts(2.6, 1.6, 1.4, 1.6, -90, 90)
          + [(0, 3.2)], [(2.2, 3.2), (4, 6)]],
    "S": [[(3.7, 1.1), (2.9, 0.25), (1.5, 0.05), (0.45, 0.8), (0.35, 1.9),
           (1.1, 2.75), (2.9, 3.3), (3.65, 4.1), (3.55, 5.2), (2.6, 5.95),
           (1.2, 5.95), (0.3, 4.9)]],
    "T": [[(0, 0), (4, 0)], [(2, 0), (2, 6)]],
    "U": [[(0, 0), (0, 3.6)] + _arc_pts(2, 3.6, 2, 2.4, 180, 0)
          + [(4, 0)]],
    "W": [[(0, 0), (1, 6), (2, 2.2), (3, 6), (4, 0)]],
    "Y": [[(0, 0), (2, 2.8), (4, 0)], [(2, 2.8), (2, 6)]],
    "0": [_arc_pts(2, 3, 1.8, 3, 0, 360, 28)],
    "2": [[(0.4, 1.2), (1.2, 0.2), (2.8, 0.1), (3.7, 1.1), (3.5, 2.4),
           (0.2, 6), (4, 6)]],
    "4": [[(2.8, 6), (2.8, 0), (0, 4.2), (4, 4.2)]],
    "7": [[(0, 0), (4, 0), (1.6, 6)]],
    "/": [[(3.4, 0), (0.6, 6)]],
    " ": [],
}
WIDTHS = {"I": 2.0, " ": 2.4}


def glyph_width(ch):
    return WIDTHS.get(ch, 4.0)


def draw_glyph(cv, ch, origin, right, down, scale, stroke, color):
    """origin = top-left of glyph box; right/down are unit basis vectors."""
    for line in GLYPHS[ch]:
        pts = [(origin[0] + (right[0] * x + down[0] * y) * scale,
                origin[1] + (right[1] * x + down[1] * y) * scale)
               for x, y in line]
        cv.polyline(pts, stroke, color)


def text_arc(cv, text, cx, cy, radius, center_deg, scale, stroke, color,
             flip=False, tracking=1.15):
    """Letters centred on an arc. flip=True for the bottom of a ring
    (letter tops toward the centre, reading left to right)."""
    widths = [glyph_width(c) * tracking for c in text]
    total = sum(widths) * scale / radius  # radians
    center = math.radians(center_deg)
    if flip:
        angle = center + total / 2
        step_sign = -1
    else:
        angle = center - total / 2
        step_sign = 1
    for ch, w in zip(text, widths):
        half = w * scale / radius / 2
        a = angle + step_sign * half
        out = (math.cos(a), math.sin(a))            # radial outward
        tangent = (-math.sin(a), math.cos(a))       # direction of +angle
        if flip:
            right = (-tangent[0], -tangent[1])
            down = out
        else:
            right = tangent
            down = (-out[0], -out[1])
        # glyph box centre sits on the arc; back off to its top-left
        gw, gh = glyph_width(ch), 6.0
        centre = (cx + radius * out[0], cy + radius * out[1])
        origin = (centre[0] - (right[0] * gw / 2 + down[0] * gh / 2) * scale,
                  centre[1] - (right[1] * gw / 2 + down[1] * gh / 2) * scale)
        draw_glyph(cv, ch, origin, right, down, scale, stroke, color)
        angle += step_sign * 2 * half


def text_straight(cv, text, cx, cy, scale, stroke, color, tracking=1.18):
    widths = [glyph_width(c) * tracking for c in text]
    total = (sum(widths) - widths[-1] + glyph_width(text[-1])) * scale
    x = cx - total / 2
    y = cy - 3 * scale
    for ch, w in zip(text, widths):
        draw_glyph(cv, ch, (x, y), (1, 0), (0, 1), scale, stroke, color)
        x += w * scale


# ---------------------------------------------------------------- artwork
def draw(cv):
    cx = cy = 512

    # card ground: halftone dots + a few distant stars in the corners
    for gy in range(46, 1024, 46):
        for gx in range(46, 1024, 46):
            if math.hypot(gx - cx, gy - cy) > 505:
                cv.circle(gx, gy, 4, DIM)
    for x, y, r in ((70, 120, 13), (955, 90, 11), (90, 930, 11),
                    (950, 940, 14), (150, 60, 8), (880, 975, 8)):
        cv.sparkle(x, y, r, CREAM)

    # ---- patch body ------------------------------------------------------
    cv.circle(cx, cy, 492, CREAM)                 # merrowed edge
    cv.ring(cx, cy, 492, 478, ORANGE)
    # stitch dashes on the cream edge
    for i in range(72):
        a0 = 2 * math.pi * i / 72
        cv.arc(cx, cy, 465, a0, a0 + 0.045, 7, NAVY, steps=3)
    cv.circle(cx, cy, 452, NAVY)                  # lettering band
    cv.ring(cx, cy, 452, 444, AMBER)
    cv.circle(cx, cy, 356, CREAM)                 # inner field rim
    cv.circle(cx, cy, 344, SKY)

    # curved lettering on the band
    text_arc(cv, "NIGHT SHIFT", cx, cy, 402, -90, 11.5, 10.5, CREAM)
    text_arc(cv, "OPERATOR", cx, cy, 402, 90, 11.5, 10.5, CREAM, flip=True)
    for sx in (cx - 402, cx + 402):               # side stars
        cv.sparkle(sx, cy, 26, ORANGE)
        cv.circle(sx, cy, 7, AMBER)

    # ---- inner field (clipped to the disc) -------------------------------
    cv.clip = (cx * SS, cy * SS, 344 * SS)

    # lower sky band + retro horizon stripes
    cv.rect(cx - 344, 668, cx + 344, cy + 344, SKY2)
    for i, col in enumerate((RED, ORANGE, AMBER)):
        cv.rect(cx - 344, 636 + i * 13, cx + 344, 645 + i * 13, col)

    # mid-century screen-print echo arcs behind the operator's head;
    # dim enough to add depth without competing with the silhouette
    for r in (228, 264, 300):
        cv.arc(cx, 474, r, math.pi, 2 * math.pi, 6, DIM, steps=72)

    # stars
    for x, y, r, col in ((300, 300, 15, CREAM), (712, 268, 13, AMBER),
                         (252, 470, 11, AMBER), (772, 452, 15, CREAM),
                         (356, 232, 10, CREAM), (668, 600, 10, CREAM),
                         (268, 596, 9, CREAM)):
        cv.sparkle(x, y, r, col)
    for x, y in ((420, 252), (612, 222), (226, 380), (800, 350), (330, 540)):
        cv.circle(x, y, 5, CREAM)

    # crescent moon, upper right, kept clear of the head and inner rim
    cv.circle(722, 318, 62, AMBER)
    cv.circle(752, 296, 54, SKY)

    # orbit ring (back half) around the operator; the flatter, lower
    # ellipse keeps the front arc below the chin, over the suit
    tilt = math.radians(-16)
    orbit = []
    for i in range(97):
        a = 2 * math.pi * i / 96
        ex, ey = 312 * math.cos(a), 100 * math.sin(a)
        orbit.append((cx + ex * math.cos(tilt) - ey * math.sin(tilt),
                      534 + ex * math.sin(tilt) + ey * math.cos(tilt)))
    cv.polyline(orbit[48:], 11, TEAL)

    # ---- the operator -----------------------------------------------------
    # shoulders / suit: a shade lighter than the lettering band so the
    # torso separates from the sky, with orange shoulder epaulettes
    cv.polygon([(356, 856), (388, 674), (458, 628), (566, 628),
                 (636, 674), (668, 856)], (20, 66, 116))
    cv.polyline([(388, 674), (458, 628), (566, 628), (636, 674)], 10, TEAL)
    cv.polyline([(388, 674), (356, 856)], 10, TEAL)
    cv.polyline([(636, 674), (668, 856)], 10, TEAL)
    cv.polygon([(388, 674), (440, 642), (452, 664), (402, 696)], ORANGE)
    cv.polygon([(636, 674), (584, 642), (572, 664), (622, 696)], ORANGE)
    # collar V under the neck
    cv.polyline([(472, 640), (cx, 676), (552, 640)], 9, AMBER)
    # chest control panel, ink-keylined like the head
    cv.rounded_rect(434, 670, 590, 766, 28, INK)
    cv.rounded_rect(438, 674, 586, 762, 26, (18, 64, 110))
    cv.circle(cx, 706, 24, AMBER)
    cv.circle(cx, 706, 14, ORANGE)
    cv.circle(cx, 706, 6, CREAM)
    for i, col in enumerate((TEAL, AMBER, ORANGE)):
        cv.circle(466, 692 + i * 26, 8, col)
        cv.circle(558, 692 + i * 26, 8, col)
    cv.thick_line((478, 744), (546, 744), 8, TEAL)

    # neck
    cv.rect(482, 596, 542, 656, TEAL)
    for i in range(3):
        cv.rect(482, 606 + i * 16, 542, 612 + i * 16, NAVY)

    # antenna + signal arcs
    cv.thick_line((cx, 318), (cx, 238), 13, CREAM)
    for r, col in ((34, TEAL), (54, TEAL)):
        cv.arc(cx, 222, r, math.radians(-158), math.radians(-112), 10, col)
        cv.arc(cx, 222, r, math.radians(-68), math.radians(-22), 10, col)
    cv.circle(cx, 222, 21, ORANGE)
    cv.circle(cx, 222, 9, AMBER)

    # ear caps / headset
    cv.circle(352, 472, 40, ORANGE)
    cv.circle(672, 472, 40, ORANGE)
    cv.circle(352, 472, 19, NAVY)
    cv.circle(672, 472, 19, NAVY)
    cv.circle(352, 472, 8, CYAN)
    cv.circle(672, 472, 8, CYAN)

    # head, with a thin ink keyline so the cream silhouette stays crisp
    # where the orbit ring and moon pass behind it
    cv.rounded_rect(364, 302, 660, 616, 88, INK)
    cv.rounded_rect(368, 306, 656, 612, 86, CREAM)
    # forehead vents (no chin arc: it read as a smile, and chin screws
    # ended up hidden under the microphone tip on one side)
    for i in range(3):
        cv.thick_line((428 + i * 16, 338), (428 + i * 16, 358), 7, ORANGE)
        cv.thick_line((564 + i * 16, 338), (564 + i * 16, 358), 7, ORANGE)

    # visor with two glowing eyes: centred pupils, one highlight each,
    # so the operator looks straight at the viewer instead of googly
    cv.rounded_rect(404, 384, 620, 492, 52, INK)
    for ex in (466, 558):
        cv.circle(ex, 438, 27, CYAN)
        cv.circle(ex, 438, 13, INK)
        cv.circle(ex - 5, 431, 5, CREAM)
    # visor brow light strip
    cv.thick_line((448, 404), (576, 404), 9, TEAL)

    # mouth grille
    for i in range(5):
        x = 472 + i * 20
        cv.thick_line((x, 528), (x, 562), 10, NAVY)
    # cheek lamps
    cv.circle(424, 545, 11, ORANGE)
    cv.circle(600, 545, 11, ORANGE)

    # headset microphone boom from the right ear cap to the mouth;
    # ink, not cream, so it stays visible against the cream head
    cv.polyline([(676, 498), (682, 566), (612, 586)], 11, INK)
    cv.circle(604, 587, 15, ORANGE)
    cv.circle(604, 587, 6, AMBER)

    # orbit ring front arc + satellite, over the suit; an ink
    # under-stroke separates the teal from the suit outline it crosses
    cv.polyline(orbit[:49], 17, INK)
    cv.polyline(orbit[:49], 11, TEAL)
    sx, sy = orbit[7]
    cv.thick_line((sx - 27, sy - 10), (sx + 27, sy + 10), 9, AMBER)
    cv.circle(sx, sy, 17, ORANGE)
    cv.circle(sx, sy, 7, CREAM)

    # ---- ribbon banner ----------------------------------------------------
    # ink drop shadow first, so the ribbon lifts off the suit and sky
    cv.polygon([(330, 764), (710, 764), (710, 834), (330, 834)], INK)
    cv.polygon([(322, 756), (702, 756), (702, 826), (322, 826)], ORANGE)
    cv.polygon([(322, 756), (282, 772), (300, 791), (282, 810), (322, 826)],
               RED)
    cv.polygon([(702, 756), (742, 772), (724, 791), (742, 810), (702, 826)],
               RED)
    cv.rect(322, 756, 702, 765, AMBER)
    cv.rect(322, 817, 702, 826, RED)
    text_straight(cv, "AUTONOMOUS", cx, 792, 6.7, 7.0, CREAM)

    cv.clip = None

    # inner rim stitch
    for i in range(60):
        a0 = 2 * math.pi * i / 60
        cv.arc(cx, cy, 350, a0, a0 + 0.05, 5, NAVY, steps=3)


# ---------------------------------------------------------------- output
def downsample(cv):
    """Box-downsample the SSx canvas to SIZE x SIZE RGB bytes."""
    src, w = cv.px, cv.w
    out = bytearray(SIZE * SIZE * 3)
    n = SS * SS
    for y in range(SIZE):
        for x in range(SIZE):
            r = g = b = 0
            for dy in range(SS):
                i = ((y * SS + dy) * w + x * SS) * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += src[j]
                    g += src[j + 1]
                    b += src[j + 2]
            o = (y * SIZE + x) * 3
            out[o] = r // n
            out[o + 1] = g // n
            out[o + 2] = b // n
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
    with open(path, "wb") as f:
        f.write(png)


def main():
    cv = Canvas(W, W, BG)
    draw(cv)
    rgb = downsample(cv)
    try:
        os.makedirs("/output", exist_ok=True)
        write_png("/output/entry.png", rgb)
    except OSError:
        write_png("entry.png", rgb)


if __name__ == "__main__":
    main()
