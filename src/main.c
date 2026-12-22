/* main.c - DEEHPLIS for the Neo Geo Pocket Color
 * Studio So Not Kansai. Original IP: the ship, the enemies, the bosses, the stages.
 *
 * A pseudo-3D shooter. Enemies come in from the horizon, small and far, and grow as they
 * reach you. The floor is one of three backgrounds, none of which costs CPU time:
 *   stars   - a plane of star tiles that scrolls itself
 *   grid    - horizontal lines in three phases (plane 2) cycled by palette, plus
 *             converging verticals (plane 1)
 *   terrain - a looping flight over flat-shaded hills, pre-rendered on the PC as
 *             tile maps of 4x4-pixel blocks; we just copy in the next map
 * Before each stage you arm the ship: a weapon for each wing and a special.
 *
 * Controls: D-pad fly, A fire (hold), B special, Option pause.
 */

#define CARTHDR_IMPL
#include "carthdr.h"
#include "ngpc.h"
#include "library.h"
#include "dp_data.h"
#include "sound.h"

#ifndef COST
#define COST(n)
#endif

#define GAME_NAME "DEEHPLIS"

#define TRAM      ((u16 *)0xA000)
#define MAP1      ((u16 *)0x9000)
#define MAP2      ((u16 *)0x9800)
#define SPAL      ((u16 *)0x8200)
#define PAL1      ((u16 *)0x8280)
#define PAL2      ((u16 *)0x8300)
#define R_BGPAL   (*(u16 *)0x83E0)
#define R_BGCTL   (*(volatile u8 *)0x8118)
#define R_S1X     (*(volatile u8 *)0x8032)
#define R_S1Y     (*(volatile u8 *)0x8033)
#define R_S2X     (*(volatile u8 *)0x8034)
#define R_S2Y     (*(volatile u8 *)0x8035)
#define R_RASV    (*(volatile u8 *)0x8009)
#define SPR_RAM   ((u8 *)0x8800)
#define SPR_PALR  ((u8 *)0x8C00)

/* tile RAM */
#define UI_BASE   1            /* 1..57 */
#define FX_BASE   60           /* 60..69 */
#define BG_BASE   70           /* stars 8, or grid 15 + 53, or terrain 1 + 81: 70..151 */
#define BG1_BASE  (BG_BASE + N_GRID2)
#define ST_BASE   160          /* ship and enemies, always loaded: 160..264 */
#define BIG_BUF   270          /* bosses: 2 x BIG_POOL */

/* sprite palettes */
#define SP_SHIP   0
#define SP_FOE    1
#define SP_SHOT   2
#define SP_FLASH  3
#define SP_BURST  4
#define SP_BULLET 5
/* plane 1 palettes */
#define P1_TEXT   0
#define P1_HI     1
#define P1_RED    2
#define P1_DIM    3
#define P1_GRID   4

#define G_TITLE   0
#define G_ARM     1
#define G_INTRO   2
#define G_PLAY    3
#define G_CLEAR   4
#define G_DEAD    5
#define G_OVER    6
#define G_END     7

#define N_WEAP    5
#define W_TWIN    0
#define W_WIDE    1
#define W_HOMING  2
#define W_PIERCE  3
#define W_REAR    4
#define N_SPEC    3
#define S_BOMB    0
#define S_SLOW    1
#define S_BURST   2

#define E_MAX     16
#define B_MAX     14
#define S_MAX     12
#define FX_MAX    8
#define WV_MAX    4

#define T_DART    0
#define T_WHEEL   1
#define T_FRIGATE 2
#define T_MINE    3
#define T_SKIMMER 4
#define T_BOSS    5

#define FAR_Y     44           /* above this an enemy is a dot in the distance: can't hit or be hit */

typedef struct { s16 x, y, fx, fy, vx, vy, tx; u8 type, hp, t, st, path, flash, fr, tm, hit; s8 dir; } ENEMY;
typedef struct { s16 x, y, fx, fy, vx, vy; u8 on, type, life, last; } BULLET;
typedef struct { s16 x, y, fx, fy, vx, vy; u8 on, t; } SHOT;
typedef struct { s16 x, y; u8 t, big; } BURSTFX;
typedef struct { u8 left, gap_t, gap, type, x, path, k; } SPAWNER;

static u8 mode, stage, best_stage, paused, sel_row, loop, music_pref;
static u16 mode_tk, rnd, stage_t;
static u8 pad, prev, press;
static u8 char_tile[64];
static u8 bg_kind, bg_t, bg_phase, ter_i;
static u8 sy_scroll;

/* the ship */
static s16 px, py, pfx, pfy;
static s8 bank;
static u8 bank_t, shield, lives, invul, cool[2], spec_n, slow_t, burst_t, dead_t;
static u8 wing[2], special;
static u16 score;

static ENEMY en[E_MAX];
static BULLET bl[B_MAX];
static SHOT sh[S_MAX];
static BURSTFX fx[FX_MAX];
static SPAWNER wv[WV_MAX];
static u8 wave_i;
static u8 boss_on, boss_i, bbuf, bshown, boss_kind;
static u16 boss_hp, boss_hpmax;

static u8 appr[NEAR_Y - HORIZON + 1];   /* how far out from the centre an approaching enemy is, /255 */
static u8 spn, spn_last, rot;

static u8 hud_sh, hud_lives, hud_spec;
static u16 hud_score, hud_boss;
static u16 frames_drawn;
static u8 fps, fps_n, fps_vb, load_n;
static u16 load_sum, load_pk, cpu_avg, cpu_peak;

static const char * const W_NAME[N_WEAP] = { "TWIN", "WIDE", "HOMING", "PIERCE", "REAR" };
static const char * const S_NAME[N_SPEC] = { "BOMB", "SLOW", "BURST" };
static const u8 W_COOL[N_WEAP] = { 7, 10, 18, 12, 10 };
static const u8 E_HP[6] = { 1, 3, 12, 2, 1, 0 };
static const u8 E_PTS[6] = { 10, 30, 150, 20, 10, 0 };
static const s8 SINE[32] = { 0, 6, 12, 17, 21, 24, 26, 27, 27, 26, 24, 21, 17, 12, 6, 0,
                             0, -6, -12, -17, -21, -24, -26, -27, -27, -26, -24, -21, -17, -12, -6, 0 };
static const s16 DX8[8] = { 100, 70, 0, -70, -100, -70, 0, 70 };
static const s16 DY8[8] = { 0, 70, 100, 70, 0, -70, -100, -70 };

/* ---------------------------------------------------------------- helpers */
static u16 rand16(void) {
    u16 lsb;
    lsb = (u16)(rnd & 1U); rnd = (u16)(rnd >> 1);
    if (lsb) rnd = (u16)(rnd ^ 0xB400U);
    return rnd;
}
static s16 absv(s16 v) { if (v < 0) return (s16)(0 - v); return v; }
static s16 sgn(s16 v) { if (v < 0) return -1; if (v > 0) return 1; return 0; }
static s16 clampv(s16 v, s16 lo, s16 hi) { if (v < lo) return lo; if (v > hi) return hi; return v; }
static s16 sdiv(s16 v, u16 d) {
    if (v < 0) return (s16)(0 - (s16)((u16)(0 - v) / d));
    return (s16)((u16)v / d);
}
static u8 slen(const char *t) { u8 n; n = 0; while (t[n]) n++; return n; }
static void set_pal(u16 *base, u8 p, u16 c0, u16 c1, u16 c2, u16 c3) {
    u16 *q;
    q = base + (u16)p * 4;
    q[0] = c0; q[1] = c1; q[2] = c2; q[3] = c3;
}
static s16 sub_step(s16 *acc, s16 v) {
    s16 n;
    *acc = (s16)(*acc + v);
    n = 0;
    while (*acc >= 16) { *acc = (s16)(*acc - 16); n++; }
    while (*acc <= -16) { *acc = (s16)(*acc + 16); n--; }
    return n;
}

/* ---------------------------------------------------------------- text */
static void put_text(u8 x, u8 y, const char *t, u8 pal) {
    u16 *m;
    u8 ch;
    m = MAP1 + (u16)y * 32 + x;
    while (*t && x < 20) {
        ch = (u8)*t;
        if (ch >= 'a' && ch <= 'z') ch = (u8)(ch - 32);
        *m++ = (u16)((UI_BASE + char_tile[(ch - 32) & 63]) | ((u16)pal << 9));
        t++; x++;
    }
}
static void put_centre(u8 y, const char *t, u8 pal) { put_text((u8)(10 - (slen(t) >> 1)), y, t, pal); }
static void clear_row(u8 y) {
    u16 *m;
    u8 x;
    m = MAP1 + (u16)y * 32;
    for (x = 0; x < 32; x++) m[x] = (u16)(UI_BASE + T_BLANK);
}
static void num_str(char *b, u16 v, u8 digits) {
    u8 i;
    b[digits] = 0;
    for (i = digits; i > 0; i--) { b[i - 1] = (char)('0' + v % 10U); v = (u16)(v / 10U); }
}
static void put_bar(u8 x, u8 y, u16 v, u16 vmax, u8 tiles, u8 pal) {
    u16 pxl, i, *m;
    s16 n;
    m = MAP1 + (u16)y * 32 + x;
    if (v > vmax) v = vmax;
    pxl = (u16)(((u32)v * (u32)(tiles * 8U)) / (u32)vmax);
    for (i = 0; i < tiles; i++) {
        n = (s16)pxl - (s16)(i * 8U);
        if (n < 0) n = 0;
        if (n > 8) n = 8;
        m[i] = (u16)((UI_BASE + T_BAR0 + (u16)n) | ((u16)pal << 9));
    }
}

/* ---------------------------------------------------------------- backgrounds */
static u16 dim(u16 c, u8 sh) {
    /* scale a 0x0BGR colour by sh/8 */
    u16 r, g, b;
    r = (u16)(((c & 15U) * sh) >> 3); g = (u16)((((c >> 4) & 15U) * sh) >> 3); b = (u16)((((c >> 8) & 15U) * sh) >> 3);
    return (u16)(r | (g << 4) | (b << 8));
}
static void clear_planes(void) {
    u16 k;
    for (k = 0; k < 32 * 32; k++) { MAP2[k] = 0; MAP1[k] = (u16)(UI_BASE + T_BLANK); }
    R_S2X = 0; R_S2Y = 0; R_S1X = 0; R_S1Y = 0;
}
static void setup_bg(void) {
    u16 k, c;
    u8 x, y, t;
    const u16 *col;
    col = st_col[stage];
    bg_kind = st_bg[stage]; bg_t = 0; bg_phase = 0; ter_i = 0; sy_scroll = 0;
    clear_planes();
    if (bg_kind == 0) {
        InstallTileSetAt((const unsigned short (*)[8])star_tiles, (u16)(N_STAR * 8), BG_BASE);
        for (k = 0; k < 32 * 32; k++) {
            t = star_map[k];
            if (t) MAP2[k] = (u16)(BG_BASE + t); else MAP2[k] = 0;
        }
        set_pal(PAL2, 0, 0, col[0], 0x0888, 0x0444);
    } else if (bg_kind == 1) {
        InstallTileSetAt((const unsigned short (*)[8])grid2_tiles, (u16)(N_GRID2 * 8), BG_BASE);
        InstallTileSetAt((const unsigned short (*)[8])grid1_tiles, (u16)(N_GRID1 * 8), BG1_BASE);
        for (y = 0; y < 19; y++)
            for (x = 0; x < 20; x++) {
                k = (u16)y * 20U + x;
                c = 0;
                if (y < 7) c = 1;                         /* far rows: the dim palette */
                if (grid2_map[k]) MAP2[(u16)y * 32 + x] = (u16)((BG_BASE + grid2_map[k]) | (c << 9));
                if (grid1_map[k]) MAP1[(u16)y * 32 + x] = (u16)((BG1_BASE + grid1_map[k]) | ((u16)P1_GRID << 9));
            }
        set_pal(PAL1, P1_GRID, 0, col[1], col[2], col[0]);
    } else {
        InstallTileSetAt((const unsigned short (*)[8])quad_tiles, (u16)(N_QUAD * 8), (u16)(BG_BASE + 1));
        set_pal(PAL2, 0, 0, col[0], col[1], col[2]);                       /* near */
        set_pal(PAL2, 1, 0, dim(col[0], 5), dim(col[1], 5), dim(col[2], 5)); /* far: fogged */
    }
}
static u16 on_if(u8 on, u16 c) { if (on) return c; return 0; }
/* move the background along: called every frame */
static void bg_tick(void) {
    const u16 *col;
    const u8 *m;
    u8 r, c, v;
    u16 *d, pal;
    col = st_col[stage];
    bg_t++;
    if (bg_kind == 0) {
        if (bg_t & 1U) { sy_scroll--; R_S2Y = sy_scroll; }
    } else if (bg_kind == 1) {
        if (bg_t >= 4) {
            bg_t = 0;
            if (bg_phase == 0) bg_phase = 2; else bg_phase--;     /* far phase to near phase: forward */
            set_pal(PAL2, 0, 0, on_if(bg_phase == 0, col[0]), on_if(bg_phase == 1, col[0]), on_if(bg_phase == 2, col[0]));
            set_pal(PAL2, 1, 0, on_if(bg_phase == 0, col[2]), on_if(bg_phase == 1, col[2]), on_if(bg_phase == 2, col[2]));
        }
    } else {
        if (bg_t >= 4) {
            bg_t = 0;
            ter_i++;
            if (ter_i >= TER_FRAMES) ter_i = 0;
            m = ter_maps[ter_i];
            for (r = 0; r < TER_ROWS; r++) {
                d = MAP2 + (u16)(TER_TOP + r) * 32U;
                pal = 0;
                if (r < 4) pal = (u16)(1U << 9);
                COST(20 * 40);
                for (c = 0; c < 20; c++) {
                    v = *m++;
                    if (v) d[c] = (u16)((BG_BASE + v) | pal); else d[c] = 0;
                }
            }
        }
    }
}

/* ---------------------------------------------------------------- sprites */
static void spr(u16 tile, s16 x, s16 y, u8 pal, u8 flip) {
    u8 *p;
    COST(150);
    if (spn >= 64) return;
    if (x < -8 || x > 167 || y < 0 || y > 151) return;      /* row 0 is the HUD: sprites stay below it */
    p = SPR_RAM + (u16)spn * 4;
    p[0] = (u8)(tile & 255U);
    p[1] = (u8)(0x18U | ((tile >> 8) & 1U) | flip);
    p[2] = (u8)x; p[3] = (u8)y;
    SPR_PALR[spn] = pal;
    spn++;
}
static void spr_end(void) {
    u8 k;
    for (k = spn; k < spn_last; k++) SPR_RAM[(u16)k * 4 + 1] = 0;
    spn_last = spn;
}
static void hide_all(void) {
    u8 k;
    for (k = 0; k < 64; k++) SPR_RAM[(u16)k * 4 + 1] = 0;
    spn_last = 0;
}
/* a frame centred on (cx, cy) */
static void draw_frame(u8 fr, s16 cx, s16 cy, u8 pal) {
    const SFRAME *f;
    u16 base, t, s, n, *dst;
    const u16 *src;
    s16 x0, y0;
    u8 c, r, k, used;
    f = &sframes[fr];
    n = (u16)((u16)f->w * (u16)f->h);
    x0 = (s16)(cx - (s16)((u16)f->w * 4U));
    y0 = (s16)(cy - (s16)((u16)f->h * 4U));
    if (f->big) {
        if (fr != bshown) {
            bbuf = (u8)(bbuf ^ 1U);
            base = (u16)(BIG_BUF + (u16)bbuf * BIG_POOL);
            used = 0;
            for (s = 0; s < n; s++) {
                t = sf_slots[f->first + s];
                if (t == 0xFFFFU) continue;
                COST(160);
                dst = TRAM + ((base + used) << 3);
                src = big_tiles[t];
                for (k = 0; k < 8; k++) dst[k] = src[k];
                used++;
            }
            bshown = fr;
        }
        base = (u16)(BIG_BUF + (u16)bbuf * BIG_POOL);
    } else base = ST_BASE;
    used = 0; c = 0; r = 0;
    for (s = 0; s < n; s++) {
        t = sf_slots[f->first + s];
        if (t != 0xFFFFU) {
            if (f->big) { spr((u16)(base + used), (s16)(x0 + (s16)c * 8), (s16)(y0 + (s16)r * 8), pal, 0); used++; }
            else spr((u16)(base + t), (s16)(x0 + (s16)c * 8), (s16)(y0 + (s16)r * 8), pal, 0);
        }
        c++;
        if (c == f->w) { c = 0; r++; }
    }
}

/* ---------------------------------------------------------------- effects, shots */
static void burst(s16 x, s16 y, u8 big) {
    u8 i;
    for (i = 0; i < FX_MAX; i++)
        if (fx[i].t == 0) { fx[i].x = x; fx[i].y = y; fx[i].t = 1; fx[i].big = big; return; }
}
static void efire(s16 x, s16 y, s16 tx, s16 ty, u8 speed) {
    u8 i;
    s16 dx, dy, m;
    dx = (s16)(tx - x); dy = (s16)(ty - y);
    m = absv(dx);
    if (absv(dy) > m) m = absv(dy);
    if (m == 0) m = 1;
    for (i = 0; i < S_MAX; i++)
        if (!sh[i].on) {
            sh[i].on = 1; sh[i].t = 0; sh[i].x = x; sh[i].y = y; sh[i].fx = 0; sh[i].fy = 0;
            speed = (u8)(speed + loop * 4U);
            sh[i].vx = sdiv((s16)(dx * (s16)speed), (u16)m);
            sh[i].vy = sdiv((s16)(dy * (s16)speed), (u16)m);
            sfx(SFX_EFIRE);
            return;
        }
}

/* ---------------------------------------------------------------- the ship */
static void hurt(u8 n) {
    if (invul || burst_t || mode != G_PLAY) return;
    if (shield > n) shield = (u8)(shield - n);
    else {
        shield = 0;
        burst(px, py, 1); burst((s16)(px - 8), (s16)(py + 4), 1);
        sfx(SFX_BIGBOOM);
        mode = G_DEAD; mode_tk = 0;
        return;
    }
    invul = 30;
    sfx(SFX_HURT);
}

static void fire_wing(u8 w) {
    u8 i, k, n, wp;
    s16 x, y, side;
    BULLET *b;
    wp = wing[w];
    if (w == 0) side = -1; else side = 1;
    x = (s16)(px + side * 9); y = (s16)(py - 4);
    n = 1;
    if (wp == W_WIDE || wp == W_REAR) n = 2;
    k = 0;
    for (i = 0; i < B_MAX && k < n; i++) {
        b = &bl[i];
        if (b->on) continue;
        b->on = 1; b->x = x; b->y = y; b->fx = 0; b->fy = 0; b->type = wp; b->life = 90; b->last = 0xFF;
        switch (wp) {
        case W_TWIN: b->vx = 0; b->vy = -80; break;
        case W_WIDE: if (k == 0) { b->vx = 0; b->vy = -72; } else { b->vx = (s16)(side * 26); b->vy = -66; } break;
        case W_HOMING: b->vx = (s16)(side * 10); b->vy = -40; b->life = 120; break;
        case W_PIERCE: b->vx = 0; b->vy = -96; break;
        default: if (k == 0) { b->vx = 0; b->vy = -72; } else { b->vx = (s16)(side * 30); b->vy = 66; } break;
        }
        k++;
    }
    cool[w] = W_COOL[wp];
    sfx(SFX_SHOT);
}

static void use_special(void) {
    u8 i;
    if (!spec_n) return;
    spec_n--;
    sfx(SFX_SPECIAL);
    if (special == S_BOMB) {
        for (i = 0; i < S_MAX; i++) sh[i].on = 0;
        for (i = 0; i < E_MAX; i++)
            if (en[i].st && en[i].y >= FAR_Y) {
                en[i].flash = 4;
                if (en[i].type == T_BOSS) { if (boss_hp > 12) boss_hp = (u16)(boss_hp - 12); else boss_hp = 1; }
                else if (en[i].hp > 10) en[i].hp = (u8)(en[i].hp - 10);
                else { en[i].hp = 1; en[i].hit = 1; }
            }
        R_BGPAL = 0x0FFF;
    } else if (special == S_SLOW) slow_t = 255;
    else { burst_t = 180; if (shield < 80) shield = (u8)(shield + 20); else shield = 100; }
}

static void ship_tick(void) {
    s16 dx, dy, target;
    if (invul) invul--;
    if (burst_t) burst_t--;
    if (slow_t) slow_t--;
    dx = 0; dy = 0;
    if (pad & J_LEFT) dx = -1;
    if (pad & J_RIGHT) dx = 1;
    if (pad & J_UP) dy = -1;
    if (pad & J_DOWN) dy = 1;
    px = (s16)(px + sub_step(&pfx, (s16)(dx * 26)));
    py = (s16)(py + sub_step(&pfy, (s16)(dy * 22)));
    px = clampv(px, 12, 148);
    py = clampv(py, 44, 138);
    /* bank into turns, a step every 4 frames */
    target = (s16)(dx * 2);
    bank_t++;
    if (bank_t >= 4) {
        bank_t = 0;
        if (bank < target) bank++;
        else if (bank > target) bank--;
    }
    if (cool[0]) cool[0]--;
    if (cool[1]) cool[1]--;
    if (pad & J_A) {
        if (!cool[0]) fire_wing(0);
        else if (!cool[1]) fire_wing(1);
    }
    if (press & J_B) use_special();
}

/* ---------------------------------------------------------------- enemies */
static u8 near_frame(ENEMY *e) {
    switch (e->type) {
    case T_DART: return SF_DART;
    case T_WHEEL: return (u8)(SF_WHEEL + ((e->t >> 3) % 3U));
    case T_FRIGATE: return SF_FRIGATE;
    case T_MINE: return (u8)(SF_MINE + ((e->t >> 4) & 1U));
    default: return (u8)(SF_SKIMMER + ((e->t >> 3) & 1U));
    }
}
static const u8 FAR_FR[5] = { SF_DART_FAR, SF_WHEEL_FAR, SF_FRIGATE_FAR, SF_MINE_FAR, SF_SKIMMER_FAR };
static const u8 MID_FR[5] = { SF_DART_MID, SF_WHEEL_MID, SF_FRIGATE_MID, SF_MINE_MID, SF_SKIMMER_MID };
static s16 e_rad(ENEMY *e) {
    if (e->type == T_BOSS) return 18;
    if (e->type == T_FRIGATE) return 10;
    if (e->y < NEAR_Y) return 4;
    return 6;
}

static void spawn(u8 type, s16 tx, u8 path) {
    u8 i;
    ENEMY *e;
    for (i = 0; i < E_MAX; i++)
        if (!en[i].st) {
            e = &en[i];
            e->st = 1; e->type = type; e->tx = tx; e->x = 80; e->y = HORIZON + 3;
            e->fx = 0; e->fy = 0; e->vx = 0; e->vy = 0; e->hp = E_HP[type]; e->t = 0; e->path = path;
            e->flash = 0; e->tm = 0; e->hit = 0; e->dir = 1;
            if (type == T_FRIGATE && stage >= 4) e->hp = 18;
            e->hp = (u8)(e->hp + loop);            /* tougher every time round */
            return;
        }
}

static void spawn_boss(void) {
    u8 i;
    ENEMY *e;
    for (i = 0; i < E_MAX; i++)
        if (!en[i].st) {
            e = &en[i];
            e->st = 2; e->type = T_BOSS; e->x = 80; e->y = -20; e->tx = 80;
            e->fx = 0; e->fy = 0; e->vx = 0; e->vy = 16; e->t = 0; e->tm = 0; e->flash = 0; e->hit = 0; e->path = 0;
            boss_on = 1; boss_i = i; boss_kind = st_boss[stage];
            boss_hpmax = (u16)(100U + (u16)stage * 25U + (u16)loop * 120U);
            if (boss_kind == 2) boss_hpmax = (u16)(boss_hpmax + 120U);
            boss_hp = boss_hpmax;
            sfx(SFX_ALARM);
            return;
        }
}

static void kill(u8 i) {
    ENEMY *e;
    e = &en[i];
    burst(e->x, e->y, (u8)(e->type == T_FRIGATE));
    sfx(SFX_BOOM);
    score = (u16)(score + E_PTS[e->type]);
    if (e->type == T_MINE) {
        u8 k;
        for (k = 0; k < 8; k += 2) efire(e->x, e->y, (s16)(e->x + DX8[k]), (s16)(e->y + DY8[k]), 16);
    }
    e->st = 0;
}

static void boss_tick(ENEMY *e) {
    s16 dy;
    u8 k, ph;
    e->tm++;
    if (e->y < 44) { e->y = (s16)(e->y + sub_step(&e->fy, 16)); e->fr = 0; }
    if (boss_kind == 0) {
        /* the warden: slides side to side, fans from both cannons */
        if (e->y >= 44) { e->vx = (s16)(SINE[(e->t >> 2) & 31U]); e->x = (s16)(e->x + sub_step(&e->fx, e->vx)); }
        e->fr = (u8)(SF_WARDEN + ((e->t >> 4) & 1U));
        if (e->tm >= 60) {
            e->tm = 0;
            for (k = 0; k < 5; k++) efire((s16)(e->x - 14), (s16)(e->y + 6), (s16)(e->x - 14 - 40 + (s16)k * 20), (s16)(e->y + 80), 20);
        } else if (e->tm == 30) {
            for (k = 0; k < 5; k++) efire((s16)(e->x + 14), (s16)(e->y + 6), (s16)(e->x + 14 - 40 + (s16)k * 20), (s16)(e->y + 80), 20);
        } else if (e->tm == 45) efire(e->x, (s16)(e->y + 8), px, py, 24);
    } else if (boss_kind == 1) {
        /* the orrery: a figure eight, a stream from a turning blade */
        if (e->y >= 44) {
            e->x = (s16)(80 + SINE[(e->t >> 1) & 31U] * 2);
            e->y = (s16)(52 + (SINE[(e->t) & 31U] >> 1));
        }
        e->fr = (u8)(SF_ORRERY + ((e->t >> 3) % 3U));
        if ((e->tm & 7U) == 0) {
            k = (u8)((e->t >> 3) & 7U);
            efire(e->x, e->y, (s16)(e->x + DX8[k]), (s16)(e->y + DY8[k]), 18);
        }
        if (e->tm >= 70) { e->tm = 0; efire(e->x, e->y, px, py, 26); }
    } else {
        /* the monolith: three states as it breaks; rings, then aimed streams */
        ph = 0;
        if (boss_hp < (u16)(boss_hpmax * 2U / 3U)) ph = 1;
        if (boss_hp < (u16)(boss_hpmax / 3U)) ph = 2;
        if (e->y >= 44) {
            dy = sgn((s16)(px - e->x));
            e->x = (s16)(e->x + sub_step(&e->fx, (s16)(dy * (4 + ph * 4))));
        }
        e->fr = (u8)(SF_MONOLITH + ph + (((e->t >> 4) & 1U) * 3U));
        if (e->tm >= (u8)(80 - ph * 20)) {
            e->tm = 0;
            for (k = 0; k < 8; k++) efire(e->x, e->y, (s16)(e->x + DX8[k]), (s16)(e->y + DY8[k]), 16);
        } else if (ph && (e->tm & 15U) == 0) efire(e->x, (s16)(e->y + 12), px, py, 26);
    }
    e->x = clampv(e->x, 24, 136);
}

static void enemy_tick(u8 i) {
    ENEMY *e;
    s16 d, k;
    COST(500);
    e = &en[i];
    e->t++;
    if (e->flash) e->flash--;
    if (e->type == T_BOSS) { boss_tick(e); return; }
    if (e->st == 1) {
        /* coming in from the horizon: down the screen, faster as it nears, spreading out */
        e->y = (s16)(e->y + sub_step(&e->fy, (s16)(6 + ((u16)(e->y - HORIZON) >> 1))));
        if (e->y >= NEAR_Y) { e->y = NEAR_Y; e->st = 2; e->x = e->tx; e->vy = 20; }
        else {
            k = appr[e->y - HORIZON];
            d = (s16)(e->tx - 80);
            if (d >= 0) e->x = (s16)(80 + (s16)(((u16)d * (u16)k) >> 8));
            else e->x = (s16)(80 - (s16)(((u16)(0 - d) * (u16)k) >> 8));
        }
        if (e->type == T_SKIMMER) e->y = (s16)(e->y + 1);
        return;
    }
    /* near: fly the path */
    switch (e->path) {
    case 0: e->vy = 20; e->vx = 0; if (e->type == T_MINE) e->vy = 10; break;
    case 1: e->vy = 18; if (e->vx > -24) e->vx--; break;
    case 2: e->vy = 18; if (e->vx < 24) e->vx++; break;
    case 3:
        if (e->tm < 200) { e->vy = 0; if (e->y < 88) e->vy = 10; }
        else e->vy = 18;
        e->tm++;
        if ((e->tm % 50U) == 25U && e->tm < 200) {
            efire((s16)(e->x - 6), (s16)(e->y + 6), px, py, 22);
            efire((s16)(e->x + 6), (s16)(e->y + 6), px, py, 22);
        }
        break;
    case 4: e->vy = 16; e->vx = SINE[(e->t >> 1) & 31U]; break;
    default: e->vy = 44; e->vx = 0; break;
    }
    e->x = (s16)(e->x + sub_step(&e->fx, e->vx));
    e->y = (s16)(e->y + sub_step(&e->fy, e->vy));
    if (e->type == T_DART && e->tm == 0 && e->y > 84) { e->tm = 1; if (stage > 0 || (e->t & 1U)) efire(e->x, (s16)(e->y + 4), px, py, 22); }
    if (e->type == T_MINE && e->y > 100) { kill(i); return; }
    if (e->y > 160 || e->x < -16 || e->x > 176) e->st = 0;
}

static void waves_tick(void) {
    const WAVE *w;
    SPAWNER *s;
    u8 i;
    s16 x;
    stage_t++;
    w = st_waves[stage];
    while (wave_i < st_nwaves[stage] && w[wave_i].t <= stage_t) {
        for (i = 0; i < WV_MAX; i++)
            if (!wv[i].left) {
                wv[i].left = w[wave_i].n; wv[i].gap = w[wave_i].gap; wv[i].gap_t = 0;
                wv[i].type = w[wave_i].type; wv[i].x = w[wave_i].x; wv[i].path = w[wave_i].path; wv[i].k = 0;
                break;
            }
        wave_i++;
    }
    for (i = 0; i < WV_MAX; i++) {
        s = &wv[i];
        if (!s->left) continue;
        if (s->gap_t) { s->gap_t--; continue; }
        x = (s16)s->x;
        if (s->type == T_SKIMMER || s->type == T_MINE) x = (s16)(x + (s16)(rand16() & 31U) - 16);
        if (s->type == T_WHEEL) { if (s->k & 1U) x = (s16)(x + 20); else x = (s16)(x - 20); }
        spawn(s->type, clampv(x, 16, 144), s->path);
        s->k++; s->left--; s->gap_t = s->gap;
    }
    /* all waves out and the screen clear: the boss */
    if (!boss_on && wave_i >= st_nwaves[stage] && stage_t > w[st_nwaves[stage] - 1].t + 240U) {
        for (i = 0; i < E_MAX; i++) if (en[i].st) return;
        spawn_boss();
    }
}

/* ---------------------------------------------------------------- shots and hits */
static void damage(u8 i, u8 n) {
    ENEMY *e;
    e = &en[i];
    e->flash = 3;
    if (e->type == T_BOSS) {
        if (boss_hp > n) { boss_hp = (u16)(boss_hp - n); sfx(SFX_HIT); return; }
        boss_hp = 0;
        burst(e->x, e->y, 1); burst((s16)(e->x - 12), (s16)(e->y + 8), 1); burst((s16)(e->x + 12), (s16)(e->y - 6), 1);
        sfx(SFX_BIGBOOM);
        score = (u16)(score + 1000U + (u16)stage * 500U);
        e->st = 0;
        mode = G_CLEAR; mode_tk = 0;
        return;
    }
    if (e->hp > n) { e->hp = (u8)(e->hp - n); sfx(SFX_HIT); }
    else kill(i);
}

static void bullets_tick(void) {
    u8 i, j, best;
    s16 d, bd, r;
    BULLET *b;
    ENEMY *e;
    for (i = 0; i < B_MAX; i++) {
        b = &bl[i];
        if (!b->on) continue;
        if (b->type == W_HOMING && (b->life & 3U) == 0) {
            /* steer at the nearest enemy that's close enough to hit */
            best = 0xFF; bd = 0x7FFF;
            for (j = 0; j < E_MAX; j++) {
                e = &en[j];
                if (!e->st || e->y < FAR_Y) continue;
                d = (s16)(absv((s16)(e->x - b->x)) + absv((s16)(e->y - b->y)));
                if (d < bd) { bd = d; best = j; }
            }
            if (best != 0xFF) {
                b->vx = clampv((s16)(b->vx + sgn((s16)(en[best].x - b->x)) * 10), -48, 48);
                b->vy = clampv((s16)(b->vy + sgn((s16)(en[best].y - b->y)) * 10), -56, 56);
            }
        }
        b->x = (s16)(b->x + sub_step(&b->fx, b->vx));
        b->y = (s16)(b->y + sub_step(&b->fy, b->vy));
        b->life--;
        if (!b->life || b->y < 4 || b->y > 156 || b->x < -4 || b->x > 164) { b->on = 0; continue; }
        for (j = 0; j < E_MAX; j++) {
            e = &en[j];
            if (!e->st || e->y < FAR_Y || j == b->last) continue;
            r = e_rad(e);
            if (b->x > e->x - r && b->x < e->x + r && b->y > e->y - r && b->y < e->y + r) {
                if (b->type == W_PIERCE) { b->last = j; damage(j, 2); }
                else { b->on = 0; if (b->type == W_HOMING) damage(j, 2); else damage(j, 1); }
                break;
            }
        }
    }
}

static void shots_tick(void) {
    u8 i;
    SHOT *s;
    for (i = 0; i < S_MAX; i++) {
        s = &sh[i];
        if (!s->on) continue;
        if (slow_t && (mode_tk & 1U)) continue;
        s->t++;
        s->x = (s16)(s->x + sub_step(&s->fx, s->vx));
        s->y = (s16)(s->y + sub_step(&s->fy, s->vy));
        if (s->t > 240 || s->x < -4 || s->x > 164 || s->y < 8 || s->y > 156) { s->on = 0; continue; }
        if (s->x > px - 4 && s->x < px + 4 && s->y > py - 4 && s->y < py + 4) { s->on = 0; hurt(15); }
    }
}

static void touch_tick(void) {
    u8 i;
    s16 r;
    ENEMY *e;
    for (i = 0; i < E_MAX; i++) {
        e = &en[i];
        if (!e->st || e->y < NEAR_Y - 8) continue;
        r = e_rad(e);
        if (px + 6 > e->x - r && px - 6 < e->x + r && py + 5 > e->y - r && py - 5 < e->y + r) {
            hurt(25);
            if (e->type != T_BOSS) damage(i, 4);
        }
    }
}

static void fx_tick(void) {
    u8 i;
    for (i = 0; i < FX_MAX; i++) if (fx[i].t) { fx[i].t++; if (fx[i].t > 15) fx[i].t = 0; }
}

/* ---------------------------------------------------------------- HUD (plane 1, row 0) */
static void hud(u8 force) {
    char b[8];
    u8 x;
    if (force) for (x = 0; x < 20; x++) MAP1[x] = (u16)(UI_BASE + T_PANEL);
    if (force || shield != hud_sh) {
        hud_sh = shield;
        put_text(0, 0, "SH", P1_HI);
        if (shield < 30) put_bar(2, 0, shield, 100, 5, P1_RED); else put_bar(2, 0, shield, 100, 5, P1_HI);
    }
    if (force || lives != hud_lives) {
        hud_lives = lives;
        b[0] = 'X'; b[1] = (char)('0' + lives); b[2] = 0;
        put_text(8, 0, b, P1_TEXT);
    }
    if (force || spec_n != hud_spec) {
        hud_spec = spec_n;
        b[0] = S_NAME[special][0]; b[1] = (char)('0' + spec_n); b[2] = 0;
        put_text(11, 0, b, P1_TEXT);
    }
    if (boss_on) {
        if (force || boss_hp != hud_boss || hud_score != 0xFFFFU) {
            hud_boss = boss_hp; hud_score = 0xFFFFU;
            put_bar(14, 0, boss_hp, boss_hpmax, 6, P1_RED);
        }
    } else if (force || score != hud_score) {
        hud_score = score;
        num_str(b, score, 5); b[5] = '0'; b[6] = 0;
        put_text(14, 0, b, P1_TEXT);
    }
}

/* ---------------------------------------------------------------- drawing */
static void draw_world(void) {
    u8 i, k, f;
    ENEMY *e;
    BULLET *b;
    spn = 0;
    /* the ship first: it's the one thing you must always see */
    if (mode != G_DEAD && !(invul & 2U)) {
        draw_frame((u8)(SF_SHIP + 2 + bank), px, py, SP_SHIP);
        if (burst_t && (burst_t & 2U)) {
            spr(FX_BASE + FX_RING, (s16)(px - 12), (s16)(py - 8), SP_BURST, 0);
            spr(FX_BASE + FX_RING, (s16)(px + 4), (s16)(py - 8), SP_BURST, 0);
        }
    }
    for (i = 0; i < E_MAX; i++)
        if (en[i].st && en[i].type == T_BOSS) {
            f = SP_FOE;
            if (en[i].flash) f = SP_FLASH;
            draw_frame(en[i].fr, en[i].x, en[i].y, f);
        }
    for (i = 0; i < S_MAX; i++)
        if (sh[i].on) spr(FX_BASE + FX_ESHOT, (s16)(sh[i].x - 4), (s16)(sh[i].y - 4), SP_SHOT, 0);
    rot++;
    if (rot >= E_MAX) rot = 0;
    for (k = 0; k < E_MAX; k++) {
        i = (u8)(k + rot);
        if (i >= E_MAX) i = (u8)(i - E_MAX);
        e = &en[i];
        if (!e->st || e->type == T_BOSS) continue;
        if (e->y < FAR_Y) f = FAR_FR[e->type];
        else if (e->y < NEAR_Y) f = MID_FR[e->type];
        else f = near_frame(e);
        if (e->flash) draw_frame(f, e->x, e->y, SP_FLASH); else draw_frame(f, e->x, e->y, SP_FOE);
    }
    for (k = 0; k < B_MAX; k++) {
        i = (u8)(k + rot);
        if (i >= B_MAX) i = (u8)(i - B_MAX);
        b = &bl[i];
        if (!b->on) continue;
        f = FX_BOLT;
        if (b->type == W_WIDE && b->vx) f = FX_SPREAD;
        else if (b->type == W_HOMING) f = FX_HOMING;
        else if (b->type == W_PIERCE) f = FX_PIERCE;
        if (f == FX_SPREAD && b->vx < 0) spr(FX_BASE + FX_SPREAD, (s16)(b->x - 4), (s16)(b->y - 4), SP_BULLET, 0x80);
        else if (b->vy > 0) spr((u16)(FX_BASE + f), (s16)(b->x - 4), (s16)(b->y - 4), SP_BULLET, 0x40);
        else spr((u16)(FX_BASE + f), (s16)(b->x - 4), (s16)(b->y - 4), SP_BULLET, 0);
    }
    for (i = 0; i < FX_MAX; i++)
        if (fx[i].t) {
            if (fx[i].big) {
                f = FX_BIG;
                if (fx[i].t > 10) f = FX_BURST1;
                spr((u16)(FX_BASE + f), (s16)(fx[i].x - 8), (s16)(fx[i].y - 8), SP_BURST, 0);
                spr((u16)(FX_BASE + f), fx[i].x, (s16)(fx[i].y - 8), SP_BURST, 0x80);
                spr((u16)(FX_BASE + f), (s16)(fx[i].x - 8), fx[i].y, SP_BURST, 0x40);
                spr((u16)(FX_BASE + f), fx[i].x, fx[i].y, SP_BURST, 0xC0);
            } else {
                f = FX_BURST0;
                if (fx[i].t > 5) f = FX_BURST1;
                if (fx[i].t > 10) f = FX_BURST2;
                spr((u16)(FX_BASE + f), (s16)(fx[i].x - 4), (s16)(fx[i].y - 4), SP_BURST, 0);
            }
        }
    spr_end();
}

/* ---------------------------------------------------------------- stages */
static void clear_things(void) {
    u8 i;
    for (i = 0; i < E_MAX; i++) en[i].st = 0;
    for (i = 0; i < B_MAX; i++) bl[i].on = 0;
    for (i = 0; i < S_MAX; i++) sh[i].on = 0;
    for (i = 0; i < FX_MAX; i++) fx[i].t = 0;
    for (i = 0; i < WV_MAX; i++) wv[i].left = 0;
}
static void start_stage(void) {
    clear_things();
    hide_all();
    setup_bg();
    stage_t = 0; wave_i = 0; boss_on = 0; bshown = 0xFF;
    px = 80; py = 120; pfx = 0; pfy = 0; bank = 0; invul = 60; burst_t = 0; slow_t = 0;
    cool[0] = 0; cool[1] = 3;
    shield = 100; spec_n = 3;
    hud(1);
    put_centre(8, st_name[stage], P1_HI);
    mode = G_INTRO; mode_tk = 0;
}

static u8 n_weap(void) { u8 n; n = (u8)(2 + stage); if (n > N_WEAP || loop) n = N_WEAP; return n; }
static u8 n_spec(void) { u8 n; n = (u8)(1 + stage); if (n > N_SPEC || loop) n = N_SPEC; return n; }

static void arm_draw(void) {
    char b[20];
    u8 r, k;
    const char *v;
    for (r = 0; r < 3; r++) {
        if (r == 0) v = W_NAME[wing[0]]; else if (r == 1) v = W_NAME[wing[1]]; else v = S_NAME[special];
        for (k = 0; k < 19; k++) b[k] = ' ';
        b[19] = 0;
        put_text(0, (u8)(9 + r * 2), b, P1_TEXT);
        if (r == 0) put_text(1, 9, "LEFT WING", P1_DIM);
        if (r == 1) put_text(1, 11, "RIGHT WING", P1_DIM);
        if (r == 2) put_text(1, 13, "SPECIAL", P1_DIM);
        if (sel_row == r) { put_text(11, (u8)(9 + r * 2), "<", P1_HI); put_text(19, (u8)(9 + r * 2), ">", P1_HI); }
        if (sel_row == r) put_text(12, (u8)(9 + r * 2), v, P1_HI); else put_text(12, (u8)(9 + r * 2), v, P1_TEXT);
    }
    if (sel_row == 3) put_centre(16, "> LAUNCH <", P1_HI); else put_centre(16, "  LAUNCH  ", P1_TEXT);
}

static void go_arm(void) {
    char b[12];
    clear_planes();
    hide_all();
    mode = G_ARM; mode_tk = 0; sel_row = 3;
    b[0] = 'S'; b[1] = 'T'; b[2] = 'A'; b[3] = 'G'; b[4] = 'E'; b[5] = ' ';
    if (stage >= 9) { b[6] = '1'; b[7] = (char)('0' + stage - 9); b[8] = 0; } else { b[6] = (char)('1' + stage); b[7] = 0; }
    put_centre(2, b, P1_HI);
    if (loop) {
        b[0] = 'L'; b[1] = 'O'; b[2] = 'O'; b[3] = 'P'; b[4] = ' '; b[5] = (char)('1' + loop); b[6] = 0;
        put_centre(0, b, P1_RED);
    }
    put_centre(3, st_name[stage], P1_TEXT);
    put_centre(5, "ARM THE SHIP", P1_DIM);
    if (!loop && stage > 0 && stage + 1 < N_WEAP) {
        put_text(2, 18, "NEW: ", P1_HI); put_text(7, 18, W_NAME[stage + 1], P1_HI);
        sfx(SFX_UNLOCK);
    }
    arm_draw();
}

static void arm_frame(void) {
    u8 *v, n;
    if (press & J_UP) { if (sel_row > 0) sel_row--; sfx(SFX_MOVE); arm_draw(); }
    if (press & J_DOWN) { if (sel_row < 3) sel_row++; sfx(SFX_MOVE); arm_draw(); }
    if ((press & (J_LEFT | J_RIGHT)) && sel_row < 3) {
        if (sel_row == 2) { v = &special; n = n_spec(); }
        else { v = &wing[sel_row]; n = n_weap(); }
        if (press & J_RIGHT) { (*v)++; if (*v >= n) *v = 0; }
        else { if (*v == 0) *v = (u8)(n - 1); else (*v)--; }
        sfx(SFX_MOVE); arm_draw();
    }
    if ((press & J_A) && (sel_row == 3 || mode_tk > 20)) {
        if (sel_row != 3 && !(press & J_A)) return;
        sfx(SFX_OK);
        start_stage();
    }
}

/* ---------------------------------------------------------------- screens */
static void go_title(void) {
    clear_planes();
    hide_all();
    mode = G_TITLE; mode_tk = 0;
    put_centre(3, GAME_NAME, P1_HI);
    put_centre(5, "ARM UP. FLY IN.", P1_DIM);
    put_centre(16, "STUDIO SO NOT KANSAI", P1_DIM);
    put_centre(18, "OPTION: MUSIC", P1_DIM);
    set_pal(PAL1, P1_HI, 0, st_col[0][0], 0x0100, 0x0333);
}
static void title_frame(void) {
    char b[10];
    if ((mode_tk & 31U) == 0) { if (mode_tk & 32U) put_centre(13, "PRESS A", P1_TEXT); else clear_row(13); }
    if (press & J_OPTION) {
        music_pref = (u8)(music_pref ^ 1U); music(music_pref);
        if (music_pref) put_centre(11, " MUSIC ON ", P1_DIM); else put_centre(11, " MUSIC OFF", P1_DIM);
    }
    if (best_stage > 0) {
        b[0] = '<'; b[1] = ' '; b[2] = 'S'; b[3] = 'T'; b[4] = 'A'; b[5] = 'G'; b[6] = 'E'; b[7] = ' ';
        num_str(b + 8, (u16)(stage + 1U), 2); if (b[8] == '0') b[8] = ' ';
        put_text(4, 15, b, P1_TEXT); put_text(15, 15, ">", P1_TEXT);
        if ((press & J_LEFT) && stage > 0) { stage--; sfx(SFX_MOVE); }
        if ((press & J_RIGHT) && stage < best_stage) { stage++; sfx(SFX_MOVE); }
    }
    if (press & J_A) {
        sfx(SFX_OK);
        lives = 3; score = 0; loop = 0;
        go_arm();
    }
}
static void intro_frame(void) {
    bg_tick();
    if (mode_tk > 90) { clear_row(8); mode = G_PLAY; mode_tk = 0; }
}
static void play_tick(void) {
    u8 i;
    bg_tick();
    ship_tick();
    waves_tick();
    for (i = 0; i < E_MAX; i++) {
        if (!en[i].st) continue;
        if (slow_t && (mode_tk & 1U)) continue;
        enemy_tick(i);
    }
    /* the bomb's flash fades */
    if (R_BGPAL != 0x0100) R_BGPAL = 0x0100;
    bullets_tick();
    shots_tick();
    touch_tick();
    fx_tick();
}
static void clear_frame(void) {
    u8 i;
    bg_tick();
    fx_tick();
    if (mode_tk == 1) { for (i = 0; i < S_MAX; i++) sh[i].on = 0; put_centre(8, "STAGE CLEAR", P1_HI); sfx(SFX_CLEAR); }
    if ((mode_tk & 15U) == 0 && mode_tk < 64)
        burst((s16)(en[boss_i].x + (s16)(rand16() & 31U) - 16), (s16)(en[boss_i].y + (s16)(rand16() & 31U) - 16), 1);
    if (mode_tk > 180) {
        stage++;
        if (stage >= N_STAGES) {
            /* round again, harder */
            mode = G_END; mode_tk = 0;
            clear_planes(); hide_all();
            return;
        }
        if (stage > best_stage) best_stage = stage;
        go_arm();
    }
}
static void dead_frame(void) {
    bg_tick();
    fx_tick();
    shots_tick();
    if (mode_tk > 90) {
        if (lives > 1) {
            lives--; shield = 100; invul = 120; px = 80; py = 124;
            mode = G_PLAY; mode_tk = 0;
        } else {
            mode = G_OVER; mode_tk = 0;
            put_centre(7, "GAME OVER", P1_RED);
            put_centre(10, "A: TRY AGAIN", P1_TEXT);
            put_centre(12, "OPTION: TITLE", P1_DIM);
        }
    }
}
static void over_frame(void) {
    if (mode_tk < 30) return;
    if (press & J_A) { sfx(SFX_OK); lives = 3; score = 0; go_arm(); }
    else if (press & J_OPTION) go_title();
}
static void end_frame(void) {
    char b[8];
    if (mode_tk == 2) {
        sfx(SFX_CLEAR);
        put_centre(4, "THE GATE IS DOWN", P1_HI);
        put_centre(6, "YOU FLEW IT ALL", P1_TEXT);
        num_str(b, score, 5); b[5] = '0'; b[6] = 0;
        put_centre(9, "SCORE", P1_DIM);
        put_centre(10, b, P1_TEXT);
        put_centre(13, "AGAIN, HARDER", P1_RED);
        put_centre(15, "PRESS A", P1_TEXT);
    }
    if (mode_tk > 240 && (press & J_A)) {
        if (loop < 8) loop++;
        stage = 0;
        go_arm();
    }
}

/* ---------------------------------------------------------------- setup and the loop */
static void load_gfx(void) {
    u8 i;
    const char *fc;
    u16 k;
    for (k = 0; k < 8; k++) TRAM[k] = 0;
    InstallTileSetAt((const unsigned short (*)[8])ui_tiles, (u16)(N_UI * 8), UI_BASE);
    InstallTileSetAt((const unsigned short (*)[8])fx_tiles, (u16)(N_FX * 8), FX_BASE);
    InstallTileSetAt((const unsigned short (*)[8])st_tiles, (u16)(N_ST * 8), ST_BASE);
    set_pal(PAL1, P1_TEXT, 0, 0x0FFF, 0x0100, 0x0333);
    set_pal(PAL1, P1_HI, 0, 0x0FA7, 0x0100, 0x0333);
    set_pal(PAL1, P1_RED, 0, 0x034F, 0x0100, 0x0333);
    set_pal(PAL1, P1_DIM, 0, 0x0666, 0x0100, 0x0222);
    set_pal(SPAL, SP_SHIP, 0, PAL_SHIP_1, PAL_SHIP_2, PAL_SHIP_3);
    set_pal(SPAL, SP_FOE, 0, PAL_FOE_1, PAL_FOE_2, PAL_FOE_3);
    set_pal(SPAL, SP_SHOT, 0, 0x0FFF, 0x0CCC, 0x0888);
    set_pal(SPAL, SP_FLASH, 0, 0x0FFF, 0x0FFF, 0x0FFF);
    set_pal(SPAL, SP_BURST, 0, 0x0FFF, 0x006F, 0x00FF);
    set_pal(SPAL, SP_BULLET, 0, 0x0FDB, 0x0FDB, 0x0FFF);
    R_BGPAL = 0x0100;
    R_BGCTL = 0x80;
    fc = FONT_CHARS;
    k = 0;
    for (i = 0; fc[i]; i++) if (fc[i] == ' ') k = i;
    for (i = 0; i < 64; i++) char_tile[i] = (u8)k;
    for (i = 0; fc[i]; i++) char_tile[((u8)fc[i] - 32) & 63] = i;
    for (i = 0; i <= NEAR_Y - HORIZON; i++) appr[i] = (u8)((u16)i * 255U / (u16)(NEAR_Y - HORIZON));
}

static void pause_info(void) {
    char b[20];
    put_centre(8, "PAUSE", P1_TEXT);
    b[0] = 'F'; b[1] = 'P'; b[2] = 'S'; b[3] = ' ';
    b[4] = (char)('0' + fps / 10U); b[5] = (char)('0' + fps % 10U); b[6] = 0;
    put_centre(10, b, P1_DIM);
    b[0] = 'C'; b[1] = 'P'; b[2] = 'U'; b[3] = ' ';
    num_str(b + 4, cpu_avg, 3);
    b[7] = ' '; b[8] = 'P'; b[9] = 'E'; b[10] = 'A'; b[11] = 'K'; b[12] = ' ';
    num_str(b + 13, cpu_peak, 3);
    put_centre(11, b, P1_DIM);
}

void main(void) {
    u8 vb, now, el, i, line0, f;
    u16 used;
    InitNGPC();
    CpuSpeed(0);
    SysSetSystemFont();
    ClearScreen(SCR_1_PLANE);
    ClearScreen(SCR_2_PLANE);
    rnd = 0x5EEDU;
    load_gfx();
    sound_init();
    stage = 0; best_stage = 0; paused = 0; lives = 3; score = 0; loop = 0;
    music_pref = 1; music(1);
    wing[0] = W_TWIN; wing[1] = W_TWIN; special = S_BOMB;
    spn_last = 64; bbuf = 0; bshown = 0xFF;
    go_title();
    prev = 0;
    vb = VBCounter;
    while (1) {
        while (VBCounter == vb) ;
        now = VBCounter;
        el = (u8)(now - vb);
        vb = now;
        line0 = R_RASV;
        if (el > 2) el = 2;
        sfx_flush();
        for (i = 0; i < el; i++) {
            pad = JOYPAD;
            press = (u8)(pad & (u8)~prev);
            prev = pad;
            rand16();
            if (mode == G_PLAY && (press & J_OPTION)) {
                paused = (u8)(paused ^ 1U);
                if (paused) music(0); else music(music_pref);
                if (paused) pause_info(); else { clear_row(8); clear_row(10); clear_row(11); }
            }
            if (paused) continue;
            music_tick();
            mode_tk++;
            if (mode == G_TITLE) title_frame();
            else if (mode == G_ARM) arm_frame();
            else if (mode == G_INTRO) intro_frame();
            else if (mode == G_PLAY) play_tick();
            else if (mode == G_CLEAR) clear_frame();
            else if (mode == G_DEAD) dead_frame();
            else if (mode == G_OVER) over_frame();
            else if (mode == G_END) end_frame();
        }
        if (mode == G_TITLE) {
            /* the ship banks back and forth on the title */
            spn = 0;
            f = (u8)((mode_tk >> 5) & 7U);
            if (f > 4) f = (u8)(8 - f);
            draw_frame((u8)(SF_SHIP + f), 80, 84, SP_SHIP);
            spr_end();
        } else if (mode == G_ARM) {
            spn = 0;
            draw_frame((u8)(SF_SHIP + 2), 80, 56, SP_SHIP);
            spr_end();
        } else if (mode == G_END) {
            spn = 0; spr_end();
        } else {
            draw_world();
            hud(0);
        }
        frames_drawn++;
        fps_n++;
        fps_vb = (u8)(fps_vb + el);
        if (fps_vb >= 60) { fps = fps_n; fps_n = 0; fps_vb = 0; }
        if (!paused) {
            f = (u8)(VBCounter - now);
            used = (u16)((u16)f * 199U + (u16)R_RASV);
            if (used >= line0) used = (u16)(used - line0); else used = 0;
            used = (u16)((u32)used * 100UL / 199UL);
            load_sum = (u16)(load_sum + used);
            if (used > load_pk) load_pk = used;
            load_n++;
            if (load_n >= 32) { cpu_avg = (u16)(load_sum >> 5); cpu_peak = load_pk; load_sum = 0; load_pk = 0; load_n = 0; }
        }
    }
}
