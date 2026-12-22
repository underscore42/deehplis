#!/usr/bin/env python3
"""REDXEHT final boss, AXIOM: a faceted core in two counter-turning rings, four cannon
pods on struts. Three phases. Rendered with the same polygon renderer as the mech,
48 x 48 (at most 36 sprites). Original design."""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mkmech_dry as M
from mkmech_dry import box, rz, ry, rx, deg, Part, tiles_used
import mkmech36 as N

DESIGN = M.DESIGN
BW = BH = 48
BPAL = {0: (8, 9, 14), 1: (220, 224, 232), 2: (100, 104, 120), 3: (255, 70, 50)}      # grey hull, red-hot core

def octa(r, R, centre, col, name):
    v = np.array([[r, 0, 0], [-r, 0, 0], [0, r, 0], [0, -r, 0], [0, 0, r], [0, 0, -r]], float) @ R.T + centre
    F = [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (2, 0, 5), (1, 2, 5), (3, 1, 5), (0, 3, 5)]
    return Part(name, [(v[list(f)], col) for f in F])

def axiom(t, pods=4, rings=1, open_=0.0, core=6.5):
    """t: animation angle; pods: cannon pods left; rings: 2, 1 or 0; open_: ring plates part 0..1"""
    P = [octa(core, ry(deg(t * 2)) @ rx(deg(20)), np.zeros(3), 'accent', 'core')]
    for ri in range(rings):
        R0 = rx(deg(60 if ri == 0 else -50)) @ ry(deg(20))
        rad = 11.0 + ri * 4.0 + open_ * 3.0
        n = 8 if ri == 0 else 10
        for k in range(n):
            a = (t if ri == 0 else -t * 0.8) + k * 360.0 / n
            if open_ > 0 and k % 3 == 0: continue                          # plates blown off
            c = R0 @ np.array([math.cos(deg(a)) * rad, math.sin(deg(a)) * rad, 0.0])
            P.append(box(c, (3.6, 5.0, 2.6), R0 @ rz(deg(a)), 'hull', 'plate'))
    for k in range(pods):
        a = 45 + k * 90
        d = np.array([math.cos(deg(a)), math.sin(deg(a)), 0.0])
        P.append(box(d * 15.0, (5.0, 1.6, 1.6), rz(deg(a)), 'hull', 'strut'))
        P.append(box(d * 19.0, (5.0, 5.0, 5.0), rz(deg(a + t)), 'hull', 'pod'))
        P.append(box(d * 21.8, (1.2, 2.4, 2.4), rz(deg(a)), 'accent', 'muzzle'))
    return P

def shards(t):
    P = [octa(10.0, ry(deg(t * 3)) @ rx(deg(25)), np.zeros(3), 'accent', 'core')]
    for k in range(3):
        a = t * 2 + k * 120
        P.append(octa(2.6, ry(deg(t)), np.array([math.cos(deg(a)) * 15, math.sin(deg(a)) * 15, 0.0]), 'hull', 'shard'))
    return P

PHASES = [('PHASE 1: FOUR CANNON PODS, RINGS TURNING (shoot the pods)', [axiom(t) for t in (0, 15, 30, 45)]),
          ('PHASE 2: PODS GONE, RINGS OPEN AND SPIN UP (shoot the plates)', [axiom(t, 0, 2, 1.0, 7.5) for t in (0, 20, 40)]),
          ('PHASE 3: CORE EXPOSED, CHASES YOU (shoot the core)', [shards(t) for t in (0, 30, 60)])]

def rend(parts):
    return M.render(N.xform(parts, np.eye(3), 1.0), BW, BH, BW // 2, BH // 2)

def sheet():
    S = 5
    cols = max(len(f) for _, f in PHASES)
    im = Image.new('RGB', (cols * (BW * S + 12) + 12, len(PHASES) * (BH * S + 40) + 16), (14, 14, 20))
    d = ImageDraw.Draw(im); counts = []
    for ri, (name, frs) in enumerate(PHASES):
        y = 10 + ri * (BH * S + 40); d.text((12, y), name, fill=(220, 220, 220))
        for ci, parts in enumerate(frs):
            idx = rend(parts); n = tiles_used(idx); counts.append(n)
            a = N.colour(idx, BPAL)
            for k in range(0, BH, 8): a[k, :] = np.maximum(a[k, :], 34)
            for k in range(0, BW, 8): a[:, k] = np.maximum(a[:, k], 34)
            x = 12 + ci * (BW * S + 12)
            im.paste(Image.fromarray(a).resize((BW * S, BH * S), Image.NEAREST), (x, y + 14))
            d.text((x + 2, y + 16 + BH * S), '%d sprites' % n, fill=(160, 160, 170))
    im.save(os.path.join(DESIGN, 'boss_axiom.png'))
    return counts

def arena():
    """mock: the boss chamber, the mech as a jet, beams on two pods"""
    W, H = 160, 152
    img = np.zeros((H, W, 3), np.uint8); img[:] = (8, 9, 14)
    img[:16] = (70, 74, 86); img[128:144] = (70, 74, 86); img[:, :8] = (70, 74, 86)
    img[15, :] = (92, 96, 108); img[128, :] = (92, 96, 108)
    b = rend(axiom(15)); bb = N.colour(b, BPAL); k = b > 0
    bx, by = 96, 48
    img[by:by + BH, bx:bx + BW][k] = bb[k]
    j = N.mech36(M.JETS[1]); jj = N.colour(j, N.PAL); k = j > 0
    mx, my = 24, 70
    img[my:my + N.FH, mx:mx + N.FW][k] = jj[k]
    pim = Image.fromarray(img); d = ImageDraw.Draw(pim)
    nose = (mx + 26, my + 15)
    for a in (135, 225):
        px = bx + 24 + int(math.cos(deg(a)) * 19); py = by + 24 - int(math.sin(deg(a)) * 19)
        d.line([nose, (px, py)], fill=(80, 255, 110))
    for k2 in range(5):
        d.rectangle([bx - 6 - k2 * 9, by + 6 + k2 * 3, bx - 5 - k2 * 9, by + 7 + k2 * 3], fill=(255, 255, 255))
    d.rectangle([0, 144, 159, 151], fill=(0, 0, 0))
    d.text((1, 142), 'EN', fill=(220, 220, 220))
    for i in range(48): d.line([(15 + i, 146), (15 + i, 149)], fill=(80, 255, 110) if i < 22 else (40, 40, 48))
    d.text((66, 142), 'AXIOM', fill=(255, 70, 50))
    for i in range(40): d.line([(100 + i, 146), (100 + i, 149)], fill=(255, 70, 50) if i < 31 else (40, 40, 48))
    pim.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(DESIGN, 'boss_arena.png'))

if __name__ == '__main__':
    print('sprites per frame:', sheet()); arena()
