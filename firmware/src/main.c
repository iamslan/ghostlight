/* Ghost base firmware: FreeRTOS, the start-up and the serial console.
 *
 * The console has the highest priority and never waits for Wi-Fi, so a Wi-Fi
 * problem cannot lock out the way back into the loader.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "FreeRTOS.h"
#include "task.h"
#include "hal.h"
#include "syslog.h"
#include "top.h"
#include "ghost.h"

enum { PRIO_WORK = 4, PRIO_CONSOLE = 9 };

static volatile bool wifi_busy, watch_pins;
static char ssid[33], pass[65];

static void wipe(char *p, size_t n) { for (volatile char *v = p; n--; ) *v++ = 0; }

static enum { ASK_COMMAND, ASK_SSID, ASK_PASS } state;

static void prompt(void)
{
    static const char *const p[] = { "ghost> ", "Network name: ", "Password (hidden, empty if open): " };
    printf("%s", p[state]);
    fflush(stdout);
}

static void do_join(void) { wifi_join(ssid, pass); wipe(pass, sizeof pass); }

static void work_task(void *job)
{
    ((void (*)(void))job)();
    wifi_busy = false;
    prompt();
    vTaskDelete(NULL);
}

static void run_job(void (*job)(void))
{
    if (wifi_busy) { printf("Busy, wait a moment.\n"); return; }
    wifi_busy = true;
    if (xTaskCreate(work_task, "work", 8192 / sizeof(StackType_t), (void *)job, PRIO_WORK, NULL) != pdPASS) {
        wifi_busy = false;
        wipe(pass, sizeof pass);
        printf("Not enough memory.\n");
    }
}

/* ---- finding the buttons: inputs only, nothing is driven ---- */
static const uint8_t probe[] = { HAL_GPIO_37 };
static const uint8_t probe_mode[] = { HAL_GPIO_37_GPIO37 };

static void pins_poll(void)
{
    static uint8_t last[sizeof probe];
    static bool on;
    if (!watch_pins) { on = false; return; }
    for (unsigned i = 0; i < sizeof probe; i++) {
        hal_gpio_data_t v = HAL_GPIO_DATA_LOW;
        if (!on) {
            hal_gpio_init((hal_gpio_pin_t)probe[i]);
            hal_gpio_set_direction((hal_gpio_pin_t)probe[i], HAL_GPIO_DIRECTION_INPUT);
            hal_pinmux_set_function((hal_gpio_pin_t)probe[i], probe_mode[i]);
        }
        hal_gpio_get_input((hal_gpio_pin_t)probe[i], &v);
        if (!on || v != last[i]) printf("GPIO%u is %s\n", probe[i], v ? "high" : "low");
        last[i] = v;
    }
    on = true;
}

/* The slide switch (GPIO37, read only, never driven): three quick slides ask the Ghost to
 * look for GHOSTLIGHT-SETUP, so the owner's PC can hand it a new Wi-Fi. Like the original. */
static void gesture_poll(void)
{
    static bool init, level;
    static uint8_t steady, slides;
    static unsigned window;
    hal_gpio_data_t v = HAL_GPIO_DATA_LOW;
    if (!init) {
        hal_gpio_init((hal_gpio_pin_t)HAL_GPIO_37);
        hal_gpio_set_direction((hal_gpio_pin_t)HAL_GPIO_37, HAL_GPIO_DIRECTION_INPUT);
        hal_pinmux_set_function((hal_gpio_pin_t)HAL_GPIO_37, HAL_GPIO_37_GPIO37);
        hal_gpio_get_input((hal_gpio_pin_t)HAL_GPIO_37, &v);
        init = true; level = v; return;
    }
    hal_gpio_get_input((hal_gpio_pin_t)HAL_GPIO_37, &v);
    if ((bool)v != level) { if (++steady >= 2) { level = v; steady = 0; if (slides < 200) slides++; window = 1; } }
    else steady = 0;
    if (window && ++window > 60) { window = 0; slides = 0; }     /* slides must come within a few seconds */
    if (slides >= 3) { slides = 0; window = 0; wifi_enter_setup(); }
}

/* ---- console ---- */
static void command(char *s)
{
    if (state == ASK_SSID) {
        strncpy(ssid, s, sizeof ssid - 1);
        state = *s ? ASK_PASS : ASK_COMMAND;
        return;
    }
    if (state == ASK_PASS) {
        state = ASK_COMMAND;
        size_t n = strlen(s);
        if (n && (n < 8 || n > 64)) { printf("A Wi-Fi password has 8 to 64 characters.\n"); return; }
        strcpy(pass, s);
        run_job(do_join);
        return;
    }
    if (!*s) return;
    if (!strcmp(s, "help"))
        printf("  info                 what is running\n"
               "  light outer|inner|red 0-255 [effect 0-4]\n"
               "  pins                 show button pins as they change (again to stop)\n"
               "  scan                 list Wi-Fi networks\n"
               "  join                 connect to one, and remember it\n"
               "  key                  show the key needed for updates over Wi-Fi\n"
               "  play URL | say URL   music, or an announcement\n"
               "  stop | pause | resume | volume 0-100 | beep [Hz] | sound\n"
               "  forget               erase the saved network\n"
               "  restart              restart the Ghost\n");
    else if (!strcmp(s, "info")) {
        printf("Ghost firmware " GHOST_VERSION " (" __DATE__ " " __TIME__ ")\n"
               "  up %u s, CPU %u MHz, free memory %u bytes (lowest %u)\n",
               (unsigned)(xTaskGetTickCount() / configTICK_RATE_HZ), (unsigned)(top_mcu_freq_get() / 1000000),
               (unsigned)xPortGetFreeHeapSize(), (unsigned)xPortGetMinimumEverFreeHeapSize());
            if (!wifi_is_up()) printf("  Wi-Fi off\n");
        else if (wifi_address()) { uint32_t a = wifi_address(); uint8_t *b = (uint8_t *)&a; printf("  Wi-Fi connected, address %u.%u.%u.%u, signal %d dBm\n", b[0], b[1], b[2], b[3], wifi_signal()); }
        else printf(wifi_is_stuck() ? "  Wi-Fi chip stuck: unplug the Ghost for a moment\n" : "  Wi-Fi on, not connected\n");
    } else if (!strncmp(s, "light ", 6)) {
        char n[8]; int v, fx = 0, i = -1;
        int got = sscanf(s + 6, "%7s %d %d", n, &v, &fx);
        if (got >= 2) i = !strcmp(n, "outer") ? OUTER : !strcmp(n, "inner") ? INNER : !strcmp(n, "red") ? RED : -1;
        if (i < 0 || v < 0 || v > 255 || fx < 0 || fx >= FX_COUNT) { printf("For example: light red 128\n"); return; }
        lights_show = SHOW_NOTHING;
        lights[i] = (light_t){ v > 0, (uint8_t)(v ? v : 1), (uint8_t)fx };
    } else if (!strcmp(s, "pins")) watch_pins = !watch_pins;
    else if (!strcmp(s, "scan")) run_job(wifi_scan);
    else if (!strcmp(s, "join")) {
        if (wifi_busy) printf("Busy, wait a moment.\n"); else state = ASK_SSID;
    } else if (!strcmp(s, "key")) {
        printf("Update key: ");
        for (int i = 0; i < 16; i++) printf("%02x", settings.update_key[i]);
        printf("\n");
    } else if (!strcmp(s, "sound")) player_report();
    else if (!strncmp(s, "play ", 5) || !strncmp(s, "say ", 4)) { if (!player_play(strchr(s, ' ') + 1, *s == 's')) printf("Cannot play that.\n"); }
    else if (!strcmp(s, "stop")) player_stop();
    else if (!strcmp(s, "pause") || !strcmp(s, "resume")) player_pause(*s == 'p');
    else if (!strncmp(s, "beep", 4) && (!s[4] || s[4] == ' ')) {
        unsigned hz = s[4] ? (unsigned)atoi(s + 5) : 660;
        if (hz < 50 || hz > 7000) printf("50 to 7000 Hz, please.\n"); else player_beep(hz, 400);
    } else if (!strncmp(s, "volume ", 7)) {
        unsigned v = (unsigned)atoi(s + 7);
        if (v > 100) printf("0 to 100, please.\n"); else player_volume(v);
    } else if (!strcmp(s, "forget")) {
        wipe(settings.ssid, sizeof settings.ssid);
        wipe(settings.pass, sizeof settings.pass);
        printf(settings_save() ? "Forgotten.\n" : "Could not erase it.\n");
    } else if (!strcmp(s, "restart")) { printf("Restarting.\n"); wifi_restart(); }
    else if (!strcmp(s, "full-reset-for-revive")) board_full_reset();
    else if (!strcmp(s, "test-hang")) { printf("Hanging; the watchdog must restart the Ghost.\n"); taskENTER_CRITICAL(); for (;;) { } }
    else printf("Unknown command. Type help.\n");
}

/* ghostflash.py announces itself with "GL" 'I' seq and six zero bytes. Zeros cannot
 * be typed, so a network name or password containing "GL" does not trigger this. */
static bool is_flash_request(uint8_t c)
{
    static unsigned n;
    static const char head[] = "GLI";
    if (n < 3)       n = c == (uint8_t)head[n] ? n + 1 : c == 'G';
    else if (n == 3) n++;
    else             n = c == 0 ? n + 1 : c == 'G';
    return n == 10;
}

static void console_task(void *arg)
{
    static char line[300];
    unsigned len = 0, tick = 0;
    (void)arg;
    printf("\n\n*** Ghost firmware " GHOST_VERSION " ***\nType help.\n");
    prompt();
    if (*settings.ssid) {
        strcpy(ssid, settings.ssid);
        strcpy(pass, settings.pass);
        run_job(do_join);
    } else lights_show = SHOW_NOTHING;
    for (;;) {
        int c;
        while ((c = board_getchar()) >= 0) {
            if (is_flash_request((uint8_t)c)) wifi_restart();
            if (c == '\r' || c == '\n') {
                static int prev;
                if (c == '\n' && prev == '\r') { prev = 0; continue; }
                prev = c;
                line[len] = 0;
                printf("\n");
                command(line);
                wipe(line, sizeof line);
                len = 0;
                prompt();
            } else if (c == 8 || c == 127) {
                if (len) { len--; printf("\b \b"); fflush(stdout); }
            } else if (c >= 32 && c != 255 && len < sizeof line - 1) {
                line[len++] = (char)c;
                __io_putchar(state == ASK_PASS ? '*' : c);
            }
        }
        if (++tick % 20 == 0) pins_poll();
        if (tick % 50 == 0) gesture_poll();
        if (tick % 500 == 0) board_feed_watchdog();
        vTaskDelay(1);
    }
}

static void sound_task(void *arg) { (void)arg; player_start(); vTaskDelete(NULL); }

/* Without an app, the Ghost is a Home Assistant speaker with three lights. */
__attribute__((weak)) void app_main(void) { }
static void app_task(void *arg) { (void)arg; app_main(); vTaskDelete(NULL); }

int main(void)
{
    board_init();
    settings_load();
    setvbuf(stdout, NULL, _IONBF, 0);       /* several tasks print: no shared buffer */
    log_init(NULL, NULL, NULL);
    xTaskCreate(console_task, "cons", 5120 / sizeof(StackType_t), NULL, PRIO_CONSOLE, NULL);
    lights_start();
    xTaskCreate(sound_task, "snd", 1536 / sizeof(StackType_t), NULL, 4, NULL);
    xTaskCreate(app_task, "app", 3072 / sizeof(StackType_t), NULL, 3, NULL);
    vTaskStartScheduler();
    board_restart();
    return 0;
}
