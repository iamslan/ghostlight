/* The "Auto" effect: the lights show what the Ghost is doing, by themselves.
 * idle: the eye breathes and blinks now and then, the outer lights glow faintly; after ten quiet minutes it rests
 * music: the eye follows the sound, the outer lights swell with it, red joins the loudest moments
 * paused: slow and dim    volume changed: the outer lights show the level    muted: a small red glow
 * Speaking, starting, updating and Wi-Fi have their own show in every mode (lights.h). */
#pragma once
#include <stdbool.h>
#include <stdint.h>
typedef struct {
    unsigned voice, body;           /* how loud now, and a slower follower: 0-255 */
    unsigned volume;                /* 0-100 */
    bool music, paused, muted, busy;/* busy: something else happens, such as speaking; stay awake */
} auto_in_t;
typedef struct { uint8_t v[3]; bool quick; } auto_out_t;    /* brightness of OUTER, INNER, RED; quick: follow at once */
auto_out_t auto_frame(const auto_in_t *in);                 /* call every 20 ms */
unsigned light_wave(unsigned t, unsigned period);           /* smooth up and down over `period` frames: 0-255 */
