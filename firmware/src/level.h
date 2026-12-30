/* How loud is the sound that is coming out right now? Works for MP3 and 16-bit WAV
 * without decoding. WAV is exact. MP3 is a good guess: every frame carries its own volume
 * setting ("global gain"), which follows the real loudness roughly. Speech should be WAV. */
#pragma once
#include <stdint.h>
void level_reset(void);                          /* a new sound starts */
void level_feed(const uint8_t *d, uint32_t n);   /* the same bytes the sound chip gets */
void level_sent(uint32_t bytes);                 /* the chip has taken this many so far; it holds about 2 KB */
unsigned level_now(void);                        /* 0 = silent, 255 = as loud as this sound gets */
