/* sound.c - DEEHPLIS sound effects. One new effect a frame (the Z80 mailbox);
 * sfx() keeps the most important request, sfx_flush() sends it in V-blank.
 * Channels 1 and 2 only. Tone ~ 96000 / tone Hz; a positive step falls.
 * The table MUST be const (the startup never copies initialised RAM data). */
#include "sound.h"

static const SOUNDEFFECT game_sounds[N_SFX + N_NOTES] = {
 /*      Ch Len Rpt  Tone   Step  TSpd OWB  TLo    THi   Vol VS VSpd OWB VLo VHi */
 /* 1 SHOT   */ { 1,  2, 0, 0x0050,0x0020,1,0, 0x0050,0x00C0,  9,4,1,0,0,15 },
 /* 2 HIT    */ { 2,  2, 0, 0x0200,0x0080,1,0, 0x0200,0x0400, 10,4,1,0,0,15 },
 /* 3 BOOM   */ { 2, 12, 0, 0x0030,0x0006,2,0, 0x0010,0x0080, 15,1,2,0,0,15 },
 /* 4 BIGBOOM*/ { 2, 30, 0, 0x0300,0x0010,1,0, 0x0300,0x03FF, 15,1,3,0,0,15 },
 /* 5 SPECIAL*/ { 1, 20, 0, 0x0040,0x0008,1,1, 0x0030,0x0090, 15,1,2,0,0,15 },
 /* 6 EFIRE  */ { 1,  3, 0, 0x0090,0x0010,1,0, 0x0090,0x00C0,  8,3,1,0,0,15 },
 /* 7 HURT   */ { 2,  8, 0, 0x0100,0x0020,2,0, 0x0080,0x0380, 14,2,2,0,0,15 },
 /* 8 MOVE   */ { 1,  2, 0, 0x0180,0x0040,1,0, 0x0180,0x0200,  9,4,1,0,0,15 },
 /* 9 OK     */ { 1,  5, 0, 0x00C0,0x0020,1,1, 0x00A0,0x00E0, 13,2,1,0,0,15 },
 /*10 CLEAR  */ { 1, 24, 0, 0x00A0,0x0008,2,1, 0x0070,0x00C0, 15,1,2,1,6,15 },
 /*11 ALARM  */ { 1, 20, 0, 0x0060,0x0004,1,1, 0x0060,0x0070, 13,1,4,0,0,15 },
 /*12 UNLOCK */ { 1, 16, 0, 0x0080,0x0010,1,1, 0x0060,0x00A0, 14,1,2,1,6,15 },
 /* music: one effect per note. Arpeggio on channel 2, a soft decay; bass on channel 1,
    held. Tone barely bounces (step 1, slow) so it plays a steady pitch. */
 /*13 F#3 */ { 2, 20, 0, 0x0207,0x0001,8,1, 0x0207,0x0208, 10,1,3,0,0,15 },
 /*14 G#3 */ { 2, 20, 0, 0x01CE,0x0001,8,1, 0x01CE,0x01CF, 10,1,3,0,0,15 },
 /*15 A3  */ { 2, 20, 0, 0x01B4,0x0001,8,1, 0x01B4,0x01B5, 10,1,3,0,0,15 },
 /*16 B#3 */ { 2, 20, 0, 0x016F,0x0001,8,1, 0x016F,0x0170, 10,1,3,0,0,15 },
 /*17 C#4 */ { 2, 20, 0, 0x015A,0x0001,8,1, 0x015A,0x015B, 10,1,3,0,0,15 },
 /*18 D4  */ { 2, 20, 0, 0x0147,0x0001,8,1, 0x0147,0x0148, 10,1,3,0,0,15 },
 /*19 D#4 */ { 2, 20, 0, 0x0135,0x0001,8,1, 0x0135,0x0136, 10,1,3,0,0,15 },
 /*20 E4  */ { 2, 20, 0, 0x0123,0x0001,8,1, 0x0123,0x0124, 10,1,3,0,0,15 },
 /*21 F#4 */ { 2, 20, 0, 0x0103,0x0001,8,1, 0x0103,0x0104, 10,1,3,0,0,15 },
 /*22 G#2 */ { 1, 60, 0, 0x039D,0x0001,8,1, 0x039D,0x039E,  9,1,8,0,0,15 },
 /*23 A2  */ { 1, 60, 0, 0x0369,0x0001,8,1, 0x0369,0x036A,  9,1,8,0,0,15 },
 /*24 B2  */ { 1, 60, 0, 0x030A,0x0001,8,1, 0x030A,0x030B,  9,1,8,0,0,15 },
 /*25 C#3 */ { 1, 60, 0, 0x02B5,0x0001,8,1, 0x02B5,0x02B6,  9,1,8,0,0,15 },
 /*26 F#3b*/ { 1, 60, 0, 0x0207,0x0001,8,1, 0x0207,0x0208,  9,1,8,0,0,15 }
};

static const u8 prio[N_SFX + 1] = { 0, 1, 3, 5, 9, 8, 2, 7, 3, 4, 9, 8, 9 };
static u8 pending;

/* ---- music: the opening of Beethoven's Moonlight Sonata (1801, public domain), our own
   arrangement. The famous triplets loop over four bars, the bass under them. Each note is
   an effect from the table above; game sounds take the frame first and the note waits. */
#define TRIPLET 14          /* frames per triplet note */
#define N_SLOTS 48          /* four bars of twelve */
static const u8 ARP[N_SLOTS] = {
    14,17,20, 14,17,20, 14,17,20, 14,17,20,      /* C#m: G# C# E */
    14,17,20, 14,17,20, 14,17,20, 14,17,20,      /* over B */
    15,17,20, 15,17,20, 15,18,21, 15,18,21,      /* A: A C# E, then F#: A D F# */
    14,16,21, 14,17,20, 14,17,19, 13,16,19       /* G#7: G# B# F#, G# C# E, G# C# D#, F# B# D# */
};
static const u8 BASS_AT[5] = { 0, 12, 24, 30, 36 };
static const u8 BASS_ID[5] = { 25, 24, 23, 26, 22 };   /* C#, B, A, F#, G# */
static u8 music_on, mt, slot, mq[2], mqn;

void music(u8 on) {
    music_on = on;
    mt = 0; slot = N_SLOTS - 1; mqn = 0;
}
void music_tick(void) {
    u8 b;
    if (!music_on) return;
    mt++;
    if (mt < TRIPLET) return;
    mt = 0;
    slot++;
    if (slot >= N_SLOTS) slot = 0;
    mqn = 0;
    mq[mqn++] = ARP[slot];
    for (b = 0; b < 5; b++) if (BASS_AT[b] == slot) mq[mqn++] = BASS_ID[b];
}

void sound_init(void) {
    InstallSoundDriver();
    InstallSounds(game_sounds, N_SFX + N_NOTES);
    pending = 0;
    music_on = 0; mqn = 0;
}
void sfx(u8 id) {
    if (id == 0 || id > N_SFX) return;
    if (pending == 0 || prio[id] >= prio[pending]) pending = id;
}
void sfx_flush(void) {
    /* one new sound a frame: a game sound first, otherwise the next music note */
    if (pending == SFX_SHOT && mqn) pending = 0;      /* the guns never cut a note */
    if (pending) { PlaySound(pending); pending = 0; }
    else if (mqn) {
        PlaySound(mq[0]);
        mq[0] = mq[1];
        mqn--;
    }
}
