#!/usr/bin/env python3
"""REDXEHT dry run 2: the same polygon mech at ~36 px tall, a real 3D turn, green lights,
new angular spinning enemies, and a mock screen in the darker style. All original."""
import os, math, sys
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkmech_dry as M
from mkmech_dry import box, wedge, rz, ry, rx, deg, dirv, Part, tiles_used

DESIGN = M.DESIGN
SC = 0.75                          # 48 -> 36 px
FW, FH = 40, 40                    # 5 x 5 tiles
HIPX, HIPY = 17, 17

PAL = {0: (8, 9, 14), 1: (236, 238, 244), 2: (128, 134, 150), 3: (80, 255, 110)}      # white/grey hull, green lights
EPAL = {0: (8, 9, 14), 1: (200, 204, 214), 2: (96, 100, 116), 3: (255, 128, 40)}      # grey plates, orange cores
def colour(idx, pal):
    a = np.zeros(idx.shape + (3,), np.uint8)
    for k, c in pal.items(): a[idx == k] = c
    return a

def xform(parts, R, s):
    return [Part(p.name, [((v @ R.T) * s, c) for v, c in p.faces]) for p in parts]

def render(parts, W, H, ox, oy, turn=0.0, s=SC):
    return M.render(xform(parts, ry(deg(turn)), s), W, H, ox, oy)

def mech36(p, turn=0.0):
    return render(M.mech(p), FW, FH, HIPX, HIPY, turn)

# ------------------------------------------------------------------ new enemies: angular, spinning
def prism(n, r, h, R, centre, col, name, ang0=0.0):
    """an n-sided prism along local y"""
    top = [np.array([math.cos(ang0 + 2 * math.pi * k / n) * r, h / 2, math.sin(ang0 + 2 * math.pi * k / n) * r]) for k in range(n)]
    bot = [t - [0, h, 0] for t in top]
    tv = np.array(top) @ R.T + centre; bv = np.array(bot) @ R.T + centre
    faces = [(tv[::-1], col), (bv, col)]
    for k in range(n):
        j = (k + 1) % n
        faces.append((np.array([tv[k], tv[j], bv[j], bv[k]]), col))
    return Part(name, faces)

def hexer(spin):
    """a hex plate spinning edge-on and back, an orange core through the middle"""
    R = rx(deg(70)) @ rz(deg(spin))
    return [prism(6, 6.5, 2.0, R, np.zeros(3), 'hull', 'plate'),
            prism(6, 2.6, 3.4, R, np.zeros(3), 'accent', 'core', ang0=math.pi / 6)]

def chevron(spin):
    """a dart: two swept blades and a core, rolling as it flies"""
    R = rx(deg(spin))
    P = []
    for side in (-1, 1):
        Rb = R @ rz(deg(side * 35))
        P.append(box(R @ np.array([-2.0, side * 2.6, 0.0]), (9.0, 2.2, 2.0), Rb, 'hull', 'blade'))
    P.append(box(np.array([2.2, 0.0, 0.0]), (3.0, 3.0, 3.0), R @ rx(deg(45)), 'accent', 'core'))
    return P

def splitring(rot):
    """a ring of eight plates around a core; the two halves part to fire, then close"""
    tilt = rx(deg(35))
    P = [box(np.zeros(3), (3.4, 3.4, 3.4), ry(deg(rot)) @ rz(deg(45)), 'accent', 'core')]
    gap = 2.2 * math.sin(deg(rot * 2)) ** 2
    for k in range(8):
        a = 22.5 + k * 45 + rot * 0.5
        side = 1 if math.cos(deg(a)) >= 0 else -1
        c = np.array([math.cos(deg(a)) * 5.0 + side * gap, math.sin(deg(a)) * 5.0, 0.0])
        P.append(box(tilt @ c, (2.4, 3.0, 2.6), tilt @ rz(deg(a)), 'hull', 'seg'))
    return P

def stacker(t):
    """stacked plates that slide apart to show the core, then shut"""
    o = (0.0, 1.2, 2.4)[t]
    P = [box(np.zeros(3), (3.6, 2.4, 3.6), ry(deg(45)), 'accent', 'core')]
    for k, y in enumerate((-1, 1)):
        P.append(box(np.array([0.0, y * (3.0 + o), 0.0]), (11.0, 2.4, 7.0), ry(deg(25)), 'hull', 'plate'))
        P.append(box(np.array([0.0, y * (5.2 + o), 0.0]), (7.0, 2.0, 5.0), ry(deg(25)), 'hull', 'cap'))
    return P

ENEMIES = [('HEXER  (spins)', [hexer(a) for a in (0, 30, 60, 90)], 16, 16),
           ('CHEVRON (rolls)', [chevron(a) for a in (0, 45, 90, 135)], 16, 16),
           ('SPLIT RING (opens)', [splitring(a) for a in (0, 30, 60, 90)], 16, 16),
           ('STACKER (opens)', [stacker(t) for t in (0, 1, 2)], 16, 16),
           ('DRONE (old, 36 scale)', [M.drone(a) for a in (0, 45, 90, 135)], 16, 16)]

def enemy_idx(parts, W=16, H=16, s=1.0):
    return M.render(xform(parts, np.eye(3), s), W, H, W // 2, H // 2)

# ------------------------------------------------------------------ sheet
TURN = [0, 30, 60, 90]            # 90 faces the camera-ish; play 0..90 then the H-flipped frames back
def sheet():
    S = 5
    rows = [('WALK (36 px)', [mech36(p) for p in M.WALK]),
            ('TURN: A REAL ROTATION, 0 / 30 / 60 / 90 DEG (H-FLIP FINISHES IT)', [mech36(M.ROBOT, t) for t in TURN]),
            ('TRANSFORM', [mech36(p) for p in M.TRANSFORM]),
            ('JET: LEVEL, CLIMB, DIVE', [mech36(p) for p in M.JETS])]
    cols = max(len(r[1]) for r in rows)
    W = cols * (FW * S + 12) + 12; H = len(rows) * (FH * S + 40) + 20
    im = Image.new('RGB', (W, H), (14, 14, 20)); d = ImageDraw.Draw(im); counts = []
    for ri, (name, frs) in enumerate(rows):
        y = 12 + ri * (FH * S + 40)
        d.text((12, y), name, fill=(220, 220, 220))
        for ci, idx in enumerate(frs):
            n = tiles_used(idx); counts.append((name.split(':')[0].split(' (')[0], ci, n))
            a = colour(idx, PAL)
            for k in range(0, FH, 8): a[k, :] = np.maximum(a[k, :], 34)
            for k in range(0, FW, 8): a[:, k] = np.maximum(a[:, k], 34)
            x = 12 + ci * (FW * S + 12)
            im.paste(Image.fromarray(a).resize((FW * S, FH * S), Image.NEAREST), (x, y + 16))
            d.text((x + 2, y + 18 + FH * S), '%d sprites' % n, fill=(160, 160, 170))
    im.save(os.path.join(DESIGN, 'dryrun36_mech.png'))
    S = 8
    W = 12 + max(len(f) * (w * S + 12) for _, f, w, h in ENEMIES)
    H = 12 + sum(h * S + 34 for _, f, w, h in ENEMIES)
    im = Image.new('RGB', (W, H), (14, 14, 20)); d = ImageDraw.Draw(im); y = 12
    for name, frs, w, h in ENEMIES:
        d.text((12, y), name, fill=(220, 220, 220))
        for ci, parts in enumerate(frs):
            idx = enemy_idx(parts, w, h, 1.0 if 'old' not in name else 0.9)
            n = tiles_used(idx); counts.append((name.split(' ')[0], ci, n))
            x = 12 + ci * (w * S + 12)
            im.paste(Image.fromarray(colour(idx, EPAL)).resize((w * S, h * S), Image.NEAREST), (x, y + 14))
            d.text((x + 2, y + 16 + h * S), '%d sprites' % n, fill=(160, 160, 170))
        y += h * S + 34
    im.save(os.path.join(DESIGN, 'dryrun36_enemies.png'))
    return counts

# ------------------------------------------------------------------ mock screen
def screen():
    W, H = 160, 152
    img = np.zeros((H, W, 3), np.uint8); img[:] = (8, 9, 14)
    slab = np.full((8, 8, 3), (58, 60, 70), np.uint8)
    slab[0, :] = (92, 96, 108); slab[:, 0] = (92, 96, 108)
    slab[7, :] = (30, 31, 38); slab[:, 7] = (30, 31, 38)
    seam = slab.copy(); seam[3:5, 1:7] = (30, 31, 38); seam[4, 2:6] = (60, 200, 90)
    solid = set()
    def put(tx, ty, t=None):
        img[ty*8:(ty+1)*8, tx*8:(tx+1)*8] = slab if t is None else t; solid.add((tx, ty))
    for tx in range(20):
        put(tx, 0); put(tx, 1, seam if tx % 4 == 1 else None)
        if tx in (0, 1, 2, 8, 9, 10, 11): put(tx, 2)
        put(tx, 16); put(tx, 17)
        if tx < 7: put(tx, 15)
    for tx in range(12, 20): put(tx, 11, seam if tx == 15 else None)
    for ty in range(3, 8): put(17, ty, seam if ty == 5 else None)
    for tx in range(6, 10): put(tx, 8)
    hud_y = 144
    # mech on the low floor, facing right
    m = mech36(M.WALK[2]); mm = colour(m, PAL); sel = m > 0
    mx, my = 18, 120 - FH
    img[my:my + FH, mx:mx + FW][sel] = mm[sel]
    # enemies
    targets = []
    def stamp(parts, x, y, flipv=False, aim=True):
        idx = enemy_idx(parts); a = colour(idx, EPAL); k = idx > 0
        if flipv: a = a[::-1]; k = k[::-1]
        img[y:y + 16, x:x + 16][k] = a[k]
        if aim: targets.append((x + 8, y + 8))
    stamp(hexer(30), 92, 38); stamp(chevron(45), 118, 62); stamp(splitring(60), 70, 92)
    stamp(stacker(2), 132, 72 + 0, aim=False); stamp(hexer(60), 136, 24, aim=False)
    stamp(M.crawler(0), 40, 24, flipv=True, aim=False)
    pim = Image.fromarray(img); d = ImageDraw.Draw(pim)
    lens = (mx + HIPX + 4, my + FH - 1 - (HIPY + 8))
    for tx, ty in sorted(targets, key=lambda p: (p[0] - lens[0]) ** 2 + (p[1] - lens[1]) ** 2)[:3]:
        d.line([lens, (tx, ty)], fill=(80, 255, 110))
    for k in range(3):
        sx, sy = 128 - k * 8, 76 + k * 4
        d.rectangle([sx, sy, sx + 1, sy + 1], fill=(255, 255, 255))
    # HUD: one 8 px row at the bottom
    d.rectangle([0, hud_y, 159, 151], fill=(0, 0, 0))
    d.text((1, hud_y - 2), 'EN', fill=(220, 220, 220))
    for i in range(48):
        c = (80, 255, 110) if i < 30 else ((255, 160, 40) if i < 36 else (40, 40, 48))
        d.line([(15 + i, hud_y + 2), (15 + i, hud_y + 5)], fill=c if i < 36 else (40, 40, 48))
    d.text((66, hud_y - 2), 'SH', fill=(80, 255, 110))
    d.text((104, hud_y - 2), '012300', fill=(220, 220, 220))
    pim.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(DESIGN, 'dryrun36_screen.png'))
    # side by side: old 48 px vs new 36 px at 4x
    a = colour(M.render(M.mech(M.ROBOT)), PAL); b = colour(mech36(M.ROBOT), PAL)
    cmp_ = Image.new('RGB', (48 * 4 + 40 * 4 + 36, 48 * 4 + 30), (14, 14, 20)); dc = ImageDraw.Draw(cmp_)
    cmp_.paste(Image.fromarray(a).resize((192, 192), Image.NEAREST), (12, 24))
    cmp_.paste(Image.fromarray(b).resize((160, 160), Image.NEAREST), (12 + 192 + 12, 24 + 32))
    dc.text((12, 6), '48 px (before)', fill=(220, 220, 220)); dc.text((216, 38), '36 px (now)', fill=(220, 220, 220))
    cmp_.save(os.path.join(DESIGN, 'dryrun36_compare.png'))

if __name__ == '__main__':
    c = sheet(); screen()
    for name, i, n in c: print('%-12s %d: %2d sprites' % (name, i, n))
