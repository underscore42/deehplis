/* sound.h - DEEHPLIS sound effects (Studio So Not Kansai) */
#ifndef SOUND_H
#define SOUND_H
#include "ngpc.h"
#include "library.h"

#define SFX_SHOT      1    /* your guns */
#define SFX_HIT       2    /* a shot hits */
#define SFX_BOOM      3    /* an enemy blows up */
#define SFX_BIGBOOM   4    /* a boss, or you */
#define SFX_SPECIAL   5    /* bomb / slow / burst */
#define SFX_EFIRE     6    /* an enemy fires */
#define SFX_HURT      7    /* your shield takes a hit */
#define SFX_MOVE      8    /* menu move */
#define SFX_OK        9    /* menu select */
#define SFX_CLEAR    10    /* stage clear */
#define SFX_ALARM    11    /* a boss arrives */
#define SFX_UNLOCK   12    /* a new weapon */
#define N_SFX        12
#define N_NOTES      14   /* music notes follow the effects in the table */

void sound_init(void);
void sfx(u8 id);
void sfx_flush(void);
void music(u8 on);         /* start (from the top) or stop the music */
void music_tick(void);     /* once per frame */
#endif
