#!/usr/bin/env python3
"""Brewed to Perfection: a tiny sleepy owl barista's first latte art.

Procedural, deterministic, stdlib-only storybook renderer.
Writes a 1024x1024 PNG to /output/entry.png (fallback ./entry.png).
The owl wears a cafe apron, one eye half-shut, feathers ruffled,
pouring steamed milk into a big ceramic mug whose foam heart is
hilariously crooked: one lobe huge, one tiny, tip bent sideways.
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def C(h):
    h = h.lstrip("#")
    return bytes((int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)))


INK = C("#4a2c1a")


def span(y, x0, x1, col):
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(round(x0)))
    x1 = min(SW - 1, int(round(x1)))
    if x1 < x0:
        return
    i = (y * SW + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = col * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, x0 * SS, x1 * SS, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = ((yy / SS - cy) / ry) ** 2
        if t > 1:
            continue
        dx = rx * math.sqrt(1 - t)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def oellipse(cx, cy, rx, ry, col, w=7):
    ellipse(cx, cy, rx + w, ry + w, INK)
    ellipse(cx, cy, rx, ry, col)


def polygon(pts, col):
    ys = [p[1] for p in pts]
    n = len(pts)
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * SS, xs[i + 1] * SS, col)


def opolygon(pts, col, w=6):
    cx = sum(p[0] for p in pts) / len(pts)
    cy = sum(p[1] for p in pts) / len(pts)
    big = []
    for x, y in pts:
        dx, dy = x - cx, y - cy
        d = math.hypot(dx, dy) or 1
        big.append((x + dx / d * w, y + dy / d * w))
    polygon(big, INK)
    polygon(pts, col)


def rrect(x0, y0, x1, y1, r, col):
    for yy in range(int(y0 * SS), int(y1 * SS) + 1):
        y = yy / SS
        if y < y0 + r:
            dy = (y0 + r) - y
        elif y > y1 - r:
            dy = y - (y1 - r)
        else:
            dy = 0
        inset = r - math.sqrt(max(0.0, r * r - dy * dy)) if dy else 0
        span(yy, (x0 + inset) * SS, (x1 - inset) * SS, col)


def orrect(x0, y0, x1, y1, r, col, w=6):
    rrect(x0 - w, y0 - w, x1 + w, y1 + w, r + w, INK)
    rrect(x0, y0, x1, y1, r, col)


def line(x0, y0, x1, y1, w, col):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, w / 2, col)


def curve(pts, w, col):
    for i in range(len(pts) - 1):
        line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    steps = 60
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


# tiny 5x7 bitmap font, only the glyphs this picture needs
FONT = {
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    " ": ["....."] * 7,
}


def text(s, x, y, scale, col):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, px in enumerate(row):
                if px == "#":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, col)
        cx += 6 * scale
    return cx


def heart_pts(cx, cy, sx, sy, rot_deg, bend):
    """Crooked heart: left lobe swollen, right lobe shrunk, tip bent."""
    pts = []
    rot = math.radians(rot_deg)
    for i in range(90):
        t = 2 * math.pi * i / 90
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        # lopsided: stretch the left side, squash the right
        if x < 0:
            x *= 1.28
            y = y * 1.06 + 1.2
        else:
            x *= 0.74
            y = y * 0.86 - 0.8
        # bend the tip sideways as it narrows
        tip = max(0.0, (-y - 4) / 14)
        x += bend * tip * tip
        px = x * sx
        py = -y * sy
        pts.append((cx + px * math.cos(rot) - py * math.sin(rot),
                    cy + px * math.sin(rot) + py * math.cos(rot)))
    return pts


def scene():
    # ---- warm cafe wall, morning gradient ----
    top, bot = (247, 227, 194), (240, 198, 152)
    for y in range(H):
        t = y / H
        col = bytes(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        rect(0, y, W, y + 1, col)
    for x in range(0, W, 128):  # faint wall boards
        rect(x, 0, x + 3, 700, C("#e8c491"))

    # ---- arched window, sunrise ----
    orrect(64, 84, 318, 452, 120, C("#bfe6ef"), 8)
    circle(150, 210, 52, C("#ffd76e"))
    circle(150, 210, 66, C("#ffe9a8"))
    circle(150, 210, 52, C("#ffd76e"))
    ellipse(168, 448, 102, 62, C("#9fce9a"))
    ellipse(272, 448, 62, 78, C("#7fb98a"))
    rect(64, 430, 318, 452, C("#8a5a34"))
    line(191, 92, 191, 444, 10, C("#8a5a34"))
    line(72, 268, 310, 268, 10, C("#8a5a34"))
    # cover hill spill outside the window, then redraw its frame
    rect(0, 460, 340, 540, C("#f3d5ae"))
    for bx in (0, 128, 256):
        rect(bx, 460, bx + 3, 540, C("#e8c491"))
    arc(191, 204, 127, 120, 180, 360, 13, INK)
    line(64, 204, 64, 452, 13, INK)
    line(318, 204, 318, 452, 13, INK)
    line(58, 452, 324, 452, 13, INK)
    # sleepy little bird silhouette outside
    ellipse(252, 176, 20, 14, C("#5b7d8c"))
    circle(268, 164, 11, C("#5b7d8c"))
    polygon([(278, 164), (292, 168), (278, 172)], C("#e8a33d"))

    # ---- bunting across the top ----
    cols = ["#e26d5c", "#f2b04e", "#5fa8a0", "#e88bb0", "#7d9fc4"]
    prev = (330, 56)
    for i in range(9):
        x = 330 + i * 82
        y = 56 + 34 * math.sin(i / 8 * math.pi)
        if i:
            line(prev[0], prev[1], x, y, 5, INK)
            polygon([(prev[0] + 8, prev[1] + 2), (x - 8, y + 2),
                     ((prev[0] + x) / 2, max(prev[1], y) + 58)], C(cols[i % 5]))
        prev = (x, y)

    # ---- shelf with cups, right ----
    rect(716, 168, 972, 186, C("#8a5a34"))
    rect(716, 168, 972, 176, C("#a9743f"))
    for i, cc in enumerate(["#e26d5c", "#5fa8a0", "#f2b04e"]):
        x = 742 + i * 82
        orrect(x, 118, x + 52, 168, 8, C(cc), 5)
        arc(x + 58, 143, 16, 18, -80, 80, 8, INK)
    # hanging lamp, clear of the shelf cups
    line(668, 0, 668, 52, 6, INK)
    opolygon([(628, 100), (708, 100), (686, 50), (650, 50)], C("#e26d5c"), 5)
    circle(668, 108, 15, C("#ffe9a8"))

    # ---- chalkboard sign ----
    orrect(724, 228, 966, 408, 14, C("#33544d"), 7)
    rrect(738, 242, 952, 394, 10, C("#3d655c"))
    text("FIRST", 782, 258, 6, C("#fdf6e3"))
    text("LATTE!", 764, 322, 6, C("#ffd76e"))

    # ---- counter ----
    rect(0, 700, W, H, C("#9c6536"))
    rect(0, 676, W, 716, C("#c98d52"))
    rect(0, 676, W, 688, C("#e0aa6b"))
    for x in range(64, W, 170):
        rect(x, 716, x + 5, H, C("#7d4f28"))
    rect(0, 716, W, 722, INK)
    ellipse(430, 736, 230, 26, C("#7d4f28"))   # owl shadow
    ellipse(726, 914, 210, 28, C("#7d4f28"))   # mug shadow

    # ================= THE OWL =================
    # tail feathers poking out, ruffled
    for dx, dy in [(-196, 640), (-214, 596), (196, 640), (214, 596)]:
        opolygon([(430 + dx * 0.55, 560), (430 + dx, dy),
                  (430 + dx * 0.62, 668)], C("#7a4a28"), 5)
    # body
    oellipse(430, 566, 178, 188, C("#96613a"), 8)
    # belly
    ellipse(430, 612, 122, 132, C("#f3ddba"))
    for yy in (556, 604, 652):  # belly scallops
        for xx in (372, 430, 488):
            arc(xx, yy, 26, 18, 15, 165, 6, C("#d9b98a"))
    # apron: teal, straps, pocket, crooked heart patch
    opolygon([(338, 500), (522, 500), (556, 726), (304, 726)], C("#3f8f86"), 7)
    line(356, 502, 392, 420, 20, C("#3f8f86"))
    line(504, 502, 468, 420, 20, C("#3f8f86"))
    line(356, 502, 392, 420, 6, INK)
    line(504, 502, 468, 420, 6, INK)
    rect(330, 492, 530, 516, C("#357a72"))
    orrect(382, 618, 478, 700, 12, C("#357a72"), 5)
    polygon(heart_pts(430, 656, 1.6, 1.9, -14, 6), C("#f6e7c8"))

    # left wing resting, droopy with sleep
    opolygon([(292, 496), (222, 600), (252, 706), (326, 632)], C("#7a4a28"), 6)
    curve([(264, 556), (248, 622), (264, 680)], 7, C("#5f3a1f"))
    # right wing reaching out to pour (drawn before pitcher)
    opolygon([(548, 486), (648, 428), (678, 486), (572, 566)], C("#7a4a28"), 6)

    # head, tilted sleepily (face features shifted right/down a touch)
    oellipse(430, 338, 186, 168, C("#a06a3e"), 8)
    # ruffled ear tufts: zigzag feathers, one flopped over
    opolygon([(286, 232), (252, 128), (316, 196), (330, 116), (362, 206),
              (398, 150), (402, 228)], C("#7a4a28"), 6)
    opolygon([(500, 206), (556, 128), (566, 214), (628, 168), (596, 258),
              (640, 252), (584, 306)], C("#7a4a28"), 6)
    # stray ruffled feathers on cheeks
    for pts in [[(262, 360), (206, 344), (254, 396)],
                [(268, 420), (214, 424), (262, 462)],
                [(600, 380), (652, 362), (606, 420)]]:
        opolygon(pts, C("#7a4a28"), 5)
    # cream face discs
    ellipse(356, 348, 88, 92, C("#f7e8cb"))
    ellipse(506, 348, 88, 92, C("#f7e8cb"))
    ellipse(430, 428, 74, 56, C("#f7e8cb"))
    # rosy cheeks
    ellipse(298, 424, 34, 20, C("#f0a58e"))
    ellipse(566, 424, 34, 20, C("#f0a58e"))

    # LEFT eye (viewer left): half-shut, lid heavy, lashes
    oellipse(356, 350, 52, 58, C("#ffffff"), 6)
    circle(364, 376, 21, C("#33200f"))
    circle(371, 368, 7, C("#ffffff"))
    # heavy lid: the eye's own top curve, bottom edge sagging low
    lid = [(356 + 54 * math.cos(math.radians(a)),
            350 + 60 * math.sin(math.radians(a))) for a in range(180, 361, 10)]
    lid += [(410, 366), (382, 382), (356, 386), (330, 382), (302, 366)]
    polygon(lid, C("#c99a67"))
    arc(356, 330, 34, 26, 200, 340, 6, C("#a97c4c"))
    arc(356, 352, 54, 34, 8, 172, 11, INK)      # lid line, sagging
    for lx, ly, ex, ey in [(312, 372, 292, 388), (356, 384, 352, 406),
                           (400, 370, 418, 386)]:
        line(lx, ly, ex, ey, 8, INK)             # sleepy lashes
    # RIGHT eye: wide but droopy, pupil locked on the mug
    oellipse(506, 350, 52, 58, C("#ffffff"), 6)
    circle(526, 372, 24, C("#33200f"))
    circle(534, 362, 8, C("#ffffff"))
    arc(506, 330, 56, 34, 185, 355, 10, INK)    # droopy brow lid
    line(462, 306, 512, 292, 9, INK)            # worried-sleepy brow

    # tiny beak, open in a small yawn
    opolygon([(404, 414), (458, 414), (431, 448)], C("#e8a33d"), 5)
    ellipse(431, 442, 13, 16, C("#8c4a2f"))
    ellipse(431, 450, 8, 7, C("#e88bb0"))
    # yawn bubble + Zzz drifting up-left
    circle(330, 470, 10, C("#fdf6e3"))
    circle(306, 446, 7, C("#fdf6e3"))
    # Zzz as bold strokes drifting up from the head, clear of the window
    for zx, zy, zs, zc in [(238, 268, 30, "#7d9fc4"), (196, 206, 42, "#5b84ad"),
                           (140, 128, 58, "#46687a")]:
        line(zx, zy, zx + zs, zy, 11, C(zc))
        line(zx + zs, zy, zx, zy + zs, 11, C(zc))
        line(zx, zy + zs, zx + zs, zy + zs, 11, C(zc))

    # feet on the counter, one turned in sleepily
    for fx, ang in [(356, -1), (500, 1)]:
        for toe in (-26, 0, 26):
            ellipse(fx + toe, 742, 17, 12, C("#e8a33d"))
        rect(fx - 34, 724, fx + 34, 740, C("#e8a33d"))

    # ================= PITCHER + POUR =================
    # steel milk pitcher, tilted hard toward the mug
    opolygon([(592, 402), (692, 448), (664, 556), (566, 516)], C("#cfd8dc"), 7)
    polygon([(592, 402), (692, 448), (682, 486), (584, 442)], C("#eef4f6"))
    # spout lip
    opolygon([(688, 442), (736, 478), (690, 492)], C("#b9c6cc"), 5)
    # handle + wing feathers gripping it
    arc(572, 458, 34, 44, 90, 280, 13, INK)
    arc(572, 458, 34, 44, 90, 280, 7, C("#90a4ae"))
    ellipse(602, 428, 30, 16, C("#7a4a28"))  # wing tip steadying the pitcher
    # milk surface inside pitcher mouth
    ellipse(642, 424, 52, 17, C("#ffffff"))
    # the pour: a wobbly white stream, clearly falling into the mug
    stream = [(724, 486), (718, 540), (726, 592), (718, 648)]
    curve(stream, 19, C("#e3c491"))
    curve(stream, 13, C("#ffffff"))
    circle(718, 656, 13, C("#ffffff"))
    for dx, dy, r in [(-34, -18, 8), (30, -30, 7), (44, 2, 6), (-48, 6, 6)]:
        circle(718 + dx, 656 + dy, r, C("#ffffff"))  # splashes

    # ================= THE MUG + CROOKED HEART =================
    # handle behind body
    arc(898, 792, 62, 78, -78, 78, 34, INK)
    arc(898, 792, 62, 78, -78, 78, 22, C("#e26d5c"))
    # ceramic body
    opolygon([(566, 668), (886, 668), (856, 902), (596, 902)], C("#e26d5c"), 8)
    polygon([(566, 668), (646, 668), (630, 902), (596, 902)], C("#ec8574"))
    # sleepy face printed on the mug, echoing the owl
    arc(672, 796, 30, 20, 10, 170, 9, C("#fdf6e3"))
    arc(786, 796, 30, 20, 10, 170, 9, C("#fdf6e3"))
    arc(729, 828, 22, 16, 15, 165, 8, C("#fdf6e3"))
    ellipse(648, 828, 20, 12, C("#f0a58e"))
    ellipse(812, 828, 20, 12, C("#f0a58e"))
    # coffee surface, seen from above enough to read the foam art
    oellipse(726, 664, 164, 64, C("#6b3a20"), 7)
    ellipse(726, 664, 148, 54, C("#7d4526"))
    # THE crooked heart: huge left lobe, tiny right, bent tip, tilted,
    # with a toasted-foam halo so its lopsided outline reads at a glance
    polygon(heart_pts(712, 658, 3.9, 2.75, -9, 9), C("#d9a066"))
    polygon(heart_pts(712, 658, 3.55, 2.5, -9, 9), C("#fdf3dd"))
    # foam dribble escaping the heart + stray blobs: the gag
    curve([(806, 690), (838, 700), (858, 690)], 13, C("#fdf3dd"))
    circle(864, 688, 11, C("#fdf3dd"))
    circle(622, 646, 12, C("#fdf3dd"))
    circle(600, 672, 8, C("#fdf3dd"))
    circle(788, 632, 9, C("#fdf3dd"))
    # steam curls
    for sx in (648, 824):
        pts = [(sx + 18 * math.sin(i / 5 * math.pi), 612 - i * 22)
               for i in range(6)]
        curve(pts, 10, C("#ffffff"))
    # saucer + spoon + spilt milk puddle on the counter
    ellipse(726, 918, 196, 30, INK)
    ellipse(726, 914, 188, 27, C("#fdf6e3"))
    ellipse(726, 912, 140, 19, C("#e8d9bd"))
    ellipse(512, 928, 74, 16, C("#ffffff"))
    circle(574, 936, 13, C("#ffffff"))
    line(884, 936, 962, 906, 12, C("#90a4ae"))
    ellipse(968, 902, 26, 15, C("#cfd8dc"))
    # scattered coffee beans
    for bx, by in [(150, 880), (206, 916), (118, 940), (330, 946)]:
        ellipse(bx, by, 24, 16, C("#5a3319"))
        arc(bx, by, 20, 9, 200, 340, 5, C("#3c2110"))


def write_png(path):
    # box downsample SSxSS -> 1024x1024
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += buf[i]
                    g += buf[i + 1]
                    b += buf[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    scene()
    out = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        size = write_png(out)
    except OSError:
        out = os.path.join(os.getcwd(), "entry.png")
        size = write_png(out)
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
