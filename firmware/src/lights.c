#include "lights.h"
#include <stdlib.h>
#include "FreeRTOS.h"
#include "task.h"
#include "board.h"
#include "level.h"

const char *const light_name[LIGHTS] = { "Outer lights", "Inner light", "Red light" };
const char *const fx_name[FX_COUNT] = { "None", "Pulse", "Blink", "Flicker", "Sound" };
light_t lights[LIGHTS] = { { false, 255, FX_NONE }, { true, 120, FX_NONE }, { false, 255, FX_NONE } };
volatile show_t lights_show = SHOW_BOOTING;

void lights_linked(void) { if (lights_show == SHOW_NOTHING) lights_show = SHOW_READY; }

/* Smooth up and down over `period` ticks of 20 ms: 0-255. */
static unsigned wave(unsigned t, unsigned period)
{
    unsigned x = t % period * 510 / period;
    if (x > 255) x = 510 - x;
    return x * x * (765 - 2 * x) / (255 * 255);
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
        static show_t was = SHOW_NOTHING;
        static unsigned since;                          /* 20 ms frames since the show last changed */
        if (show != was) { was = show; since = 0; } else if (since < 60000) since++;
        if (show == SHOW_READY && since >= 80) { lights_show = SHOW_NOTHING; show = SHOW_NOTHING; }
        for (unsigned i = 0; i < LIGHTS; i++) {
            light_t l = lights[i];
            unsigned v = l.on ? l.bright : 0;
            if (l.fx == FX_PULSE) v = v * (30 + wave(t, 150) * 225 / 255) / 255;
            if (l.fx == FX_BLINK && t / 25 & 1) v = 0;
            if (l.fx == FX_FLICKER) { if (t % 4 == 0) flicker[i] = 90 + (unsigned)rand() % 166; v = v * flicker[i] / 255; }
            if (l.fx == FX_SOUND) v = v * (12 + voice * 243 / 255) / 255;
            if (show == SHOW_CONNECTING) v = i == INNER ? wave(t, 100) : 0;
            if (show == SHOW_BOOTING) v = wave(t, 70);                   /* all three breathe as one: waking up */
            if (show == SHOW_NOWIFI) v = i == INNER ? wave(t, 100) : i == RED ? (t / 25 & 1 ? 0 : 70) : 0;
            if (show == SHOW_READY) v = i == OUTER ? (since < 40 ? since * 255 / 40 : since < 80 ? (80 - since) * 255 / 40 : 0)
                                                   : i == INNER ? 120 : 0;   /* a short welcoming sweep */
            if (show == SHOW_SETUP) v = i == INNER ? wave(t, 120) : i == OUTER ? 255 - wave(t, 120) : 0;
            if (show == SHOW_UPDATING) v = t / 8 % LIGHTS == i ? 255 : 0;
            if (show == SHOW_SPEAKING) {
                /* the eye follows every syllable, the outer lights swell with the sentence, and
                 * the red light, if it is on, joins the loudest moments */
                if (i == INNER) v = 25 + voice * 230 / 255;
                if (i == OUTER) v = 15 + body * 200 / 255;
                if (i == RED) v = v && voice > 170 ? (voice - 170) * 3 : 0;
            }
            unsigned step = show == SHOW_SPEAKING || l.fx == FX_SOUND ? 70 : 12;      /* fade: 0 to full in 0.4 s, or fast */
            now[i] = now[i] + step < v ? now[i] + step : now[i] > v + step ? now[i] - step : v;
            board_light(i, now[i]);
        }
        vTaskDelayUntil(&wake, 20 / portTICK_PERIOD_MS);
    }
}

void lights_start(void) { xTaskCreate(lights_task, "light", 1024 / sizeof(StackType_t), NULL, 5, NULL); }
