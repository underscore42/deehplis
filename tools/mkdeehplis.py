#!/usr/bin/env python3
"""DEEHPLIS game data -> src/dp_data.c / src/dp_data.h

  grid:    the floor. Horizontal lines in three phases (colours 1..3) on plane 2, cycled by
           palette to move; converging verticals on plane 1. Drawn once, costs no CPU.
  ship:    five bank angles, 32x24, always in tile RAM
  enemies: each type at three distances (8x8 far, 16x16 mid, full size near), always loaded
  bosses:  48x48, copied into a double buffer when the frame changes
  stages:  six, each a wave list and a boss
All art and layouts original."""
import os, sys, math, random
import numpy as np
from PIL import Image, ImageDraw
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkmech_dry import box, wedge, rz, ry, rx, deg, Part
import mkship_dry as S
from font5 import FONT5

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
SRC = os.path.join(ROOT, 'src')
W, H = 160, 152
HOR = 24                    # the horizon's screen row
NEAR = 72                   # enemies are full size from here down
F, CAMH = 88.0, 22.0

def ngpc(rgb):
    r, g, b = rgb
    return (b >> 4) << 8 | (g >> 4) << 4 | (r >> 4)

def words(t):
    out = []
    for y in range(8):
        v = 0
        for x in range(8): v = (v << 2) | int(t[y * 8 + x])
        out.append(v)
    return out

class TileSet:
    def __init__(self, blank=True):
        self.tiles = []; self.ids = {}
        if blank: self.add(tuple([0] * 64))
    def add(self, t):
        if t not in self.ids: self.ids[t] = len(self.tiles); self.tiles.append(t)
        return self.ids[t]
    def cut(self, idx, keep_empty=False):
        h, w = idx.shape; out = []
        for r in range(h // 8):
            for c in range(w // 8):
                t = idx[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
                if not t.any() and not keep_empty: out.append(0xFFFF)
                else: out.append(self.add(tuple(int(v) for v in t.flatten())))
        return out

# ------------------------------------------------------------------ the grid floor
def py(z): return HOR + F * CAMH / z
def grid_images():
    hz = np.zeros((H, W), np.uint8)
    for k in range(3):
        for i in range(80):
            z = 4.0 + (i + k / 3.0) * 4.0
            y = int(round(py(z)))
            gap = py(z) - py(z + 4.0)                 # to the next line of this phase
            if y <= HOR + 2 or y >= H or gap < 6.0: continue    # too far: the lines would merge
            hz[y, :] = k + 1
    hz[HOR, :] = 3 if False else hz[HOR, :]
    im = Image.new('P', (W, H), 0); d = ImageDraw.Draw(im)
    for xi in range(-14, 15):
        d.line([(80 + F * xi * 10.0 / z, py(z)) for z in (3.0, 40.0)], fill=1)
    d.line([(0, HOR + 2), (W - 1, HOR + 2)], fill=2)          # the horizon
    return hz, np.array(im, np.uint8)

# ------------------------------------------------------------------ the starfield (plane 2, scrolls by itself)
def star_tiles_and_map(seed=11):
    """eight star tiles (one empty), scattered over a 32 x 32 map"""
    r = random.Random(seed)
    tiles = [tuple([0] * 64)]
    for k in range(7):
        t = [0] * 64
        for _ in range(1 + (k % 2)):
            t[r.randrange(8) * 8 + r.randrange(8)] = r.choice((1, 2, 3))
        tiles.append(tuple(t))
    m = [r.choice((1, 2, 3, 4, 5, 6, 7)) if r.random() < 0.28 else 0 for _ in range(32 * 32)]
    return tiles, m

# ------------------------------------------------------------------ the terrain: a pre-rendered loop
TER_PERIOD = 16          # rows of heightfield before it repeats
TER_STEPS = 4            # frames per row of travel
TER_ROWS = 16            # map rows the terrain covers, from the horizon down
def ter_height(xi, zi):
    zi %= TER_PERIOD
    a = 2 * math.pi * zi / TER_PERIOD
    h = (math.sin(xi * 0.9 + a * 2) + math.sin(a * 3 - xi * 0.35) + 0.6 * math.sin(xi * 2.1 + a)) * 3.2
    if abs(xi) < 2.5: h *= 0.25                      # a valley down the middle
    return h
def ter_frame(step):
    img = Image.new('P', (W, H), 0); d = ImageDraw.Draw(img)
    off = step / float(TER_STEPS)                    # how far into the current row we've flown
    for zi in range(30, -1, -1):
        z0 = 4.0 + (zi - off) * 4.0; z1 = z0 + 4.0
        if z0 < 1.0: continue
        for xi in range(-12, 12):
            x0, x1 = xi * 8.0, (xi + 1) * 8.0
            row = zi + int(step // TER_STEPS)
            hs = [ter_height(xi, row), ter_height(xi + 1, row), ter_height(xi + 1, row + 1), ter_height(xi, row + 1)]
            q = [(x0, z0, hs[0]), (x1, z0, hs[1]), (x1, z1, hs[2]), (x0, z1, hs[3])]
            pts = [(80 + F * x / z, HOR + F * (CAMH - h) / z) for x, z, h in q]
            slope = (hs[3] - hs[0]) + (hs[1] - hs[0]) * 0.5
            d.polygon(pts, fill=1 if slope > 1.5 else (2 if slope > -1.0 else 3))
    a = np.array(img, np.uint8)
    a[:HOR + 3, :] = 0
    return a
def quad_tiles():
    """81 tiles: each 4x4 quarter one of three shades"""
    out = []
    for q0 in (1, 2, 3):
        for q1 in (1, 2, 3):
            for q2 in (1, 2, 3):
                for q3 in (1, 2, 3):
                    t = [[0] * 8 for _ in range(8)]
                    for y in range(8):
                        for x in range(8):
                            t[y][x] = (q0, q1, q2, q3)[(y // 4) * 2 + (x // 4)]
                    out.append(tuple(v for r in t for v in r))
    return out
def ter_maps():
    """every step of the loop as 20 x TER_ROWS tile numbers (0 = sky, else 1 + quad tile)"""
    maps = []
    top = (HOR + 3) // 8
    for step in range(TER_PERIOD * TER_STEPS):
        a = ter_frame(step); m = []
        for r in range(top, top + TER_ROWS):
            for c in range(20):
                blk = a[r * 8:(r + 1) * 8, c * 8:(c + 1) * 8]
                qs = []
                for qy in (0, 4):
                    for qx in (0, 4):
                        b = blk[qy:qy + 4, qx:qx + 4].flatten(); b = b[b > 0]
                        qs.append(int(np.bincount(b).argmax()) if len(b) else 0)
                if all(v == 0 for v in qs): m.append(0)
                else:
                    qs = [v if v else 3 for v in qs]
                    m.append(1 + (qs[0] - 1) * 27 + (qs[1] - 1) * 9 + (qs[2] - 1) * 3 + (qs[3] - 1))
        maps.append(m)
    return top, maps

# ------------------------------------------------------------------ models
def mine(t):
    """a spiked octahedron that pulses and bursts into a ring of shots"""
    from mkboss import octa
    P = [octa(4.0, ry(deg(t)) @ rx(deg(30)), np.zeros(3), 'accent', 'core')]
    for k in range(4):
        a = t + k * 90
        P.append(box(np.array([math.cos(deg(a)) * 5.5, math.sin(deg(a)) * 5.5, 0.0]), (3.0, 1.4, 1.4), rz(deg(a)), 'hull', 'spike'))
    return P

def skimmer(t):
    """a flat delta that comes in fast and low, in packs"""
    P = [wedge(np.zeros(3), (10.0, 7.0, 1.6), rz(deg(-90)) @ rx(deg(t)), 'hull', 'body', taper=0.1),
         box(np.array([0.0, 2.5, 0.6]), (2.4, 1.4, 1.0), np.eye(3), 'accent', 'jet')]
    return P

def warden(t):
    """boss 1: a wide carrier with two cannon blisters and a glowing intake"""
    P = [box(np.zeros(3), (40.0, 14.0, 5.0), np.eye(3), 'hull', 'deck'),
         wedge(np.array([0.0, -9.0, 0.0]), (14.0, 12.0, 4.0), rz(deg(-90)), 'hull', 'prow', taper=0.4),
         box(np.array([0.0, 4.0, 3.0]), (10.0, 5.0, 3.0), np.eye(3), 'hull', 'tower'),
         box(np.array([0.0, -2.0, 2.8]), (6.0, 2.0, 1.0), np.eye(3), 'accent', 'intake')]
    for sd in (-1, 1):
        P.append(box(np.array([sd * 14.0, -2.0, 3.0]), (6.0, 6.0, 3.0), rz(deg(t * sd)), 'hull', 'blister'))
        P.append(box(np.array([sd * 14.0, -6.5, 3.0]), (1.6, 4.0, 1.6), np.eye(3), 'accent', 'cannon'))
        P.append(box(np.array([sd * 19.0, 4.0, 0.0]), (3.0, 10.0, 3.0), np.eye(3), 'hull', 'engine'))
    return P

def orrery(t):
    """boss 2: three blades turning round a core"""
    from mkboss import octa
    P = [octa(6.0, ry(deg(t * 2)), np.zeros(3), 'accent', 'core')]
    for k in range(3):
        a = t + k * 120
        d = np.array([math.cos(deg(a)), math.sin(deg(a)), 0.0])
        P.append(box(d * 11.0, (14.0, 5.0, 2.0), rz(deg(a)), 'hull', 'blade'))
        P.append(box(d * 19.0, (3.0, 7.0, 3.0), rz(deg(a)), 'hull', 'tip'))
        P.append(box(d * 20.5, (1.4, 2.4, 2.4), rz(deg(a)), 'accent', 'gun'))
    return P

def monolith(t, crack):
    """boss 3: a tall faceted crystal ship; the faces fall away as it breaks"""
    from mkboss import octa
    P = [octa(7.0 + crack * 2.0, rz(deg(t)), np.zeros(3), 'accent', 'heart')]
    n = 6 - crack * 2
    for k in range(n):
        a = k * (360.0 / max(1, n)) + t * 0.5
        d = np.array([math.cos(deg(a)) * 9.0, math.sin(deg(a)) * 16.0, 0.0])
        P.append(box(d, (6.0, 12.0, 4.0), rz(deg(a + 90)), 'hull', 'face'))
    return P

ENEMIES = [  # name, near-size frames (list of parts), near size, mid scale, far scale
    ('DART', [S.dart()] * 1, 16, 0.65, 0.42),
    ('WHEEL', [S.wheel(t) for t in (0, 20, 40)], 16, 0.6, 0.4),
    ('FRIGATE', [S.frigate()], 24, 0.62, 0.32),
    ('MINE', [mine(t) for t in (0, 45)], 16, 0.65, 0.42),
    ('SKIMMER', [skimmer(t) for t in (0, 25)], 16, 0.65, 0.42),
]
RV = rx(deg(-40))
BOSSES = [('WARDEN', [warden(t) for t in (0, 30)]), ('ORRERY', [orrery(t) for t in (0, 40, 80)]),
          ('MONOLITH', [monolith(t, c) for c in (0, 1, 2) for t in (0,)] + [monolith(20, c) for c in (0, 1, 2)])]

# ------------------------------------------------------------------ waves
# path: 0 straight on, 1 swoop left, 2 swoop right, 3 hold and fire, 4 weave, 5 rush
BG_STARS, BG_GRID, BG_TERRAIN = 0, 1, 2
STAGES = [   # name, enemies, colour, background, boss (0 warden, 1 orrery, 2 monolith)
    ('OUTER RING', 'dart wheel', (60, 140, 255), BG_STARS, 0),
    ('DEBRIS FIELD', 'dart wheel mine', (80, 220, 160), BG_GRID, 1),
    ('LOW PASS', 'dart frigate skimmer', (150, 120, 220), BG_TERRAIN, 0),
    ('MINEFIELD', 'mine wheel skimmer', (200, 110, 255), BG_STARS, 1),
    ('PICKET LINE', 'frigate dart skimmer', (255, 190, 70), BG_GRID, 0),
    ('CANYON', 'dart wheel skimmer mine', (210, 130, 90), BG_TERRAIN, 2),
    ('DEEP SPACE', 'wheel mine frigate', (120, 200, 255), BG_STARS, 1),
    ('FLEET', 'frigate dart skimmer', (255, 90, 80), BG_GRID, 0),
    ('BADLANDS', 'skimmer mine dart', (190, 170, 110), BG_TERRAIN, 1),
    ('DARK RING', 'wheel frigate mine', (170, 120, 255), BG_STARS, 0),
    ('SIEGE', 'frigate frigate dart skimmer', (255, 120, 180), BG_GRID, 1),
    ('THE GATE', 'dart wheel frigate mine skimmer', (130, 160, 200), BG_TERRAIN, 2),
]
ETYPE = {'dart': 0, 'wheel': 1, 'frigate': 2, 'mine': 3, 'skimmer': 4}

def make_waves(si, kinds):
    r = random.Random(77 + si)
    t = 90; out = []
    end = 3300 + min(si, 8) * 200    # about a minute, a bit longer each stage
    kinds = kinds.split()
    while t < end:
        k = r.choice(kinds)
        if k == 'dart':
            path = r.choice((0, 1, 2, 4)); n = r.randint(3, 5 + min(si, 8) // 2); gap = r.randint(10, 16)
        elif k == 'wheel':
            path = r.choice((1, 2, 4)); n = r.randint(2, 4); gap = 20
        elif k == 'frigate':
            path = 3; n = 1 + (si >= 4); gap = 60
        elif k == 'mine':
            path = 0; n = r.randint(2, 4); gap = 24
        else:
            path = 5; n = r.randint(4, 6); gap = 8
        x = r.randint(24, 136)
        out.append((t, ETYPE[k], x, path, n, gap))
        t += n * gap + r.randint(70, 130) - min(si, 8) * 6
    return out

# ------------------------------------------------------------------ tiles: ui and fx
FONT_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ/ :.+-'!<>"
def glyph(ch):
    g = FONT5[ch]; t = [[2] * 8 for _ in range(8)]
    w = len(g[0]) if g else 0; x0 = (8 - w) // 2
    for y, row in enumerate(g):
        for x, c in enumerate(row):
            if c == '#': t[y][x0 + x] = 1
    return tuple(v for r in t for v in r)
def tile(rows): return tuple(int(c) for r in rows for c in r)
def fx_tiles():
    return [
        tile(['00011000', '00011000', '00133100', '00133100', '00133100', '00133100', '00011000', '00000000']),   # 0 bolt
        tile(['00000000', '00000000', '00000110', '00001310', '00013100', '00131000', '00110000', '00000000']),   # 1 spread (right)
        tile(['00000000', '00011000', '00133100', '01333310', '00133100', '00011000', '00011000', '00000000']),   # 2 homing dart
        tile(['00011000', '00133100', '00133100', '00133100', '00133100', '00133100', '00133100', '00011000']),   # 3 pierce
        tile(['00000000', '00000000', '00000000', '00011000', '00011000', '00000000', '00000000', '00000000']),   # 4 enemy shot
        tile(['00000000', '00011000', '00122100', '01233210', '01233210', '00122100', '00011000', '00000000']),   # 5 burst 0
        tile(['10000001', '01000010', '00200200', '00033000', '00033000', '00200200', '01000010', '10000001']),   # 6 burst 1
        tile(['10000001', '00000000', '00000000', '00000000', '00000000', '00000000', '00000000', '10000001']),   # 7 burst 2
        tile(['00011000', '00122100', '01233210', '12333321', '12333321', '01233210', '00122100', '00011000']),   # 8 big
        tile(['00111100', '01000010', '10000001', '10000001', '10000001', '10000001', '01000010', '00111100']),   # 9 ring
    ]

def arr(name, tiles):
    L = ['const u16 %s[%d][8] = {' % (name, max(1, len(tiles)))]
    for t in tiles: L.append('  {%s},' % ','.join('0x%04X' % w for w in words(t)))
    L.append('};'); return L

def main():
    C = ['/* generated by tools/mkdeehplis.py: do not edit */', '#include "ngpc.h"', '#include "dp_data.h"', '']
    Hh = ['/* generated by tools/mkdeehplis.py: do not edit */', '#ifndef DP_DATA_H', '#define DP_DATA_H', '#include "ngpc.h"', '',
          '#define HORIZON %d' % HOR, '#define NEAR_Y %d' % NEAR, '']
    # grid
    hz, vt = grid_images()
    gt2 = TileSet(); m2 = gt2.cut(hz, keep_empty=True)
    gt1 = TileSet(); m1 = gt1.cut(vt, keep_empty=True)
    C += arr('grid2_tiles', gt2.tiles) + arr('grid1_tiles', gt1.tiles)
    C.append('const u8 grid2_map[19 * 20] = {%s};' % ','.join(str(v) for v in m2))
    C.append('const u8 grid1_map[19 * 20] = {%s};' % ','.join(str(v) for v in m1))
    stiles, smap = star_tiles_and_map()
    C += arr('star_tiles', stiles)
    C.append('const u8 star_map[32 * 32] = {%s};' % ','.join(str(v) for v in smap))
    qt = quad_tiles(); top, tm = ter_maps()
    C += arr('quad_tiles', qt)
    C.append('const u8 ter_maps[%d][%d] = {' % (len(tm), 20 * TER_ROWS))
    for m in tm: C.append('  {%s},' % ','.join(str(v) for v in m))
    C.append('};')
    Hh += ['#define N_STAR %d' % len(stiles), 'extern const u16 star_tiles[][8];', 'extern const u8 star_map[];',
           '#define N_QUAD 81', 'extern const u16 quad_tiles[][8];',
           '#define TER_TOP %d       /* first map row of the terrain */' % top, '#define TER_ROWS %d' % TER_ROWS,
           '#define TER_FRAMES %d' % len(tm), 'extern const u8 ter_maps[][%d];' % (20 * TER_ROWS)]
    Hh += ['#define N_GRID2 %d' % len(gt2.tiles), '#define N_GRID1 %d' % len(gt1.tiles),
           'extern const u16 grid2_tiles[][8];', 'extern const u16 grid1_tiles[][8];',
           'extern const u8 grid2_map[];', 'extern const u8 grid1_map[];', '']
    # sprites that stay loaded: ship and enemies
    st = TileSet(blank=False); frames = []; slots = []
    Hh.append('typedef struct { u8 w, h, big; u16 first; } SFRAME;   /* w, h in tiles */')
    def addf(idx, big, ts):
        s = ts.cut(idx); frames.append((idx.shape[1] // 8, idx.shape[0] // 8, big, len(slots))); slots.extend(s)
        return sum(1 for v in s if v != 0xFFFF)
    Hh.append('#define SF_SHIP 0     /* banks: hard left, left, level, right, hard right */')
    for b in (-40, -20, 0, 20, 40): addf(S.ship_frame(b), 0, st)
    for name, frs, sz, ms, fs in ENEMIES:
        Hh.append('#define SF_%s_FAR %d' % (name, len(frames))); addf(S.render(frs[0], 8, 8, RV, fs), 0, st)
        Hh.append('#define SF_%s_MID %d' % (name, len(frames))); addf(S.render(frs[0], 16, 16, RV, ms), 0, st)
        Hh.append('#define SF_%s %d' % (name, len(frames)))
        Hh.append('#define N_%s %d' % (name, len(frs)))
        for p in frs: addf(S.render(p, sz, sz, RV, 1.0), 0, st)
    bt = TileSet(blank=False); bigpool = 0
    for name, frs in BOSSES:
        Hh.append('#define SF_%s %d' % (name, len(frames)))
        Hh.append('#define N_%s %d' % (name, len(frs)))
        for p in frs: bigpool = max(bigpool, addf(S.render(p, 48, 48, rx(deg(-25)), 1.0), 1, bt))
    Hh += ['#define N_SF %d' % len(frames), '#define N_ST %d' % len(st.tiles), '#define N_BIGT %d' % len(bt.tiles),
           '#define BIG_POOL %d' % bigpool,
           'extern const u16 st_tiles[][8];', 'extern const u16 big_tiles[][8];',
           'extern const SFRAME sframes[];', 'extern const u16 sf_slots[];', '']
    C += arr('st_tiles', st.tiles) + arr('big_tiles', bt.tiles)
    C.append('const SFRAME sframes[%d] = {%s};' % (len(frames), ','.join('{%d,%d,%d,%d}' % f for f in frames)))
    C.append('const u16 sf_slots[%d] = {%s};' % (len(slots), ','.join(str(v) for v in slots)))
    # ui, fx
    U = [glyph(c) for c in FONT_CHARS]; bar0 = len(U)
    for n in range(9):
        t = [[2] * 8 for _ in range(8)]
        for x in range(8):
            for y in range(2, 6): t[y][x] = 1 if x < n else 3
        U.append(tuple(v for r in t for v in r))
    blank = len(U); U.append(tuple([0] * 64)); panel = len(U); U.append(tuple([2] * 64))
    fx = fx_tiles()
    C += arr('ui_tiles', U) + arr('fx_tiles', fx)
    Hh += ['#define N_UI %d' % len(U), '#define T_BAR0 %d' % bar0, '#define T_BLANK %d' % blank, '#define T_PANEL %d' % panel,
           '#define FONT_CHARS "%s"' % FONT_CHARS, '#define N_FX %d' % len(fx),
           '#define FX_BOLT 0', '#define FX_SPREAD 1', '#define FX_HOMING 2', '#define FX_PIERCE 3', '#define FX_ESHOT 4',
           '#define FX_BURST0 5', '#define FX_BURST1 6', '#define FX_BURST2 7', '#define FX_BIG 8', '#define FX_RING 9',
           'extern const u16 ui_tiles[][8];', 'extern const u16 fx_tiles[][8];', '']
    # stages
    Hh += ['typedef struct { u16 t; u8 type, x, path, n, gap; } WAVE;',
           '#define N_STAGES %d' % len(STAGES),
           'extern const WAVE * const st_waves[];', 'extern const u8 st_nwaves[];',
           'extern const char * const st_name[];', 'extern const u16 st_col[][3];',
           'extern const u8 st_bg[];  /* 0 stars, 1 grid, 2 terrain */', 'extern const u8 st_boss[];  /* 0 warden, 1 orrery, 2 monolith */', '']
    allw = []
    for si, (name, kinds, c, bg, boss) in enumerate(STAGES):
        wv = make_waves(si, kinds); allw.append(wv)
        C.append('static const WAVE wv%d[%d] = {%s};' % (si, len(wv), ','.join('{%d,%d,%d,%d,%d,%d}' % w for w in wv)))
    C.append('const WAVE * const st_waves[%d] = {%s};' % (len(STAGES), ','.join('wv%d' % i for i in range(len(STAGES)))))
    C.append('const u8 st_nwaves[%d] = {%s};' % (len(STAGES), ','.join(str(len(w)) for w in allw)))
    C.append('const char * const st_name[%d] = {%s};' % (len(STAGES), ','.join('"%s"' % s[0] for s in STAGES)))
    def cols(c):
        near = c; mid = tuple(v * 5 // 8 for v in c); far = tuple(v * 3 // 10 for v in c)
        return '{0x%04X,0x%04X,0x%04X}' % (ngpc(near), ngpc(mid), ngpc(far))
    C.append('const u16 st_col[%d][3] = {%s};' % (len(STAGES), ','.join(cols(s[2]) for s in STAGES)))
    C.append('const u8 st_bg[%d] = {%s};' % (len(STAGES), ','.join(str(s[3]) for s in STAGES)))
    C.append('const u8 st_boss[%d] = {%s};' % (len(STAGES), ','.join(str(s[4]) for s in STAGES)))
    P = lambda name, d: Hh.append('#define %s_1 0x%04X\n#define %s_2 0x%04X\n#define %s_3 0x%04X' % (
        name, ngpc(d[1]), name, ngpc(d[2]), name, ngpc(d[3])))
    P('PAL_SHIP', S.SHIP); P('PAL_FOE', S.FOE)
    Hh += ['#endif', '']
    os.makedirs(SRC, exist_ok=True)
    open(os.path.join(SRC, 'dp_data.c'), 'w').write('\n'.join(C) + '\n')
    open(os.path.join(SRC, 'dp_data.h'), 'w').write('\n'.join(Hh))
    print('grid tiles: plane 2 %d, plane 1 %d' % (len(gt2.tiles), len(gt1.tiles)))
    print('static sprite tiles %d, boss tiles %d (pool %d), ui %d, fx %d' % (len(st.tiles), len(bt.tiles), bigpool, len(U), len(fx)))
    for si, w in enumerate(allw): print('stage %d %-12s %2d waves, %3d enemies, %4.0f s' % (si + 1, STAGES[si][0], len(w), sum(x[4] for x in w), w[-1][0] / 60))

if __name__ == '__main__':
    main()
