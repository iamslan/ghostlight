/* The three lights. Set them and forget them: a task does the fading and the effects. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
enum { OUTER, INNER, RED, LIGHTS };                         /* light numbers */
enum { FX_NONE, FX_PULSE, FX_BLINK, FX_FLICKER, FX_SOUND, FX_COUNT };
extern const char *const light_name[LIGHTS], *const fx_name[FX_COUNT];
typedef struct { bool on; uint8_t bright, fx; } light_t;    /* bright: 0-255 */
extern light_t lights[LIGHTS];                              /* what the owner asked for; write it freely */

/* What the Ghost itself wants to show; it covers the above for as long as it lasts. */
typedef enum { SHOW_NOTHING, SHOW_CONNECTING, SHOW_SPEAKING, SHOW_UPDATING } show_t;
extern volatile show_t lights_show;
void lights_start(void);
