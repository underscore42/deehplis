#!/usr/bin/env python3
"""DEEHPLIS dry run: the player ship and enemies as flat-shaded polygon models, seen from
behind and above, pre-rendered into 2bpp sprite frames; and three mock 160x152 screens,
one per background idea (starfield, polygon terrain, wireframe grid). All original."""
import os, sys, math, random
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkmech_dry import box, wedge, rz, ry, rx, deg, Part

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.join(HERE, '..', 'design')
LIGHT = np.array([-0.35, 0.55, 0.76]); LIGHT /= np.linalg.norm(LIGHT)
PITCH = -58          # camera: tip the model so we see its top and its tail

def render(parts, W, H, R=np.eye(3), s=1.0, shade=0.42):
    """ortho render, model +y = up the screen, +z = toward the viewer"""
    img = Image.new('P', (W, H), 0); d = ImageDraw.Draw(img); polys = []
    for prt in parts:
        for v, col in prt.faces:
            p = (v @ R.T) * s
            X, Y, Z = p[:, 0], p[:, 1], p[:, 2]
            n = np.cross(p[1] - p[0], p[2] - p[0]); ln = np.linalg.norm(n)
            if ln < 1e-6: continue
            n /= ln
            if n[2] <= 0: continue
            c = 3 if col == 'accent' else (1 if np.dot(n, LIGHT) > shade else 2)
            polys.append((Z.mean(), list(zip(W / 2 + X, H / 2 - Y)), c))
    for _, pts, c in sorted(polys, key=lambda t: t[0]):
        d.polygon(pts, fill=c)
    return np.array(img, np.uint8)

def tiles_used(idx):
    return sum(1 for r in range(idx.shape[0] // 8) for c in range(idx.shape[1] // 8)
               if idx[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8].any())

FWD = rz(deg(90))     # wedge() points +x; turn it to point up the screen (+y)

# ------------------------------------------------------------------ the player ship
def ship():
    P = []
    P.append(wedge(np.array([0.0, 2.0, 0.0]), (20.0, 4.6, 3.6), FWD, 'hull', 'body', taper=0.2))
    P.append(wedge(np.array([0.0, 5.0, 1.6]), (6.0, 2.0, 1.2), FWD, 'accent', 'canopy', taper=0.5))
    for sd in (-1, 1):
        # swept wing: a long thin box angled back from the body, a cranked tip
        P.append(box(np.array([sd * 6.0, -3.0, -0.3]), (10.0, 4.4, 0.9), rz(deg(sd * -24)), 'hull', 'wing'))
        P.append(box(np.array([sd * 10.6, -6.2, -0.3]), (3.4, 4.2, 0.9), rz(deg(sd * -8)), 'hull', 'tip'))
        P.append(box(np.array([sd * 2.9, -6.4, 0.2]), (2.4, 6.0, 2.4), np.eye(3), 'hull', 'engine'))
        P.append(box(np.array([sd * 2.9, -9.6, 0.2]), (1.8, 0.8, 1.8), np.eye(3), 'accent', 'flame'))
        P.append(box(np.array([sd * 2.6, -6.0, 2.4]), (0.6, 3.6, 2.6), np.eye(3), 'hull', 'fin'))
    return P

def ship_frame(bank):
    R = rx(deg(PITCH)) @ ry(deg(bank))
    return render(ship(), 32, 24, R, 1.0)

# ------------------------------------------------------------------ enemies (original)
def dart():
    """a small forward-swept arrowhead with an orange eye; flies down the screen at you"""
    P = [wedge(np.array([0.0, 0.0, 0.0]), (11.0, 3.0, 2.4), rz(deg(-90)), 'hull', 'body', taper=0.15)]
    for sd in (-1, 1):
        P.append(box(np.array([sd * 3.4, 2.2, 0.0]), (6.0, 2.0, 0.7), rz(deg(sd * 35)), 'hull', 'wing'))
    P.append(box(np.array([0.0, -1.0, 1.4]), (1.6, 2.2, 0.8), np.eye(3), 'accent', 'eye'))
    return P

def wheel(t):
    """a spoked ring that spins as it rolls in"""
    P = [box(np.zeros(3), (3.0, 3.0, 3.0), rz(deg(45 + t)), 'accent', 'hub')]
    for k in range(6):
        a = t + k * 60
        c = np.array([math.cos(deg(a)) * 6.0, math.sin(deg(a)) * 6.0, 0.0])
        P.append(box(c, (3.4, 2.4, 2.0), rz(deg(a)), 'hull', 'rim'))
        P.append(box(c * 0.5, (3.0, 0.8, 0.8), rz(deg(a)), 'hull', 'spoke'))
    return P

def frigate():
    """a gunship with a long prow pointing at you, side pods and two turrets"""
    P = [wedge(np.array([0.0, -2.0, 0.0]), (20.0, 7.0, 3.4), rz(deg(-90)), 'hull', 'prow', taper=0.3),
         box(np.array([0.0, 6.0, 1.6]), (5.0, 6.0, 2.4), np.eye(3), 'hull', 'bridge'),
         box(np.array([0.0, -11.0, 0.4]), (2.0, 1.2, 1.4), np.eye(3), 'accent', 'eye')]
    for sd in (-1, 1):
        P.append(box(np.array([sd * 6.6, 3.0, 0.0]), (3.2, 12.0, 3.0), rz(deg(sd * 6)), 'hull', 'pod'))
        P.append(box(np.array([sd * 6.8, -3.6, 0.0]), (2.0, 1.4, 2.0), np.eye(3), 'accent', 'gun'))
        P.append(box(np.array([sd * 3.6, 1.0, 2.2]), (2.4, 2.4, 1.4), np.eye(3), 'hull', 'turret'))
    return P

def enemy_frames():
    Rv = rx(deg(-40))
    out = [('DART  (3 sizes: flying in)', [render(dart(), 16, 16, Rv, s) for s in (0.55, 0.8, 1.0)]),
           ('WHEEL  (spins)', [render(wheel(t), 16, 16, Rv @ rx(deg(30)), 0.95) for t in (0, 20, 40)]),
           ('FRIGATE  (banks)', [render(frigate(), 24, 24, Rv @ ry(deg(b)), 0.95) for b in (-20, 0, 20)])]
    return out

# ------------------------------------------------------------------ palettes (NGPC-ish 4-colour sets)
SHIP = {1: (236, 238, 244), 2: (128, 134, 150), 3: (120, 170, 255)}      # white/grey, blue-violet lights
FOE = {1: (200, 204, 214), 2: (96, 100, 116), 3: (255, 96, 60)}           # grey plates, red-orange
def col(idx, pal, bg=(6, 7, 14)):
    a = np.zeros(idx.shape + (3,), np.uint8); a[:] = bg
    for k, c in pal.items(): a[idx == k] = c
    return a

def stamp(img, idx, pal, x, y):
    h, w = idx.shape; m = idx > 0
    sub = img[y:y + h, x:x + w]
    sub[m] = col(idx, pal)[m]

# ------------------------------------------------------------------ backgrounds
W, H = 160, 152
def bg_stars(seed=3):
    img = np.zeros((H, W, 3), np.uint8); img[:] = (4, 5, 12)
    r = random.Random(seed)
    for _ in range(70):
        x, y = r.randrange(W), r.randrange(H); b = r.choice((60, 110, 200))
        img[y, x] = (b, b, min(255, b + 30))
    return img

def project(x, z, h, cam_h=22.0, f=88.0, horizon=26):
    return 80 + f * x / z, horizon + f * (cam_h - h) / z

def bg_terrain(seed=5):
    img = Image.new('RGB', (W, H), (4, 5, 12)); d = ImageDraw.Draw(img)
    r = random.Random(seed)
    NX, NZ = 18, 26
    hts = [[0.0] * (NX + 1) for _ in range(NZ + 1)]
    for zi in range(NZ + 1):
        for xi in range(NX + 1):
            hts[zi][xi] = (math.sin(xi * 0.9 + zi * 0.4) + math.sin(zi * 0.7 - xi * 0.3) + r.random() * 0.8) * 3.0
            if abs(xi - NX / 2) < 2.5: hts[zi][xi] *= 0.25            # a valley to fly down
    shades = [(22, 26, 44), (40, 46, 74), (70, 80, 120)]
    for zi in range(NZ - 1, -1, -1):
        z0, z1 = 4.0 + zi * 4.0, 8.0 + zi * 4.0
        for xi in range(NX):
            x0, x1 = (xi - NX / 2) * 8.0, (xi + 1 - NX / 2) * 8.0
            q = [(x0, z0, hts[zi][xi]), (x1, z0, hts[zi][xi + 1]), (x1, z1, hts[zi + 1][xi + 1]), (x0, z1, hts[zi + 1][xi])]
            pts = [project(x, z, h) for x, z, h in q]
            slope = (hts[zi + 1][xi] - hts[zi][xi]) + (hts[zi][xi + 1] - hts[zi][xi]) * 0.5
            k = 0 if slope > 1.5 else (1 if slope > -1.0 else 2)
            d.polygon(pts, fill=shades[k])
    return np.array(img)

def bg_grid(phase=0.4):
    img = Image.new('RGB', (W, H), (4, 5, 12)); d = ImageDraw.Draw(img)
    g = (40, 90, 160)
    for xi in range(-12, 13):
        a = project(xi * 10.0, 4.0, 0); b = project(xi * 10.0, 140.0, 0)
        d.line([a, project(xi * 10.0, 40.0, 0)], fill=g)        # verticals fade out before the horizon
        d.line([project(xi * 10.0, 40.0, 0), b], fill=(26, 56, 100))
    last = None
    for zi in range(0, 34):
        z = 4.0 + (zi + phase) * 4.0
        y = project(0, z, 0)[1]
        if last is not None and last - y < 4: continue          # drop lines that crowd the horizon
        if y < H: d.line([(0, y), (W, y)], fill=g if z < 60 else (26, 56, 100)); last = y
    d.line([(0, 26), (W, 26)], fill=(60, 120, 200))
    return np.array(img)

def mock(bg, name):
    img = bg.copy()
    ef = {n.split()[0]: f for n, f in enemy_frames()}
    stamp(img, ef['FRIGATE'][1], FOE, 68, 28)
    stamp(img, ef['DART'][0], FOE, 30, 40); stamp(img, ef['DART'][1], FOE, 112, 54); stamp(img, ef['DART'][2], FOE, 50, 70)
    stamp(img, ef['WHEEL'][1], FOE, 118, 86)
    stamp(img, ship_frame(-20), SHIP, 64, 112)
    pim = Image.fromarray(img); d = ImageDraw.Draw(pim)
    for k in range(4):                                     # your shots: twin blue-white bolts
        y = 104 - k * 16
        d.line([(76, y), (76, y - 5)], fill=(180, 210, 255)); d.line([(84, y), (84, y - 5)], fill=(180, 210, 255))
    for x, y in ((122, 100), (126, 108), (40, 58)):        # enemy shots: white
        d.rectangle([x, y, x + 1, y + 1], fill=(255, 255, 255))
    d.rectangle([0, 0, 159, 7], fill=(0, 0, 0))
    d.text((1, -2), 'SH', fill=(120, 170, 255))
    for i in range(40): d.line([(16 + i, 2), (16 + i, 5)], fill=(120, 170, 255) if i < 30 else (30, 30, 40))
    d.text((108, -2), '004200', fill=(230, 230, 230))
    return pim

def sheet():
    S = 6
    banks = (-40, -20, 0, 20, 40)
    rows = [('SHIP: BANK -40 / -20 / 0 / 20 / 40 (32 x 24)', [ship_frame(b) for b in banks], SHIP)]
    rows += [(n, f, FOE) for n, f in enemy_frames()]
    cw = max(f[0].shape[1] for _, f, _ in rows) * S + 12
    im = Image.new('RGB', (12 + 5 * cw, 12 + sum(f[0].shape[0] * S + 34 for _, f, _ in rows)), (14, 14, 20))
    d = ImageDraw.Draw(im); y = 12; out = []
    for name, frs, pal in rows:
        d.text((12, y), name, fill=(220, 220, 220))
        for i, idx in enumerate(frs):
            n = tiles_used(idx); out.append((name.split()[0], i, n))
            a = col(idx, pal, (14, 14, 20))
            im.paste(Image.fromarray(a).resize((idx.shape[1] * S, idx.shape[0] * S), Image.NEAREST), (12 + i * cw, y + 14))
            d.text((14 + i * cw, y + 16 + idx.shape[0] * S), '%d sprites' % n, fill=(160, 160, 170))
        y += frs[0].shape[0] * S + 34
    im.save(os.path.join(DESIGN, 'dryrun_ships.png'))
    return out

if __name__ == '__main__':
    os.makedirs(DESIGN, exist_ok=True)
    for name, i, n in sheet(): print('%-8s %d: %2d sprites' % (name, i, n))
    shots = [mock(bg_stars(), 'stars'), mock(bg_terrain(), 'terrain'), mock(bg_grid(), 'grid')]
    lab = ['1  STARFIELD', '2  POLYGON TERRAIN', '3  WIREFRAME GRID']
    im = Image.new('RGB', (3 * 160 * 3 + 24, 152 * 3 + 30), (14, 14, 20)); d = ImageDraw.Draw(im)
    for k, s in enumerate(shots):
        im.paste(s.resize((480, 456), Image.NEAREST), (k * 492, 26))
        d.text((k * 492 + 4, 8), lab[k], fill=(220, 220, 220))
        s.resize((480, 456), Image.NEAREST).save(os.path.join(DESIGN, 'dryrun_screen_%d.png' % (k + 1)))
    im.save(os.path.join(DESIGN, 'dryrun_backgrounds.png'))
