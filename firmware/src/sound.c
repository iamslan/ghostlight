/* Wiring, read from the original firmware: GPIO27 select, GPIO32 clock, GPIO31 data to
 * the chip, GPIO30 data from it, GPIO34 "ready". Select low = commands, high = sound data.
 * The chip sends sound to the amplifier over I2S, switched on by its registers C017/C040. */
#include "sound.h"
#include <stdio.h>
#include <string.h>
#include "FreeRTOS.h"
#include "task.h"
#include "semphr.h"
#include "hal.h"
#include "chirp.h"
#include "level.h"
#include "settings.h"

enum { MODE, STATUS, BASS, CLOCKF, DECODE_TIME, AUDATA, WRAM, WRAMADDR, HDAT0, HDAT1, AIADDR, VOL, AICTRL0, AICTRL1, AICTRL2, AICTRL3 };
#define M_NEW 0x0C00u       /* the only two mode bits the original sets: new-style data, shared select */
#define CS   HAL_GPIO_27
#define CLK  HAL_GPIO_32
#define DOUT HAL_GPIO_31
#define DIN  HAL_GPIO_30
#define RDY  HAL_GPIO_34
static bool present;
static SemaphoreHandle_t bus;                   /* one user at a time: a register access or one block of sound */

static inline void pin(hal_gpio_pin_t p, bool v) { hal_gpio_set_output(p, v ? HAL_GPIO_DATA_HIGH : HAL_GPIO_DATA_LOW); }
static inline bool level(hal_gpio_pin_t p) { hal_gpio_data_t v = HAL_GPIO_DATA_LOW; hal_gpio_get_input(p, &v); return v == HAL_GPIO_DATA_HIGH; }

static bool ready(unsigned ms)
{
    for (unsigned i = 0; i < 2000; i++) if (level(RDY)) return true;
    while (ms--) { vTaskDelay(1); if (level(RDY)) return true; }
    return false;
}
static uint32_t shift(uint32_t v, int bits)
{
    uint32_t r = 0;
    while (bits--) {
        pin(CLK, 0);
        pin(DOUT, v >> bits & 1);
        r = r << 1 | level(DIN);
        pin(CLK, 1);
    }
    pin(CLK, 0);
    return r;
}
/* Sound data goes through the pin registers directly: the SDK's calls are too slow for WAV.
 * The chip needs the clock high and low for at least 55 ns each at 3 x 12.288 MHz. */
#define DATA_SET   (*(volatile uint32_t *)0x8300B064)       /* GPIO0-31, write 1 to change */
#define DATA_CLEAR (*(volatile uint32_t *)0x8300B068)
#define CLK_SET    (*(volatile uint32_t *)0x8300B074)       /* GPIO32-63 */
#define CLK_CLEAR  (*(volatile uint32_t *)0x8300B078)
static inline void pause_ns80(void) { __asm volatile ("nop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop\nnop"); }
static void send_bytes(const uint8_t *d, uint32_t n)
{
    for (; n--; d++)
        for (uint32_t m = 0x80; m; m >>= 1) {
            CLK_CLEAR = 1;
            if (*d & m) DATA_SET = 1u << 31; else DATA_CLEAR = 1u << 31;
            pause_ns80();
            CLK_SET = 1;
            pause_ns80();
        }
    CLK_CLEAR = 1;
}

static void set(unsigned reg, unsigned v) { xSemaphoreTake(bus, portMAX_DELAY); ready(100); pin(CS, 0); shift(0x02000000u | reg << 16 | v, 32); pin(CS, 1); ready(100); xSemaphoreGive(bus); }
static unsigned get(unsigned reg) { xSemaphoreTake(bus, portMAX_DELAY); ready(100); pin(CS, 0); unsigned v = shift(0x03000000u | reg << 16, 32) & 0xFFFF; pin(CS, 1); xSemaphoreGive(bus); return v; }

static void start(void)
{
    set(MODE, M_NEW | 4);                       /* software reset */
    vTaskDelay(5);
    ready(100);
    set(MODE, M_NEW);
    set(CLOCKF, 0x6000);                        /* 3 x 12.288 MHz: enough for any MP3 */
    vTaskDelay(2);
    set(WRAMADDR, 0xC017); set(WRAM, 0x00F0);   /* I2S pins are outputs */
    set(WRAMADDR, 0xC040); set(WRAM, 0x000C);   /* I2S on, 48 kHz */
    sound_volume(settings.volume);
}

bool sound_init(void)
{
    static const struct { hal_gpio_pin_t p; uint8_t mode, out; } io[] = {
        { CS, HAL_GPIO_27_GPIO27, 1 }, { CLK, HAL_GPIO_32_GPIO32, 1 }, { DOUT, HAL_GPIO_31_GPIO31, 1 },
        { DIN, HAL_GPIO_30_GPIO30, 0 }, { RDY, HAL_GPIO_34_GPIO34, 0 } };
    if (present) return true;
    if (!bus) bus = xSemaphoreCreateMutex();
    for (unsigned i = 0; i < sizeof io / sizeof *io; i++) {
        hal_gpio_init(io[i].p);
        if (io[i].out) pin(io[i].p, io[i].p == CS);
        hal_gpio_set_direction(io[i].p, io[i].out ? HAL_GPIO_DIRECTION_OUTPUT : HAL_GPIO_DIRECTION_INPUT);
        hal_pinmux_set_function(io[i].p, io[i].mode);
    }
    start();
    set(AICTRL0, 0x5A3C);                       /* a spare register: does it remember? */
    present = get(AICTRL0) == 0x5A3C;
    set(AICTRL0, 0);
    return present;
}

void sound_volume(unsigned percent)
{
    unsigned att = percent >= 100 ? 0 : percent == 0 ? 0xFE : (100 - percent) * 80 / 100;   /* half-decibel steps */
    set(VOL, att << 8 | att);
}

static uint32_t sent;
void sound_begin(void) { sent = 0; level_reset(); }
uint32_t sound_sent(void) { return sent; }

static void feed(const uint8_t *d, uint32_t n)
{
    while (n) {
        uint32_t k = n < 32 ? n : 32;
        xSemaphoreTake(bus, portMAX_DELAY);
        bool ok = ready(500);
        if (ok) send_bytes(d, k);
        xSemaphoreGive(bus);
        if (!ok) return;
        d += k; n -= k;
        level_sent(sent += k);
    }
}
void sound_play(const uint8_t *d, uint32_t n) { level_feed(d, n); feed(d, n); }

void sound_finish(void)
{
    uint8_t fill[32];
    set(WRAMADDR, 0x1E06);                      /* the byte this chip wants after a file */
    memset(fill, get(WRAM) & 0xFF, sizeof fill);
    for (int i = 0; i < 65; i++) feed(fill, 32);
    set(MODE, M_NEW | 8);                       /* cancel */
    for (int i = 0; i < 64 && get(MODE) & 8; i++) feed(fill, 32);
    if (get(MODE) & 8) start();
}

static void wav_header(uint32_t rate, uint32_t samples)
{
    uint32_t v, bytes = samples * 2;
    uint8_t h[44] = "RIFF\0\0\0\0WAVEfmt \20\0\0\0\1\0\1\0\0\0\0\0\0\0\0\0\2\0\20\0data";
    v = bytes + 36; memcpy(h + 4, &v, 4); memcpy(h + 24, &rate, 4); v = rate * 2; memcpy(h + 28, &v, 4); memcpy(h + 40, &bytes, 4);
    sound_begin();
    sound_play(h, 44);
}

void sound_chirp(int which)
{
    int16_t s[16], *echo = pvPortMalloc(CHIRP_ECHO * sizeof *echo);     /* without memory it plays dry */
    uint32_t n;
    sound_volume(50);                                   /* 100 startled people */
    wav_header(CHIRP_RATE, chirp_length(which));
    chirp_begin(which, echo);
    while ((n = chirp_fill(s, 16))) sound_play((uint8_t *)s, n * 2);
    sound_finish();
    vPortFree(echo);
}

void sound_beep(unsigned hz, unsigned ms)
{
    /* One period of a sine, 0-90 degrees, 16 steps */
    static const int16_t q[17] = { 0, 804, 1598, 2378, 3135, 3862, 4551, 5196, 5792, 6333, 6811, 7225, 7568, 7839, 8035, 8153, 8192 };
    uint32_t rate = 16000, n = rate * ms / 1000, ph = 0;
    int16_t s[16];
    wav_header(rate, n);
    for (uint32_t i = 0; i < n; i++) {
        uint32_t a = ph >> 26, k = a & 15, x = a & 16 ? 16 - k : k, edge = i < n - i ? i : n - i;
        int32_t y = a & 32 ? -q[x] : q[x];
        s[i % 16] = (int16_t)(edge < 160 ? y * (int32_t)edge / 160 : y);      /* 10 ms fades: no clicks */
        ph += (uint32_t)(((uint64_t)hz << 32) / rate);
        if (i % 16 == 15 || i == n - 1) sound_play((uint8_t *)s, (i % 16 + 1) * 2);
    }
    sound_finish();
}

void sound_report(void)
{
    static const char *const name[8] = { "VS1001", "VS1011", "VS1002", "VS1003", "VS1053", "VS1033", "?", "VS1103" };
    unsigned st = get(STATUS);
    printf("Audio chip: %s (status %04x, mode %04x, clock %04x, volume %04x)\n", name[st >> 4 & 7], st, get(MODE), get(CLOCKF), get(VOL));
}
