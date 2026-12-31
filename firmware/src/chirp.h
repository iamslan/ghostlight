/* The Ghost's own little voice: gliding, warbling, metallic chirps, computed as they play.
 * All original. No other headers, so the PC can render and check them too (test/chirp_host.c). */
#pragma once
#include <stdint.h>
#define CHIRP_RATE 16000u
#define CHIRP_ECHO 1760u                        /* samples of memory for the echo: 110 ms */
void chirp_begin(int which, int16_t *echo);     /* which: see player.h. echo: CHIRP_ECHO samples, or NULL for none */
uint32_t chirp_length(int which);               /* samples in all, echo included */
uint32_t chirp_fill(int16_t *out, uint32_t n);  /* samples written; fewer than n at the end */
