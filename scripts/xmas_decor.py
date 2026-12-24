"""Christmas decorations for the primetime billboard (Next game page):
  xmas-garland.webp  pine garland across the top of the sign, draped over both sides, strung with C9 bulbs
  xmas-glow.webp     the bulbs' colored glow (screen-blended over the sign)
  xmas-wreath.webp   the wreath that replaces the flood lights
  xmas-presents.webp a pile of wrapped presents on a snow drift at the bottom
Coordinates are CSS px. The garland frame is 560 x 124: the 520 px sign spans x 20-540 with its top edge at y 14.
Run: python3 scripts/xmas_decor.py images"""
import math, random, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S, OUT = 6, 3          # supersample while drawing, output scale (sharp at up to 900 px wide)
random.seed(11); np.random.seed(11)

def bez(p0, p1, p2, p3, n):
    return [((1-t)**3*p0[0] + 3*(1-t)**2*t*p1[0] + 3*(1-t)*t*t*p2[0] + t**3*p3[0],
             (1-t)**3*p0[1] + 3*(1-t)**2*t*p1[1] + 3*(1-t)*t*t*p2[1] + t**3*p3[1]) for t in (i / n for i in range(n + 1))]

def resample(pts, step):
    out = [pts[0]]; acc = 0
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0); acc += d
        while acc >= step:
            acc -= step; f = 1 - acc / d if d else 0
            out.append((x0 + (x1 - x0) * f, y0 + (y1 - y0) * f))
    return out

GD = [(16, 40, 22), (20, 48, 26), (14, 36, 20), (24, 54, 28)]
GM = [(32, 74, 38), (38, 84, 42), (28, 66, 36), (44, 92, 46), (50, 100, 48)]
GT = [(82, 128, 68), (92, 136, 72), (74, 116, 60), (106, 146, 78)]

def needles(draw, pts, passes, taper=None):
    for pal, cnt, spread, (l0, l1), wd in passes:
        for k in range(1, len(pts) - 1):
            f = taper(k / len(pts)) if taper else 1
            (x0, y0), (x1, y1) = pts[k - 1], pts[k + 1]
            tx, ty = x1 - x0, y1 - y0; tl = math.hypot(tx, ty) or 1; tx /= tl; ty /= tl
            nx, ny = -ty, tx
            for _ in range(max(1, int(cnt * f + .5))):
                o = random.uniform(-spread, spread) * f; along = random.uniform(-1, 1)
                bx, by = pts[k][0] + nx * o + tx * along, pts[k][1] + ny * o + ty * along
                side = 1 if o >= 0 else -1
                ang = math.atan2(-ty, -tx) + side * random.uniform(.35, 1.45) + random.uniform(-.2, .2)
                if random.random() < .25: ang += math.pi
                L = random.uniform(l0, l1) * (.6 + .4 * f)
                c = random.choice(pal); j = random.randint(-6, 6)
                draw.line([(bx * S, by * S), ((bx + math.cos(ang) * L) * S, (by + math.sin(ang) * L) * S)],
                          fill=(max(0, c[0] + j), max(0, c[1] + j), max(0, c[2] + j), 255), width=max(1, int(wd * S)))

def bough(draw, pts, sp, taper=None, scale=1.0):
    p = resample(pts, .9)
    needles(draw, p, [(GD, 9, sp, (4.5 * scale, 8 * scale), .5), (GM, 8, sp * .85, (4 * scale, 7 * scale), .46),
                      (GT, 3, sp * .75, (2.6 * scale, 4.6 * scale), .36)], taper)

def sphere(r, base, dark, spec_pow=40, spec=.9, light=(-.45, -.6, .66)):
    n = int(r * 2 + 4); yy, xx = np.mgrid[0:n, 0:n].astype(float); c = n / 2
    dx, dy = (xx - c) / r, (yy - c) / r; d2 = dx * dx + dy * dy; dz = np.sqrt(np.clip(1 - d2, 0, 1))
    L = np.array(light); L /= np.linalg.norm(L); lam = np.clip(dx * L[0] + dy * L[1] + dz * L[2], 0, 1)
    Hh = L + np.array([0, 0, 1]); Hh /= np.linalg.norm(Hh); sp = np.clip(dx * Hh[0] + dy * Hh[1] + dz * Hh[2], 0, 1) ** spec_pow
    col = np.array(dark)[None, None] + (np.array(base) - np.array(dark))[None, None] * lam[..., None] * 1.2
    col = col + 255 * sp[..., None] * spec
    a = np.clip((1 - np.sqrt(d2)) * r / 1.2, 0, 1) * 255
    return Image.fromarray(np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8), 'RGBA')

def paste(im, spr, x, y):
    im.alpha_composite(spr, (int(x - spr.width / 2), int(y - spr.height / 2)))

# ---------- C9 bulb: translucent colored glass around a glowing filament, on a green plastic socket ----------
C9 = {'red': (232, 28, 22), 'green': (22, 190, 70), 'blue': (40, 90, 255), 'orange': (255, 128, 12), 'white': (255, 226, 150)}
ORDER = ['red', 'green', 'blue', 'orange', 'white']

def c9_sprite(color, L=13.0, Wd=7.2):
    """Bulb pointing down (+y), base at the top. L, Wd in CSS px; returned at S x with the socket included."""
    sl = 4.2  # socket length
    h = int((L + sl + 4) * S); w = int((Wd + 4) * S)
    yy, xx = np.mgrid[0:h, 0:w].astype(float) / S
    cx = w / S / 2; y0 = sl + 1  # glass starts here
    v = (yy - y0) / L            # 0 at the neck, 1 at the tip
    # C9 profile: narrow neck, swelling to full width around 35%, then a long taper to a rounded point
    prof = np.where(v < .35, .62 + .38 * np.sin(np.clip(v / .35, 0, 1) * math.pi / 2),
                    np.cos(np.clip((v - .35) / .65, 0, 1) * math.pi / 2) ** .8 * .96 + .04)
    half = Wd / 2 * prof
    u = (xx - cx) / np.maximum(half, 1e-3)
    inside = (v >= 0) & (v <= 1) & (np.abs(u) <= 1)
    edge = np.clip((1 - np.abs(u)) * half * S / 1.5, 0, 1) * np.clip((1 - v) * L * S / 1.2, 0, 1) * np.clip(v * L * S / 1.2 + .3, 0, 1)
    col = np.array(C9[color], float)
    # translucent glass: brightest along the middle where the filament glow shows through, deeper color at the edges
    core = np.exp(-((u / .55) ** 2)) * np.exp(-((v - .42) / .32) ** 2)
    rim = np.abs(u) ** 2.4
    glass = col[None, None] * (.55 + .55 * (1 - rim))[..., None]
    glass = glass + (np.array([255, 250, 225]) - glass) * (core * .78)[..., None]
    # glossy highlight streak on the left side and a small hot spot
    hl = np.exp(-(((u + .45) / .14) ** 2)) * np.exp(-((v - .35) / .22) ** 2) * .7
    glass = glass + (255 - glass) * hl[..., None]
    alpha = np.where(inside, edge * (.88 + .12 * core), 0)
    img = np.zeros((h, w, 4)); img[..., :3] = glass; img[..., 3] = alpha * 255
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGBA')
    # socket: dark green ribbed plastic
    d = ImageDraw.Draw(im)
    sx0, sx1 = (cx - Wd * .36) * S, (cx + Wd * .36) * S
    d.rounded_rectangle([sx0, 0.4 * S, sx1, (sl + 1.4) * S], radius=int(1.2 * S), fill=(24, 62, 32, 255))
    for k in range(4):
        yk = (1.1 + k * .95) * S
        d.line([(sx0 + S * .4, yk), (sx1 - S * .4, yk)], fill=(48, 104, 58, 255), width=max(1, int(.35 * S)))
    d.line([(sx0 + .9 * S, .8 * S), (sx0 + .9 * S, (sl + .9) * S)], fill=(90, 150, 96, 200), width=max(1, int(.4 * S)))
    return im

def glow_sprite(color, r):
    n = int(r * 2 * S); yy, xx = np.mgrid[0:n, 0:n].astype(float); c = n / 2
    d = np.hypot(xx - c, yy - c) / (r * S)
    a = np.clip(np.exp(-(d / .38) ** 2) * .85 + np.exp(-(d / .8) ** 2) * .25, 0, 1) * (d < 1)
    col = np.array(C9[color], float) * .75 + 64
    img = np.dstack([np.broadcast_to(col, (n, n, 3)), a * 255])
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), 'RGBA')

def hang(im, glow, pts, every, start, angle_of, k0=0):
    """Clip C9 bulbs along a garland path. angle_of(x, y) gives the hang direction in radians (0 = straight down)."""
    q = resample(pts, 1.0); i = start; k = k0
    while i < len(q) - 2:
        x, y = q[i]; col = ORDER[k % len(ORDER)]; k += 1
        a = angle_of(x, y) + random.uniform(-.18, .18)
        spr = c9_sprite(col).rotate(-math.degrees(a), resample=Image.BICUBIC, expand=True)
        # the socket sits in the boughs; the bulb hangs out of them
        ox, oy = math.sin(-a) * 8.5, math.cos(a) * 8.5
        paste(im, spr, (x + ox * .55) * S, (y + oy * .55) * S)
        g = glow_sprite(col, 15); paste(glow, g, (x + ox) * S, (y + oy) * S)
        i += every
    return k

def shadow(im, blur=1.6, off=1.6, op=.55):
    a = im.split()[3].filter(ImageFilter.GaussianBlur(S * blur))
    sh = Image.new('RGBA', im.size, (0, 0, 0, 0)); sh.putalpha(a.point(lambda v: int(v * op)))
    base = Image.new('RGBA', im.size, (0, 0, 0, 0)); base.alpha_composite(sh, (0, int(S * off))); base.alpha_composite(im)
    return base

# ---------- garland: across the top, over the corners and down both sides ----------
def garland(out):
    W, H = 560, 124; L, R, T = 20, 540, 14
    im = Image.new('RGBA', (W * S, H * S)); d = ImageDraw.Draw(im); glow = Image.new('RGBA', (W * S, H * S))
    anchors = [L, 150, 280, 410, R]
    top = []
    for a, b in zip(anchors, anchors[1:]):
        mx = (a + b) / 2
        top += bez((a, T), (a + (mx - a) * .6, T + 13), (b - (b - mx) * .6, T + 13), (b, T), 60)
    # over each top corner and down the side, swinging a little out and back in, getting thinner toward the end
    left = bez((L + 2, T - 2), (L - 9, T + 22), (L + 5, T + 58), (L - 3, T + 102), 90)
    right = bez((R - 2, T - 2), (R + 9, T + 22), (R - 5, T + 58), (R + 3, T + 102), 90)
    taper = lambda f: 1.0 - .55 * f
    bough(d, left, 5.2, taper); bough(d, right, 5.2, taper); bough(d, top, 5.6)
    # gathered bunches where the swags are tied up
    for x in anchors:
        for _ in range(3):
            bough(d, bez((x - 6, T - 2), (x - 2, T - 6), (x + 2, T + 3), (x + 7, T - 1), 12), 6.5, scale=1.1)
    # bulbs: hanging straight down from the swags, outward from the side drapes
    k = hang(im, glow, top, 26, 11, lambda x, y: 0)
    hang(im, glow, left, 23, 14, lambda x, y: .95, k)
    hang(im, glow, right, 23, 14, lambda x, y: -.95, k + 2)
    # a few needles back over the sockets so the bulbs sit in the garland
    d2 = ImageDraw.Draw(im)
    for pts in (top, left, right):
        needles(d2, resample(pts, 2.6), [(GM, 2, 4.6, (3.4, 6), .42), (GT, 1, 3.8, (2.4, 4), .34)])
    shadow(im).resize((W * OUT, H * OUT), Image.LANCZOS).save(f'{out}/xmas-garland.webp', 'WEBP', quality=88, method=6)
    glow.resize((W * OUT, H * OUT), Image.LANCZOS).save(f'{out}/xmas-glow.webp', 'WEBP', quality=80, method=6)

# ---------- wreath ----------
def velvet(im, poly_pts, base=(176, 14, 24), dark=(70, 0, 10), light_dir=(-.5, -.8)):
    """Fill a polygon with a shaded red velvet look: darker toward its edges, lighter toward the light."""
    m = Image.new('L', im.size); ImageDraw.Draw(m).polygon([(x * S, y * S) for x, y in poly_pts], fill=255)
    m = m.filter(ImageFilter.GaussianBlur(S * .3))
    A = np.asarray(m, float) / 255
    inner = np.asarray(m.filter(ImageFilter.GaussianBlur(S * 1.6)), float) / 255
    ys, xs = np.nonzero(A > 0)
    if not len(xs): return
    cx, cy = xs.mean(), ys.mean(); yy, xx = np.mgrid[0:A.shape[0], 0:A.shape[1]]
    lit = np.clip(.55 + ((xx - cx) * light_dir[0] + (yy - cy) * light_dir[1]) / (S * 14), 0, 1)
    k = np.clip(inner * 1.3, 0, 1) * (.55 + .6 * lit)
    col = np.array(dark)[None, None] + (np.array(base) - np.array(dark))[None, None] * k[..., None]
    sheen = np.clip((inner - .75) / .25, 0, 1) * lit * .25
    col = col + (255 - col) * sheen[..., None]
    layer = Image.fromarray(np.dstack([np.clip(col, 0, 255), A * 255]).astype(np.uint8), 'RGBA')
    im.alpha_composite(layer)

def wreath(out):
    W, H = 120, 130; cx, cy, R = 60, 72, 38
    im = Image.new('RGBA', (W * S, H * S)); d = ImageDraw.Draw(im)
    for rr, sp in ((R - 6, 6.0), (R, 7.0), (R + 6, 5.6)):
        ring = [(cx + rr * math.cos(t), cy + rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 220)]
        bough(d, ring, sp, scale=1.15)
    # holly berries and small gold and red ornaments tucked in
    for t in np.linspace(0, 2 * math.pi, 16, endpoint=False):
        if abs(t + math.pi / 2) < .5: continue           # the bow covers the top
        t2 = t + random.uniform(-.12, .12); rr = R + random.uniform(-6, 6)
        x, y = cx + rr * math.cos(t2), cy + rr * math.sin(t2)
        if random.random() < .45:
            paste(im, sphere(random.uniform(3.4, 4.2) * S, (224, 178, 70), (96, 62, 10), 60, 1.0), x * S, y * S)
        else:
            for _ in range(3):
                paste(im, sphere(random.uniform(1.8, 2.4) * S, (170, 12, 30), (62, 0, 12)), (x + random.uniform(-3, 3)) * S, (y + random.uniform(-3, 3)) * S)
    d2 = ImageDraw.Draw(im)
    for rr in (R - 3, R + 3):
        ring = [(cx + rr * math.cos(t), cy + rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 120)]
        needles(d2, resample(ring, 2.4), [(GM, 2, 5, (3.6, 6.4), .44), (GT, 1, 4, (2.6, 4.2), .34)])
    # red velvet bow at the top: two loops, two tails hanging down over the wreath, a knot
    bx, by = cx, cy - R - 2
    velvet(im, [(bx - 2, by + 2), (bx + 6, by + 22), (bx + 11, by + 34), (bx + 16, by + 30), (bx + 12, by + 20), (bx + 5, by + 2)])
    velvet(im, [(bx + 2, by + 2), (bx - 6, by + 22), (bx - 13, by + 32), (bx - 17, by + 27), (bx - 12, by + 19), (bx - 5, by + 2)])
    loop = lambda s: [(bx + s * (2 + 20 * math.sin(t) ** 1.0 * (1 - .15 * math.cos(t))), by - 11 * math.sin(2 * t) * .9 - 2 + 4 * math.sin(t)) for t in np.linspace(0, math.pi, 40)]
    velvet(im, loop(1)); velvet(im, loop(-1))
    velvet(im, [(bx - 5, by - 6), (bx + 5, by - 6), (bx + 6, by + 5), (bx - 6, by + 5)], base=(196, 22, 32))
    shadow(im, 1.8, 2, .6).resize((W * OUT, H * OUT), Image.LANCZOS).save(f'{out}/xmas-wreath.webp', 'WEBP', quality=88, method=6)

# ---------- presents ----------
def noise(h, w, s):
    n = np.random.standard_normal((h, w)); return np.asarray(Image.fromarray(((n * 20 + 128).clip(0, 255)).astype(np.uint8)).filter(ImageFilter.GaussianBlur(s)), float) / 128 - 1

def face(canvas, alpha, origin, ex, ey, colfn):
    """Paint a parallelogram face: origin + u*ex + v*ey for u, v in [0, 1]; colfn(u, v) -> (h, w, 3) colors."""
    H, W = alpha.shape
    pts = np.array([origin, origin + ex, origin + ex + ey, origin + ey]) * S
    x0, y0 = np.floor(pts.min(0)).astype(int); x1, y1 = np.ceil(pts.max(0)).astype(int)
    x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, W), min(y1, H)
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(float) / S
    M = np.array([[ex[0], ey[0]], [ex[1], ey[1]]]); Mi = np.linalg.inv(M)
    px, py = xx - origin[0], yy - origin[1]
    u = Mi[0, 0] * px + Mi[0, 1] * py; v = Mi[1, 0] * px + Mi[1, 1] * py
    inside = (u >= 0) & (u <= 1) & (v >= 0) & (v <= 1)
    col = colfn(np.clip(u, 0, 1), np.clip(v, 0, 1))
    sub = canvas[y0:y1, x0:x1]; sub[inside] = col[inside]; alpha[y0:y1, x0:x1][inside] = 1

def present(canvas, alpha, x, y, w, h, dpt, paper, pattern, ribbon, rng):
    """Box with its front-bottom-left corner at (x, y). The top recedes up and to the right. Light comes from the upper left."""
    dx, dy = dpt * .55, -dpt * .42
    O = np.array([x, y - h], float)
    rib = np.array(ribbon, float); pap = np.array(paper, float); pat = np.array(pattern[1], float) if pattern else None
    RW = 9.0  # ribbon width, px
    def paper_col(u, v, lu, lv, shade, rib_u=None, rib_v=None):
        """u, v in 0-1 across a face that is lu x lv px."""
        c = np.broadcast_to(pap, u.shape + (3,)).copy()
        if pattern and pattern[0] == 'stripe':
            m = ((u * lu + v * lv * .8) / 9 % 1) < .4; c[m] = pat
        elif pattern and pattern[0] == 'dots':
            m = (((u * lu / 8) % 1 - .5) ** 2 + ((v * lv / 8) % 1 - .5) ** 2) < .055; c[m] = pat
        c = c + noise(*u.shape, 1.0)[..., None] * 5
        c = c * shade
        for val, L, ref in ((rib_u, lu, u), (rib_v, lv, v)):
            if val is None: continue
            t = np.abs(ref - val) * L / (RW / 2)
            m = t < 1
            satin = (1.32 - .5 * t ** 1.5) * (1 + .06 * np.sin(ref * L * 1.3))
            c[m] = rib[None, :] * satin[m][:, None] * shade[m]
            e = (t > .88) & (t < 1); c[e] = c[e] * .7
        return np.clip(c, 0, 255)
    def front(u, v):  return paper_col(u, v, w, h, (1.02 - .22 * u - .08 * v)[..., None], rib_u=.5)
    def side(u, v):   return paper_col(u, v, dpt, h, (.62 - .1 * u - .06 * v)[..., None], rib_u=.5)
    def topf(u, v):
        c = paper_col(u, 1 - v, w, dpt, (1.14 - .16 * u + .06 * v)[..., None], rib_u=.5, rib_v=.5)
        n = noise(*u.shape, 2.2); m = np.clip((v - .35) * 2.2 + n * 1.4 - .3, 0, 1)[..., None]
        return c * (1 - m * .9) + np.array([246, 250, 255]) * m * .9
    face(canvas, alpha, O, np.array([w, 0.]), np.array([0., h]), front)
    face(canvas, alpha, O + [w, 0], np.array([dx, dy]), np.array([0., h]), side)
    face(canvas, alpha, O, np.array([w, 0.]), np.array([dx, dy]), topf)
    return O + np.array([w / 2 + dx / 2, dy / 2])

def bow(im, x, y, s, col):
    base = tuple(int(c) for c in col); dark = tuple(int(c * .45) for c in col)
    for sgn in (1, -1):
        pts = [(x + sgn * (1 + 11 * s * math.sin(t)), y - 7 * s * math.sin(2 * t) * .9 - 1.5 * s + 2.5 * s * math.sin(t)) for t in np.linspace(0, math.pi, 30)]
        velvet(im, pts, base=base, dark=dark)
        velvet(im, [(x, y), (x + sgn * 4 * s, y + 7 * s), (x + sgn * 7 * s, y + 9 * s), (x + sgn * 5 * s, y + 4 * s), (x + sgn * 2 * s, y)], base=base, dark=dark)
    velvet(im, [(x - 2.4 * s, y - 2.6 * s), (x + 2.4 * s, y - 2.6 * s), (x + 2.6 * s, y + 2 * s), (x - 2.6 * s, y + 2 * s)], base=tuple(min(255, int(c * 1.1)) for c in col), dark=dark)

def presents(out):
    W, H = 300, 96
    rng = random.Random(4)
    G = 86  # ground line of the pile
    # back row first, then front row (each later box covers earlier ones)
    boxes = [  # x, y(ground), w, h, depth, paper, pattern, ribbon
        (70, G - 10, 46, 40, 34, (24, 92, 52), ('stripe', (236, 230, 214)), (200, 24, 36)),
        (162, G - 12, 54, 30, 40, (200, 30, 40), ('dots', (246, 240, 226)), (232, 196, 96)),
        (112, G - 6, 40, 52, 30, (232, 226, 210), ('stripe', (198, 32, 44)), (28, 110, 60)),
        (40, G, 50, 30, 30, (196, 156, 60), None, (170, 18, 30)),
        (204, G - 2, 44, 36, 30, (30, 64, 140), ('dots', (232, 196, 96)), (236, 232, 222)),
        (140, G + 2, 48, 26, 34, (170, 20, 32), None, (232, 196, 96)),
        (88, G + 3, 34, 22, 26, (40, 120, 70), ('dots', (226, 32, 44)), (246, 240, 226)),
    ]
    bows = []; im = Image.new('RGBA', (W * S, H * S))
    for x, y, w, h, dpt, p, pat, rib in boxes:
        canvas = np.zeros((H * S, W * S, 3)); alpha = np.zeros((H * S, W * S))
        top = present(canvas, alpha, x, y, w, h, dpt, p, pat, rib, rng)
        layer = Image.fromarray(np.dstack([canvas, alpha * 255]).astype(np.uint8), 'RGBA')
        ed = layer.split()[3].filter(ImageFilter.FIND_EDGES).filter(ImageFilter.GaussianBlur(S * .3))
        dk = Image.new('RGBA', layer.size, (0, 0, 0, 0)); dk.putalpha(ed.point(lambda v: int(min(255, v * .35))))
        layer.alpha_composite(dk)
        # contact shadow on the boxes already behind it
        sh = layer.split()[3].filter(ImageFilter.GaussianBlur(S * 3.2))
        tmp = Image.new('L', layer.size); tmp.paste(sh, (int(-S * 2.5), int(S * 1.5)))
        ia = np.asarray(im, float); ta = np.asarray(tmp, float)[..., None] / 255
        ia[..., :3] *= (1 - ta * .55); im = Image.fromarray(ia.astype(np.uint8), 'RGBA')
        im.alpha_composite(layer)
        bows.append((top, rib, min(w, dpt) / 40))
    for (bx, by), rib, s in bows:
        bow(im, bx, by, max(.75, min(1.3, s * 1.15)), rib)
    # snow drift in front and around the base, with cold blue shadow
    snow = Image.new('RGBA', im.size); sd = ImageDraw.Draw(snow)
    pts = [(0, H)] + [(x, G + 2 - 6 * math.exp(-((x - 150) / 110) ** 2) + 2.4 * math.sin(x / 9) + 1.5 * math.sin(x / 3.7)) for x in range(0, W + 1, 2)] + [(W, H)]
    sd.polygon([(x * S, y * S) for x, y in pts], fill=(240, 246, 252, 255))
    sn = np.asarray(snow, float); yy = np.mgrid[0:sn.shape[0], 0:sn.shape[1]][0] / S
    shade = np.clip((yy - G + 4) / 10, 0, 1)
    sn[..., :3] = sn[..., :3] * (1 - .12 * shade[..., None]) + np.array([-18, -8, 0]) * (1 - shade[..., None])
    edge = np.clip(np.minimum(np.abs(np.arange(sn.shape[1]) / S - 0), np.abs(np.arange(sn.shape[1]) / S - W)) / 26, 0, 1)
    sn[..., 3] *= edge[None, :]
    im.alpha_composite(Image.fromarray(np.clip(sn, 0, 255).astype(np.uint8), 'RGBA'))
    shadow(im, 2.2, 2, .55).resize((W * OUT, H * OUT), Image.LANCZOS).save(f'{out}/xmas-presents.webp', 'WEBP', quality=88, method=6)

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '.'
    which = sys.argv[2:] or ['garland', 'wreath', 'presents']
    for k in which: globals()[k](out); print(k, 'ok')
