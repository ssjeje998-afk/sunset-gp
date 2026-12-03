#!/usr/bin/env python3
"""make_assets.py — draw every SUNSET GP asset with PIL (all original art).

Mirrors game/src/track.js exactly: same control points, same Catmull-Rom,
same sampling, so the painted track and the driving line agree pixel for
pixel. A cross-check against tools/track-points.json (dumped from Node)
fails the build if they drift apart.
"""
import json
import math
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
GAME = ROOT / "game"
TOOLS = ROOT / "tools"

W, H = 3600, 2400
HALF = 95
RUNOFF = 150

CONTROL = [
    [480, 1950], [1400, 1950], [2350, 1930], [2950, 1820],
    [3220, 1520], [3250, 1150], [3180, 800], [3000, 580],
    [2760, 420], [2520, 350], [2280, 420], [2060, 580],
    [1700, 560], [1350, 760], [1000, 560], [680, 640],
    [430, 900], [330, 1300], [380, 1680], [400, 1850],
]
PAD_FRACS = [0.1, 0.3, 0.52, 0.7, 0.88]
PAD_LAT = [-45, 45, -50, 40, 0]


def catmull(p0, p1, p2, p3, t):
    t2, t3 = t * t, t * t * t
    x = 0.5 * (2 * p1[0] + (-p0[0] + p2[0]) * t +
               (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t2 +
               (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t3)
    y = 0.5 * (2 * p1[1] + (-p0[1] + p2[1]) * t +
               (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t2 +
               (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t3)
    return (x, y)


def build_samples(per_seg=48):
    n = len(CONTROL)
    raw = []
    for i in range(n):
        p0 = CONTROL[(i - 1) % n]
        p1 = CONTROL[i]
        p2 = CONTROL[(i + 1) % n]
        p3 = CONTROL[(i + 2) % n]
        for k in range(per_seg):
            raw.append(catmull(p0, p1, p2, p3, k / per_seg))
    ordered = raw[per_seg:] + raw[:per_seg]  # start at CONTROL[1]
    dist = [0.0]
    for i in range(1, len(ordered)):
        dx = ordered[i][0] - ordered[i - 1][0]
        dy = ordered[i][1] - ordered[i - 1][1]
        dist.append(dist[-1] + math.hypot(dx, dy))
    total = dist[-1] + math.hypot(ordered[0][0] - ordered[-1][0],
                                  ordered[0][1] - ordered[-1][1])
    return ordered, dist, total


def curvature(pts, dist, total, s):
    def angle_at(x):
        x = x % total
        # nearest sample index by distance
        lo, hi = 0, len(dist) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if dist[mid] <= x:
                lo = mid
            else:
                hi = mid
        i0, i1 = lo, (lo + 1) % len(pts)
        f = (x - dist[i0]) / ((dist[i1] - dist[i0]) if i1 else total - dist[i0] or 1)
        return math.atan2(pts[i1][1] - pts[i0][1], pts[i1][0] - pts[i0][0])
    a1, a2 = angle_at(s - 45), angle_at(s + 45)
    d = a2 - a1
    while d > math.pi:
        d -= 2 * math.pi
    while d < -math.pi:
        d += 2 * math.pi
    return d / 90


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_palm(dr, x, y, s=1.0, angle=0.0):
    """Top-down palm: shadow ellipse, trunk, 7 fronds."""
    dr.ellipse([x - 26 * s, y - 10 * s, x + 26 * s, y + 14 * s],
               fill=(0, 0, 0, 70))
    cx, cy = x + 6 * s, y - 4 * s
    for k in range(7):
        a = angle + k * (2 * math.pi / 7)
        ex = cx + math.cos(a) * 30 * s
        ey = cy + math.sin(a) * 30 * s
        mx = cx + math.cos(a + 0.35) * 20 * s
        my = cy + math.sin(a + 0.35) * 20 * s
        dr.line([cx, cy, mx, my, ex, ey], fill=(34, 110, 44, 255),
                width=max(2, int(5 * s)), joint="curve")
    dr.ellipse([cx - 4 * s, cy - 4 * s, cx + 4 * s, cy + 4 * s],
               fill=(120, 84, 40, 255))


def make_track():
    pts, dist, total = build_samples()
    # Cross-check against the JS dump.
    ref = json.loads((TOOLS / "track-points.json").read_text())
    assert abs(ref["total"] - total) < 1.0, f"total drift {ref['total']} vs {total}"
    worst = 0.0
    for i, (rx, ry) in enumerate(ref["points"]):
        px, py = pts[i * 12]
        worst = max(worst, math.hypot(px - rx, py - ry))
    assert worst < 1.0, f"spline drift {worst:.2f}px"
    print(f"track spline matches JS (worst drift {worst:.2f}px, total {total:.0f})")

    img = Image.new("RGB", (W, H))
    dr = ImageDraw.Draw(img)
    # Sunset ground: warm dry grass, darker toward the south.
    for y in range(0, H, 8):
        t = y / H
        dr.rectangle([0, y, W, y + 8], fill=lerp((168, 138, 74), (122, 104, 58), t))
    # Sea band along the north edge with a sun-glint streak.
    dr.rectangle([0, 0, W, 240], fill=(72, 58, 128))
    for y in range(0, 240, 6):
        dr.rectangle([0, y, W, y + 6],
                     fill=lerp((96, 74, 158), (58, 46, 110), y / 240))
    for i in range(60):
        x = 1500 + random.randint(-700, 700)
        y = random.randint(20, 220)
        dr.line([x, y, x + random.randint(60, 200), y],
                fill=(255, 170, 90), width=3)
    # Beach between sea and grass.
    dr.rectangle([0, 240, W, 300], fill=(216, 186, 130))
    rng = random.Random(7)
    for _ in range(9000):  # grass speckle
        x, y = rng.randint(0, W - 1), rng.randint(300, H - 1)
        img.putpixel((x, y), (rng.randint(110, 175), rng.randint(95, 145),
                              rng.randint(50, 85)))

    # Runoff (sand) as a filled offset ring — a thick polyline leaves fan
    # artifacts at the joints, a polygon does not.
    left, right = [], []
    n = len(pts)
    for i in range(n):
        x, y = pts[i]
        x2, y2 = pts[(i + 1) % n]
        ang = math.atan2(y2 - y, x2 - x)
        nx, ny = -math.sin(ang), math.cos(ang)
        left.append((x + nx * (HALF + RUNOFF), y + ny * (HALF + RUNOFF)))
        right.append((x - nx * (HALF + RUNOFF), y - ny * (HALF + RUNOFF)))
    dr.polygon(left + right[::-1], fill=(205, 172, 112))
    dr.line(pts, fill=(58, 62, 74), width=2 * HALF, joint="curve")
    # Asphalt noise.
    for _ in range(6000):
        i = rng.randrange(len(pts))
        x, y = pts[i]
        a = rng.uniform(0, 2 * math.pi)
        r = rng.uniform(0, HALF - 8)
        px, py = int(x + math.cos(a) * r), int(y + math.sin(a) * r)
        if 0 <= px < W and 0 <= py < H:
            img.putpixel((px, py), (rng.randint(48, 78), rng.randint(52, 82),
                                    rng.randint(62, 92)))

    # Kerbs on real corners: red/white blocks hugging both edges.
    n = len(pts)
    for i in range(0, n, 6):
        s = dist[i]
        c = abs(curvature(pts, dist, total, s))
        if c < 0.0012:
            continue
        x, y = pts[i]
        x2, y2 = pts[(i + 6) % n]
        ang = math.atan2(y2 - y, x2 - x)
        nx, ny = -math.sin(ang), math.cos(ang)
        col = (214, 48, 48) if (i // 6) % 2 == 0 else (240, 240, 235)
        for side in (-1, 1):
            cx, cy = x + nx * side * (HALF + 4), y + ny * side * (HALF + 4)
            dr.line([cx - math.cos(ang) * 16, cy - math.sin(ang) * 16,
                     cx + math.cos(ang) * 16, cy + math.sin(ang) * 16],
                    fill=col, width=9)

    # White edge lines + centre dashes.
    def offset_line(side, width, color):
        line = []
        for i in range(n):
            x, y = pts[i]
            x2, y2 = pts[(i + 1) % n]
            ang = math.atan2(y2 - y, x2 - x)
            line.append((x - math.sin(ang) * side, y + math.cos(ang) * side))
        dr.line(line, fill=color, width=width, joint="curve")
    offset_line(HALF - 7, 4, (235, 235, 228))
    offset_line(-(HALF - 7), 4, (235, 235, 228))
    for i in range(0, n, 24):
        x, y = pts[i]
        x2, y2 = pts[(i + 12) % n]
        dr.line([x, y, x2, y2], fill=(200, 200, 120), width=4)

    # Start/finish: checkered band across the track at s = 0.
    sx, sy = pts[0]
    ex, ey = pts[1]
    ang = math.atan2(ey - sy, ex - sx)
    nx, ny = -math.sin(ang), math.cos(ang)
    cell = 12
    for row in range(2):
        for k in range(-8, 8):
            cx = sx + nx * (k * cell) + math.cos(ang) * (row * cell - 6)
            cy = sy + ny * (k * cell) + math.sin(ang) * (row * cell - 6)
            col = (20, 20, 20) if (row + k) % 2 == 0 else (245, 245, 240)
            dr.rectangle([cx - 6, cy - 6, cx + 6, cy + 6], fill=col)

    # Nitro pads: glowing cyan chevrons.
    def point_at(s):
        s %= total
        lo, hi = 0, len(dist) - 1
        while lo < hi - 1:
            mid = (lo + hi) // 2
            if dist[mid] <= s:
                lo = mid
            else:
                hi = mid
        i0, i1 = lo, (lo + 1) % len(pts)
        f = (s - dist[i0]) / (dist[i1] - dist[i0]) if i1 else 0
        x = pts[i0][0] + (pts[i1][0] - pts[i0][0]) * f
        y = pts[i0][1] + (pts[i1][1] - pts[i0][1]) * f
        ang = math.atan2(pts[i1][1] - pts[i0][1], pts[i1][0] - pts[i0][0])
        return x, y, ang
    for frac, lat in zip(PAD_FRACS, PAD_LAT):
        x, y, ang = point_at(frac * total)
        nx, ny = -math.sin(ang), math.cos(ang)
        cx, cy = x + nx * lat, y + ny * lat
        for r, alpha in ((46, 60), (34, 120), (24, 200)):
            dr.ellipse([cx - r, cy - r * 0.6, cx + r, cy + r * 0.6],
                       outline=(0, 229, 255), width=5)
        dr.polygon([(cx - 18, cy - 12), (cx + 18, cy), (cx - 18, cy + 12)],
                   fill=(0, 229, 255))

    # Grandstand south of the start straight (crowd dots + roof).
    gx0, gy0, gx1, gy1 = 1050, 2120, 1850, 2260
    dr.rectangle([gx0, gy0, gx1, gy1], fill=(70, 60, 90))
    dr.rectangle([gx0, gy0, gx1, gy0 + 26], fill=(255, 122, 26))
    for row in range(4):
        for k in range(46):
            x = gx0 + 18 + k * 17
            y = gy0 + 48 + row * 22
            dr.ellipse([x, y, x + 9, y + 9],
                       fill=rng.choice([(255, 220, 90), (90, 200, 255),
                                        (255, 120, 120), (240, 240, 240),
                                        (140, 255, 140)]))
    # Finish gantry over the line.
    dr.rectangle([sx - 8, sy - HALF - 26, sx + 8, sy + HALF + 26],
                 fill=(40, 40, 52))
    dr.rectangle([sx - 8, sy - HALF - 26, sx + 8, sy - HALF - 6],
                 fill=(255, 122, 26))

    # Palms ringing the outside of the circuit.
    overlay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    placed = 0
    tries = 0
    while placed < 42 and tries < 600:
        tries += 1
        i = rng.randrange(len(pts))
        side = rng.choice([-1, 1])
        off = rng.uniform(HALF + RUNOFF + 40, HALF + RUNOFF + 190)
        x, y = pts[i]
        x2, y2 = pts[(i + 1) % len(pts)]
        ang = math.atan2(y2 - y, x2 - x)
        px = x - math.sin(ang) * side * off
        py = y + math.cos(ang) * side * off
        if not (60 < px < W - 60 and 340 < py < H - 60):
            continue
        if 1000 < px < 1900 and 2080 < py < 2300:
            continue  # keep the grandstand clear
        draw_palm(od, px, py, rng.uniform(0.8, 1.3), rng.uniform(0, 6.28))
        placed += 1
    img = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    img.save(GAME / "assets" / "track.png", optimize=True)
    print(f"track.png {img.size} saved")


def make_car(name, body, dark, wing_w, nose):
    img = Image.new("RGBA", (96, 48), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    # Shadow.
    dr.ellipse([10, 34, 88, 46], fill=(0, 0, 0, 90))
    # Wheels.
    for (wx, wy) in ((20, 2), (20, 38), (62, 0), (62, 40)):
        dr.rounded_rectangle([wx, wy, wx + 14, wy + 8], radius=3, fill=(18, 18, 20))
    # Nose + body (pointing +x): short wedge nose, wide cockpit tub.
    dr.polygon([(64, 16), (82, 21), (88, 24), (82, 27), (64, 32)], fill=body)
    dr.rounded_rectangle([26, 12, 66, 36], radius=8, fill=body)
    # Outline + centre stripe.
    dr.rounded_rectangle([26, 12, 66, 36], radius=8, outline=dark, width=2)
    dr.rectangle([26, 22, 66, 26], fill=(245, 245, 240))
    # Cockpit + helmet.
    dr.ellipse([38, 16, 52, 32], fill=(20, 28, 40))
    dr.ellipse([42, 20, 48, 26], fill=(255, 255, 255))
    # Rear wing, joined to the body by a short deck.
    dr.rectangle([18, 20, 28, 28], fill=dark)
    dr.rectangle([10, 48 // 2 - wing_w // 2, 18, 48 // 2 + wing_w // 2],
                 fill=dark)
    dr.rectangle([10, 48 // 2 - wing_w // 2, 13, 48 // 2 + wing_w // 2],
                 fill=body)
    # Nose tip light.
    dr.polygon([(84, 22), (89, 24), (84, 26)], fill=(255, 240, 160))
    img.save(GAME / "assets" / name, optimize=True)
    print(f"{name} saved")


def make_title():
    w, h = 1280, 720
    img = Image.new("RGB", (w, h))
    dr = ImageDraw.Draw(img)
    for y in range(h):
        t = y / h
        if t < 0.55:
            col = lerp((46, 24, 84), (255, 122, 40), t / 0.55)
        else:
            col = lerp((255, 122, 40), (122, 52, 110), (t - 0.55) / 0.45)
        dr.line([0, y, w, y], fill=col)
    # Sun + glow.
    for r, col in ((190, (255, 170, 80)), (130, (255, 200, 110)),
                   (80, (255, 226, 150)), (58, (255, 244, 200))):
        dr.ellipse([640 - r, 300 - r, 640 + r, 300 + r], fill=col)
    # Sea + reflection.
    dr.rectangle([0, 430, w, h], fill=(58, 40, 110))
    rng = random.Random(3)
    for _ in range(90):
        x = 640 + rng.randint(-420, 420)
        y = rng.randint(440, 700)
        ln = rng.randint(40, 190)
        dr.line([x, y, x + ln, y], fill=(255, 170, 90), width=3)
    # Mountains silhouette.
    dr.polygon([(0, 430), (180, 300), (340, 430), (520, 320), (700, 430),
                (900, 300), (1080, 430), (1280, 360), (1280, 430)],
               fill=(52, 30, 84))
    # Coastal land strip along the bottom, then the track ribbon on it.
    dr.rectangle([0, 600, w, h], fill=(52, 34, 58))
    dr.line([(80, 660), (420, 600), (760, 660), (1120, 610), (1240, 650)],
            fill=(58, 62, 74), width=46, joint="curve")
    dr.line([(80, 660), (420, 600), (760, 660), (1120, 610), (1240, 650)],
            fill=(235, 235, 228), width=4, joint="curve")
    for (cx, cy, col) in ((360, 622, (255, 122, 26)), (640, 640, (24, 184, 166)),
                          (900, 628, (139, 92, 246))):
        dr.rounded_rectangle([cx - 16, cy - 8, cx + 16, cy + 8], radius=4,
                             fill=col)
    img.save(GAME / "assets" / "title-bg.png", optimize=True)
    print("title-bg.png saved")


if __name__ == "__main__":
    (GAME / "assets").mkdir(parents=True, exist_ok=True)
    make_track()
    make_car("car-player.png", (255, 122, 26), (154, 61, 0), 44, 0)
    make_car("car-teal.png", (24, 184, 166), (14, 107, 96), 38, 0)
    make_car("car-violet.png", (139, 92, 246), (91, 33, 182), 40, 0)
    make_car("car-lime.png", (132, 204, 22), (77, 124, 15), 36, 0)
    make_car("car-magenta.png", (236, 72, 153), (157, 23, 77), 42, 0)
    make_title()
