/* Everything an app needs. See docs/apps.md. */
#pragma once
#include "board.h"
#include "level.h"
#include "lights.h"
#include "player.h"
#include "settings.h"
#include "wifi.h"
/* Your app starts here, in its own task (3 KB of stack), once the lights and console run.
 * It may return, or loop forever as long as it calls vTaskDelay(). */
void app_main(void);

#define GHOST_VERSION "0.19.1"
