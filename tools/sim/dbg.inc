#include <string.h>
/* sim-only, appended to main.c */
void dbg_state(char *b) {
    u8 i, ne = 0, ns = 0, nb = 0;
    for (i = 0; i < E_MAX; i++) if (en[i].st) ne++;
    for (i = 0; i < S_MAX; i++) if (sh[i].on) ns++;
    for (i = 0; i < B_MAX; i++) if (bl[i].on) nb++;
    sprintf(b, "mode%u stage%u t%5u drawn%u | ship %3d,%3d sh%3u lives%u | foes %2u shots %2u bullets %2u | boss%u hp%3u | spr %2u | score %u",
        mode, stage, stage_t, frames_drawn, px, py, shield, lives, ne, ns, nb, boss_on, boss_hp, spn_last, score);
}
static int env_i(const char *n, int d) { const char *e = getenv(n); return e ? atoi(e) : d; }
/* AUTO=1: fly under the nearest enemy, fire, sidestep shots. GOD=1 keeps the shield up.
   STAGE=n starts there. WEAP=l,r picks the wing weapons. */
int dbg_auto_pad(int vb) {
    static int pm = -1;
    int i, best = -1, bd = 999, keys = J_A;
    if (mode != pm) { printf("MODE %d -> %u at vb %d (stage %u)\n", pm, mode, vb, stage); pm = mode; }
    if (mode == G_TITLE) { if (env_i("STAGE", 0)) { stage = (u8)(env_i("STAGE", 1) - 1); best_stage = stage; } return (vb % 30 < 2) ? J_A : 0; }
    if (mode == G_ARM) { if (getenv("WEAP")) { wing[0] = (u8)atoi(getenv("WEAP")); wing[1] = (u8)atoi(strchr(getenv("WEAP"), ',') + 1); } return (vb % 30 < 2) ? J_A : 0; }
    if (mode == G_OVER || mode == G_END) return (vb % 40 < 2) ? J_A : 0;
    if (mode != G_PLAY) return 0;
    if (env_i("GOD", 0)) shield = 100;
    for (i = 0; i < E_MAX; i++) {
        int d;
        if (!en[i].st || en[i].y < FAR_Y) continue;
        d = abs(en[i].x - px);
        if (d < bd) { bd = d; best = i; }
    }
    if (best >= 0) { if (en[best].x < px - 3) keys |= J_LEFT; else if (en[best].x > px + 3) keys |= J_RIGHT; }
    for (i = 0; i < S_MAX; i++)
        if (sh[i].on && abs(sh[i].x - px) < 10 && sh[i].y < py && sh[i].y > py - 40) {
            keys &= ~(J_LEFT | J_RIGHT); keys |= (sh[i].x < px) ? J_RIGHT : J_LEFT; break;
        }
    if (py < 118) keys |= J_DOWN;
    if (boss_on && (vb % 400) == 5) keys |= J_B;
    return keys;
}
