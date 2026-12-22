#!/usr/bin/env python3
"""mkmech_dry.py - REDXEHT dry run: the mech, its walk, the robot-to-jet transform,
and a mock game screen. Same approach as Generic Polygon Boxing: flat-shaded boxes on
a skeleton, rendered side-on at sprite size into palette indices
(1 hull lit, 2 hull shaded, 3 accent), cut into 8x8 tiles.

Writes design/dryrun_sheet.png and design/dryrun_screen.png. All art here is original.
"""
import math, os
import numpy as np
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
DESIGN = os.path.join(HERE, '..', 'design')
FW, FH = 48, 48                  # frame: 6 x 6 tiles
HIPX, HIPY = 22, 22              # where the hip sits in the frame (y up from the bottom)
YAW = math.radians(24)
LIGHT = np.array([0.45, 0.75, 0.5]); LIGHT /= np.linalg.norm(LIGHT)

def rz(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
def ry(a):
    c, s = math.cos(a), math.sin(a); return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])
def rx(a):
    c, s = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])

class Part:
    def __init__(self, name, faces): self.name = name; self.faces = faces

def box(center, size, R, col, name):
    hx, hy, hz = [s / 2.0 for s in size]
    v = np.array([[sx * hx, sy * hy, sz * hz] for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)])
    v = v @ R.T + center
    idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return Part(name, [(v[list(f)], col) for f in idx])

def wedge(center, size, R, col, name, taper=0.45):
    """a box whose front (+x) end is narrowed in y and z: noses, the chest"""
    hx, hy, hz = [s / 2.0 for s in size]
    v = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                k = taper if sx > 0 else 1.0
                v.append([sx * hx, sy * hy * k, sz * hz * k])
    v = np.array(v) @ R.T + center
    idx = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return Part(name, [(v[list(f)], col) for f in idx])

def deg(a): return math.radians(a)
def dirv(a): return np.array([math.cos(deg(a)), math.sin(deg(a)), 0.0])

def mech(p):
    """p: hip (hx, hy), body (torso angle: 90 upright, 0 = lying nose-forward),
    legs, arms, wing spread 0..1, head tuck 0..1"""
    g = lambda k, d=0.0: p.get(k, d)
    parts = []
    hip = np.array([g('hx'), g('hy', 0.0), 0.0])
    ba = g('body', 90.0)                        # torso direction, degrees
    up = dirv(ba)                               # along the spine
    fw = dirv(ba - 90)                          # the chest's facing
    R = rz(deg(ba - 90))
    # legs: reverse-knee, a thigh, a long shin, a foot / engine block
    for z, th, sh, ft, nm in ((-3.2, g('bthigh', -60), g('bshin', -120), g('bfoot', 0), 'bleg'),
                              (3.2, g('fthigh', -60), g('fshin', -120), g('ffoot', 0), 'fleg')):
        a = hip + [0, 0, z]
        c = a + dirv(th) * 4.5
        parts.append(box(c, (9.0, 4.2, 3.8), rz(deg(th)), 'hull', nm + '_thigh'))
        knee = a + dirv(th) * 9.0
        c = knee + dirv(sh) * 5.5
        parts.append(box(c, (11.0, 3.2, 3.2), rz(deg(sh)), 'hull', nm + '_shin'))
        ank = knee + dirv(sh) * 11.0
        parts.append(box(ank + dirv(ft) * 1.5, (6.5, 2.4, 4.4), rz(deg(ft)), 'hull', nm + '_foot'))
        parts.append(box(ank + dirv(ft) * -1.6, (1.4, 2.0, 3.0), rz(deg(ft)), 'accent', nm + '_jet'))
    # pelvis and torso: a wedge chest, the nose of the jet
    parts.append(box(hip + up * 1.5, (7.0, 4.0, 8.0), R, 'hull', 'pelvis'))
    chest = hip + up * 9.0
    parts.append(wedge(chest + up * 1.0, (15.0, 8.0, 9.0), rz(deg(ba)), 'hull', 'chest', taper=0.5))
    parts.append(box(chest + fw * 4.2 + up * 2.0, (1.2, 3.0, 4.0), R, 'accent', 'emitter'))   # the laser lens
    # backpack and wings: hinged at the back of the shoulders, folded flat, spread for the jet
    back = chest - fw * 4.6 + up * (3.0 - 12.0 * g('tuck', 0.0))      # the fin slides to the tail for the jet
    parts.append(box(back, (3.0, 9.0, 7.0), R, 'hull', 'pack'))
    sp = g('wings', 0.0)
    for side in (-1, 1):
        wa = deg(90 * sp) * side
        Rw = rz(deg(ba - 90)) @ rx(wa)
        off = np.array([0.0, 0.0, side * (3.5 + 6.5 * sp)])
        wc = back + (Rw @ np.array([-1.0, -1.0, 0.0])) + off * 1.0
        parts.append(box(wc, (6.5, 12.0, 1.0), Rw, 'hull', 'wing%d' % side))
        parts.append(box(wc + (Rw @ np.array([-2.2, -4.5, 0.0])), (1.4, 2.5, 1.2), Rw, 'accent', 'wtip%d' % side))
    # head: a low helmet with a visor slit, tucks down into the chest for the jet
    tuck = g('tuck', 0.0)
    if tuck > 0.3:
        # the jet's nose cone grows out of the chest, so it plainly points forward
        k = (tuck - 0.3) / 0.7
        parts.append(wedge(chest + up * (9.0 + 4.0 * k), (2.0 + 9.0 * k, 5.0, 6.0), rz(deg(ba)), 'hull', 'nose', taper=0.15))
        parts.append(box(chest + up * (8.0 + 2.0 * k) - fw * 2.6, (3.0 * k + 0.5, 1.2, 3.0), R, 'accent', 'canopy'))
    head = chest + up * (8.2 - 6.0 * tuck) + fw * (0.8 + 2.0 * tuck)
    if tuck < 0.95:
        parts.append(box(head, (5.6 - 2.0 * tuck, 4.4 - 2.0 * tuck, 5.0), R, 'hull', 'head'))
        parts.append(box(head + fw * 2.6 + up * 0.3, (0.9, 1.0, 4.0), R, 'accent', 'visor'))
        parts.append(box(head - fw * 1.0 + up * 2.8, (0.8, 2.2, 0.8), R, 'hull', 'aerial'))
    # arms: shoulder pod, arm, forearm cannon; fold along the underside for the jet
    sh = chest + up * (4.5 - 7.0 * tuck)            # shoulders slide back along the body for the jet
    for z, ua, fa, nm in ((-6.4, g('rupper', -100), g('rfore', -60), 'rarm'), (6.4, g('lupper', -80), g('lfore', -10), 'larm')):
        s0 = sh + [0, 0, z]
        parts.append(box(s0, (5.5 - 2.5 * tuck, 4.0 - 1.5 * tuck, 3.6), R, 'hull', nm + '_pod'))
        c = s0 + dirv(ua) * 3.5
        parts.append(box(c, (7.0, 2.6, 2.6), rz(deg(ua)), 'hull', nm + '_upper'))
        el = s0 + dirv(ua) * 7.0
        c = el + dirv(fa) * 4.0
        parts.append(box(c, (8.0, 3.4, 3.2), rz(deg(fa)), 'hull', nm + '_fore'))
    return parts

def project(v):
    cy, sy = math.cos(YAW), math.sin(YAW)
    return v[:, 0] * cy + v[:, 2] * sy, v[:, 1], -v[:, 0] * sy + v[:, 2] * cy

def render(parts, W=FW, H=FH, ox=HIPX, oy=HIPY):
    img = Image.new('P', (W, H), 0); d = ImageDraw.Draw(img); polys = []
    for prt in parts:
        for v, col in prt.faces:
            X, Y, Z = project(v)
            sx = ox + X; sy = H - 1 - (oy + Y)
            p3 = np.stack([X, Y, Z], 1)
            n = np.cross(p3[1] - p3[0], p3[2] - p3[0]); ln = np.linalg.norm(n)
            if ln < 1e-6: continue
            n /= ln
            if n[2] <= 0: continue
            c = 3 if col == 'accent' else (1 if np.dot(n, LIGHT) > 0.45 else 2)
            polys.append((Z.mean(), list(zip(sx, sy)), c))
    for _, pts, c in sorted(polys, key=lambda t: t[0]):
        d.polygon(pts, fill=c)
    return np.array(img, np.uint8)

def render_at(parts, W, H, ox, oy):
    return render(parts, W, H, ox, oy)

# ------------------------------------------------------------------ enemies (all original)
def drone(spin):
    """a floating diamond pod with one eye and two stub fins; spin turns it about its axis"""
    R = ry(deg(spin))
    P = []
    P.append(box(np.array([0.0, 0.0, 0.0]), (7.0, 7.0, 7.0), R @ rz(deg(45)), 'hull', 'pod'))
    P.append(box(R @ np.array([3.6, 0.0, 0.0]), (1.2, 2.4, 2.4), R, 'accent', 'eye'))
    for z in (-1, 1):
        P.append(box(R @ np.array([-1.0, 0.0, z * 5.2]), (4.0, 1.0, 3.0), R, 'hull', 'fin%d' % z))
    return P

def crawler(step):
    """a low six-sided shell on four legs; sticks to floors, walls and ceilings"""
    P = [box(np.array([0.0, 3.0, 0.0]), (11.0, 3.6, 7.0), np.eye(3), 'hull', 'shell'),
         box(np.array([0.0, 5.2, 0.0]), (7.0, 1.4, 5.0), np.eye(3), 'hull', 'ridge'),
         box(np.array([6.2, 3.4, 0.0]), (1.6, 1.8, 4.0), np.eye(3), 'accent', 'eyes')]
    for i, x in enumerate((-3.5, 3.5)):
        for z in (-1, 1):
            a = -120 + (25 if (i + (z > 0) + step) % 2 else -10)
            c = np.array([x, 2.0, z * 3.6]) + dirv(a) * 1.6
            P.append(box(c, (3.6, 1.0, 1.0), rz(deg(a)), 'hull', 'leg'))
    return P

def turret(aim):
    """a domed base on a plinth with a twin barrel; aim in degrees (0 = level, 45 = up)"""
    P = [box(np.array([0.0, 1.5, 0.0]), (11.0, 3.0, 9.0), np.eye(3), 'hull', 'plinth'),
         box(np.array([0.0, 5.0, 0.0]), (7.0, 4.0, 7.0), np.eye(3), 'hull', 'dome'),
         box(np.array([0.0, 7.4, 0.0]), (4.4, 1.2, 4.4), np.eye(3), 'hull', 'cap')]
    piv = np.array([1.5, 5.5, 0.0])
    for z in (-1.1, 1.1):
        P.append(box(piv + dirv(aim) * 4.0 + [0, 0, z], (7.0, 1.2, 1.2), rz(deg(aim)), 'hull', 'barrel'))
    P.append(box(piv + dirv(aim) * 7.6, (1.0, 2.6, 3.0), rz(deg(aim)), 'accent', 'muzzle'))
    return P

def spawner(pulse):
    """a hive pod bolted to a wall: ribbed shell, an opening that glows as it makes a drone"""
    P = []
    for i, y in enumerate((-6.0, -2.0, 2.0, 6.0)):
        w = 12.0 - abs(y) * 0.9
        P.append(box(np.array([0.0, y, 0.0]), (w, 3.2, w * 0.8), np.eye(3), 'hull', 'rib%d' % i))
    P.append(box(np.array([7.0, 0.0, 0.0]), (1.4, 3.0 + 3.0 * pulse, 3.0 + 3.0 * pulse), np.eye(3), 'accent', 'mouth'))
    P.append(box(np.array([-7.0, 0.0, 0.0]), (2.0, 16.0, 10.0), np.eye(3), 'hull', 'mount'))
    return P

def guardian(rot):
    """the cave's core guardian: a faceted core inside a turning ring, three arms"""
    P = [box(np.array([0.0, 0.0, 0.0]), (9.0, 9.0, 9.0), ry(deg(rot)) @ rz(deg(45)), 'accent', 'core')]
    for k in range(8):
        a = rot + k * 45
        c = np.array([math.cos(deg(a)) * 11.0, math.sin(deg(a)) * 11.0, 0.0])
        P.append(box(c, (4.6, 4.6, 3.0), rz(deg(a)), 'hull', 'ring%d' % k))
    for k in range(3):
        a = rot * 0.5 + k * 120
        P.append(box(dirv(a) * 6.0, (6.0, 2.0, 2.0), rz(deg(a)), 'hull', 'arm%d' % k))
    return P

ENEMIES = [('DRONE', lambda i: drone(i * 45), 4, 16, 16),
           ('CRAWLER', lambda i: crawler(i), 2, 16, 16),
           ('TURRET', lambda i: turret((0, 25, 50)[i]), 3, 16, 16),
           ('SPAWNER', lambda i: spawner((0.0, 0.5, 1.0)[i]), 3, 24, 24),
           ('GUARDIAN', lambda i: guardian(i * 15), 3, 32, 32)]

def enemy_frames():
    out = []
    for name, fn, n, W, H in ENEMIES:
        frs = []
        for i in range(n):
            oy = 1 if name in ('CRAWLER', 'TURRET') else H // 2
            frs.append(render(fn(i), W, H, W // 2, oy))
        out.append((name, frs, W, H))
    return out

def tiles_used(idx):
    n = 0
    for r in range(idx.shape[0] // 8):
        for c in range(idx.shape[1] // 8):
            if idx[r*8:(r+1)*8, c*8:(c+1)*8].any(): n += 1
    return n

# ------------------------------------------------------------------ poses
ROBOT = dict(hx=0, hy=0, body=92, fthigh=-55, fshin=-118, ffoot=0, bthigh=-70, bshin=-125, bfoot=0,
             rupper=-95, rfore=-40, lupper=-70, lfore=0, wings=0.0, tuck=0.0)
# the jet: torso tipped forward (chest is the belly, backpack the tail fin), legs swung back
# and folded into engine pods, arms folded along the belly, wings out, head tucked in
JET = dict(hx=-4, hy=6, body=0, fthigh=-178, fshin=-8, ffoot=-180, bthigh=-176, bshin=-4, bfoot=-180,
           rupper=-172, rfore=-12, lupper=-168, lfore=-8, wings=1.0, tuck=1.0)

def lerp(a, b, t):
    return {k: a[k] + (b[k] - a[k]) * t for k in a}

WALK = [dict(ROBOT, fthigh=-30, fshin=-115, bthigh=-95, bshin=-130, hy=0.4, lupper=-60, rupper=-110),
        dict(ROBOT, fthigh=-55, fshin=-120, bthigh=-70, bshin=-120, hy=1.0),
        dict(ROBOT, fthigh=-95, fshin=-130, bthigh=-30, bshin=-115, hy=0.4, lupper=-85, rupper=-90),
        dict(ROBOT, fthigh=-70, fshin=-120, bthigh=-55, bshin=-120, hy=1.0)]

def ease(t): return t * t * (3 - 2 * t)
TRANSFORM = [lerp(ROBOT, JET, ease(i / 6.0)) for i in range(7)]
JETS = [dict(JET), dict(JET, body=10, hy=5), dict(JET, body=-10, hy=3)]

# ------------------------------------------------------------------ preview
PAL = {0: (16, 18, 28), 1: (236, 238, 244), 2: (138, 144, 160), 3: (90, 210, 255)}     # white and grey hull, cyan lights
EPAL = {0: (16, 18, 28), 1: (214, 192, 72), 2: (128, 108, 40), 3: (244, 112, 44)}    # enemies: olive brass, orange eyes
def colour(idx, pal=PAL):
    a = np.zeros(idx.shape + (3,), np.uint8)
    for k, c in pal.items(): a[idx == k] = c
    return a

def sheet():
    S = 4
    rows = [('WALK', WALK), ('TRANSFORM: ROBOT TO JET', TRANSFORM), ('JET: LEVEL, CLIMB, DIVE', JETS)]
    cols = max(len(r[1]) for r in rows)
    W = cols * (FW * S + 12) + 12; H = len(rows) * (FH * S + 40) + 20
    im = Image.new('RGB', (W, H), (10, 10, 16)); d = ImageDraw.Draw(im)
    counts = []
    for ri, (name, poses) in enumerate(rows):
        y = 12 + ri * (FH * S + 40)
        d.text((12, y), name, fill=(220, 220, 220))
        for ci, p in enumerate(poses):
            idx = render(mech(p))
            n = tiles_used(idx); counts.append((name, ci, n))
            x = 12 + ci * (FW * S + 12)
            a = colour(idx)
            for k in range(0, FH, 8): a[k, :] = np.maximum(a[k, :], 40)
            for k in range(0, FW, 8): a[:, k] = np.maximum(a[:, k], 40)
            im.paste(Image.fromarray(a).resize((FW * S, FH * S), Image.NEAREST), (x, y + 16))
            d.text((x + 2, y + 18 + FH * S), '%d sprites' % n, fill=(160, 160, 170))
    im.save(os.path.join(DESIGN, 'dryrun_sheet.png'))
    # enemies: their own sheet, at 6x
    S = 6
    ef = enemy_frames()
    W = 12 + max(len(f) * (w * S + 12) for _, f, w, h in ef) + 120
    H = 12 + sum(h * S + 34 for _, f, w, h in ef)
    im = Image.new('RGB', (W, H), (10, 10, 16)); d = ImageDraw.Draw(im)
    y = 12
    for name, frs, w, h in ef:
        d.text((12, y), name, fill=(220, 220, 220))
        for ci, idx in enumerate(frs):
            n = tiles_used(idx); counts.append((name, ci, n))
            x = 12 + ci * (w * S + 12)
            im.paste(Image.fromarray(colour(idx, EPAL)).resize((w * S, h * S), Image.NEAREST), (x, y + 14))
            d.text((x + 2, y + 16 + h * S), '%d sprites' % n, fill=(160, 160, 170))
        y += h * S + 34
    im.save(os.path.join(DESIGN, 'dryrun_enemies.png'))
    return counts

def screen():
    """a mock 160x152 game screen: cave, the mech, three drones, the auto-aim laser, HUD"""
    W, H = 160, 152
    pal_bg = {0: (8, 10, 22), 1: (70, 64, 92), 2: (44, 40, 62), 3: (110, 104, 140)}
    rng = np.random.RandomState(7)
    bg = np.zeros((H, W), np.uint8)
    # cave: ceiling and floor bands of 8x8 rock tiles, a ledge, a pillar
    rock = np.array([[1 if (x + y) % 5 else 2 for x in range(8)] for y in range(8)], np.uint8)
    rock[0, :] = 3; rock[:, 0] = 2
    def put(tx, ty):
        bg[ty*8:(ty+1)*8, tx*8:(tx+1)*8] = rock
    for tx in range(20):
        for ty in range(2 + (tx % 3 == 0)): put(tx, ty + 1)
        for ty in range(14, 17): put(tx, ty)
    for tx in range(12, 18): put(tx, 10)
    for ty in range(4, 7): put(15, ty)
    img = colour(bg, pal_bg)
    # HUD on the bottom rows
    hud = Image.fromarray(img); d = ImageDraw.Draw(hud)
    d.rectangle([0, 136, 159, 151], fill=(0, 0, 0))
    d.text((2, 137), 'ENERGY', fill=(230, 230, 230)); d.rectangle([44, 139, 104, 143], outline=(90, 220, 255)); d.rectangle([45, 140, 92, 142], fill=(90, 220, 255))
    d.text((110, 137), '012300', fill=(230, 230, 230))
    d.text((2, 0), 'SHIELD', fill=(230, 230, 230)); d.rectangle([44, 2, 80, 6], outline=(224, 64, 52))
    img = np.array(hud)
    # the mech
    m = render(mech(WALK[1]))
    mx, my = 40, 112 - FH + 1
    mm = colour(m)
    sel = m > 0
    img[my:my + FH, mx:mx + FW][sel] = mm[sel]
    # enemies from the same renderer: two drones, a crawler on the ceiling, a turret on the ledge
    def stamp(idx, x, y, flipv=False):
        nonlocal img
        a = colour(idx, EPAL)
        m = idx > 0
        if flipv: a = a[::-1]; m = m[::-1]
        h, w = idx.shape
        img[y:y + h, x:x + w][m] = a[m]
    ef = {n: f for n, f, w, h in enemy_frames()}
    stamp(ef['DRONE'][1], 104, 52); stamp(ef['DRONE'][3], 122, 88)
    stamp(ef['CRAWLER'][0], 64, 32, flipv=True)
    stamp(ef['TURRET'][1], 124, 64)
    drones = [(112, 60), (130, 96)]
    # auto-aim laser: from the chest lens to the nearest drone, a 1 px line
    lens = (mx + HIPX + 4, my + FH - 1 - (HIPY + 11))
    drones = [(112, 60), (130, 96)]
    tx, ty = min(drones, key=lambda p: (p[0] - lens[0]) ** 2 + (p[1] - lens[1]) ** 2)
    hud = Image.fromarray(img); d = ImageDraw.Draw(hud)
    d.line([lens, (tx, ty)], fill=(80, 255, 96), width=1)                      # the laser: green
    d.ellipse([tx - 3, ty - 3, tx + 3, ty + 3], outline=(160, 255, 170))
    for k in range(3):                                                           # enemy shots: white
        sx, sy = 118 - k * 9, 68 + k * 5
        d.rectangle([sx, sy, sx + 1, sy + 1], fill=(255, 255, 255))
    hud.resize((W * 3, H * 3), Image.NEAREST).save(os.path.join(DESIGN, 'dryrun_screen.png'))

if __name__ == '__main__':
    os.makedirs(DESIGN, exist_ok=True)
    counts = sheet()
    screen()
    for name, i, n in counts: print('%-26s %d: %2d sprites' % (name, i, n))
