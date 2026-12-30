/* Example app: a quiet lamp. The outer lights breathe slowly, and every hour the Ghost beeps twice.
 * Build it with:  python build.py --app examples/clock_glow.c */
#include "FreeRTOS.h"
#include "task.h"
#include "ghost.h"

void app_main(void)
{
    lights[OUTER] = (light_t){ .on = true, .bright = 60, .fx = FX_PULSE };
    for (;;) {
        for (int minute = 0; minute < 60; minute++) vTaskDelay(pdMS_TO_TICKS(60000));
        if (player_state() == PLAYER_IDLE) {           /* never talk over music */
            player_beep(880, 80);
            vTaskDelay(pdMS_TO_TICKS(150));
            player_beep(1320, 120);
        }
    }
}
