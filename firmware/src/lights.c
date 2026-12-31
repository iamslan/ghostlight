#include "lights.h"
#include <stdlib.h>
#include "FreeRTOS.h"
#include "task.h"
#include "board.h"
#include "level.h"
#include "auto.h"
#include "player.h"
#include "settings.h"
#include "update.h"

const char *const light_name[LIGHTS] = { "Outer lights", "Inner light", "Red light" };
const char *const fx_name[FX_COUNT] = { "None", "Pulse", "Blink", "Flicker", "Sound", "Auto" };
light_t lights[LIGHTS];
volatile show_t lights_show = SHOW_BOOTING;

void lights_linked(void) { if (lights_show == SHOW_NOTHING) lights_show = SHOW_READY; }

void lights_return(void)
{
    for (unsigned i = 0; i < LIGHTS; i++) lights[i] = (light_t){ settings.light[i].on, settings.light[i].bright, settings.light[i].fx };
}

void lights_set(unsigned i, light_t l)
{
    lights[i] = l;
    if (settings.light[i].on == l.on && settings.light[i].bright == l.bright && settings.light[i].fx == l.fx) return;
    settings.light[i].on = l.on; settings.light[i].bright = l.bright; settings.light[i].fx = l.fx;
    player_remember();
}

static void lights_task(void *arg)
{
    static unsigned now[LIGHTS], flicker[LIGHTS];
    TickType_t wake = xTaskGetTickCount();
    (void)arg;
    static unsigned voice, body;                    /* loudness now, and a slower follower */
    for (unsigned t = 0;; t++) {
        unsigned heard = level_now();
        voice = heard > voice ? (voice + 2 * heard) / 3 : voice > heard + 20 ? voice - 20 : heard;
        body = (body * 7 + voice + 4) / 8;
        show_t show = lights_show;
        player_state_t playing = player_state();
        auto_in_t in = { voice, body, settings.volume, playing == PLAYER_PLAYING, playing == PLAYER_PAUSED, player_muted(), show != SHOW_NOTHING };
        auto_out_t self = auto_frame(&in);
        static show_t was = SHOW_NOTHING;
        static unsigned since;                          /* 20 ms frames since the show last changed */
        if (show != was) { was = show; since = 0; } else if (since < 60000) since++;
        if (show == SHOW_READY && since >= 80) { lights_show = SHOW_NOTHING; show = SHOW_NOTHING; }
        bool key = update_key_open();
        for (unsigned i = 0; i < LIGHTS; i++) {
            light_t l = lights[i];
            /* A borrowed light (Claude, a game, the sound of the PC) still moves with the voice, if its owner left it on Auto. */
            if (playing == PLAYER_PLAYING && settings.light[i].fx == FX_AUTO) l = (light_t){ settings.light[i].on, settings.light[i].bright, FX_AUTO };
            unsigned v = l.on ? l.bright : 0;
            if (l.fx == FX_PULSE) v = v * (30 + light_wave(t, 150) * 225 / 255) / 255;
            if (l.fx == FX_BLINK && t / 25 & 1) v = 0;
            if (l.fx == FX_FLICKER) { if (t % 4 == 0) flicker[i] = 90 + (unsigned)rand() % 166; v = v * flicker[i] / 255; }
            if (l.fx == FX_SOUND) v = v * (12 + voice * 243 / 255) / 255;
            if (l.fx == FX_AUTO) v = v * self.v[i] / 255;
            if (show == SHOW_CONNECTING) v = i == INNER ? light_wave(t, 100) : 0;
            if (show == SHOW_BOOTING) v = light_wave(t, 70);                   /* all three breathe as one: waking up */
            if (show == SHOW_NOWIFI) v = i == INNER ? light_wave(t, 100) : i == RED ? (t / 25 & 1 ? 0 : 70) : 0;
            if (show == SHOW_READY) v = i == OUTER ? (since < 40 ? since * 255 / 40 : since < 80 ? (80 - since) * 255 / 40 : 0)
                                                   : i == INNER ? 120 : 0;   /* a short welcoming sweep */
            if (show == SHOW_SETUP) v = i == INNER ? light_wave(t, 120) : i == OUTER ? 255 - light_wave(t, 120) : 0;
            if (show == SHOW_UPDATING) v = t / 8 % LIGHTS == i ? 255 : 0;
            if (show == SHOW_SPEAKING) {
                /* the eye follows every syllable, the outer lights swell with the sentence, and
                 * the red light joins the stronger syllables, unless its owner switched it off */
                if (i == INNER) v = 25 + voice * 230 / 255;
                if (i == OUTER) v = 15 + body * 200 / 255;
                if (i == RED) v = settings.light[RED].on && voice > 90 ? (voice - 90) * 255 / 165 : 0;
            }
            if (key && show != SHOW_SPEAKING && show != SHOW_UPDATING) v = i == RED ? light_wave(t, 60) : i == OUTER ? 255 - light_wave(t, 60) : 90;   /* open for a new key */
            unsigned step = show == SHOW_SPEAKING || l.fx == FX_SOUND || (l.fx == FX_AUTO && self.quick) ? 70 : 12;      /* fade: 0 to full in 0.4 s, or fast */
            now[i] = now[i] + step < v ? now[i] + step : now[i] > v + step ? now[i] - step : v;
            board_light(i, now[i]);
        }
        vTaskDelayUntil(&wake, 20 / portTICK_PERIOD_MS);
    }
}

void lights_start(void)
{
    if (settings.lights_kept != 1) for (unsigned i = 0; i < LIGHTS; i++) settings.light[i].on = 1, settings.light[i].bright = 255, settings.light[i].fx = FX_AUTO;
    settings.lights_kept = 1;                       /* reaches the flash with the next change */
    for (unsigned i = 0; i < LIGHTS; i++) {
        if (settings.light[i].fx >= FX_COUNT) settings.light[i].fx = FX_AUTO;
        if (!settings.light[i].bright) settings.light[i].bright = 1;
    }
    lights_return();
    xTaskCreate(lights_task, "light", 1024 / sizeof(StackType_t), NULL, 5, NULL);
}
