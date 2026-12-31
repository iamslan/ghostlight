/* The three lights. Set them and forget them: a task does the fading and the effects. */
#pragma once
#include <stdbool.h>
#include <stdint.h>
enum { OUTER, INNER, RED, LIGHTS };                         /* light numbers */
enum { FX_NONE, FX_PULSE, FX_BLINK, FX_FLICKER, FX_SOUND, FX_AUTO, FX_COUNT };
extern const char *const light_name[LIGHTS], *const fx_name[FX_COUNT];
typedef struct { bool on; uint8_t bright, fx; } light_t;    /* bright: 0-255 */
extern light_t lights[LIGHTS];                              /* what they show now. Written directly, a change is only borrowed: */
void lights_set(unsigned i, light_t l);                     /* the owner's choice: also remembered after a restart */
void lights_return(void);                                   /* back from borrowed to the owner's choice */

/* What the Ghost itself wants to show; it covers the above for as long as it lasts.
 * The last four are start-up status, so you can read the Ghost across the room:
 * BOOTING (all three breathe together, waking up), CONNECTING (the eye breathes,
 * joining Wi-Fi), NOWIFI (eye breathes, red blinks: cannot reach Wi-Fi), READY (a
 * short outer sweep when it comes online, then back to normal), SETUP (eye and
 * outer trade places: it is open for new Wi-Fi from the owner's PC). */
typedef enum { SHOW_NOTHING, SHOW_CONNECTING, SHOW_SPEAKING, SHOW_UPDATING,
               SHOW_BOOTING, SHOW_NOWIFI, SHOW_READY, SHOW_SETUP } show_t;
extern volatile show_t lights_show;
void lights_start(void);
void lights_linked(void);   /* the first app or Home Assistant connected: a brief hello */
