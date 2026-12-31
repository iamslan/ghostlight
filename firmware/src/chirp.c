#include "chirp.h"
#include <stdbool.h>
#include <string.h>

/* One chirp. It glides from one pitch to the other. A second sine bends it ("metal": how much,
 * "ratio": at which multiple of the pitch, in sixteenths), which is what makes it sound like a machine. */
typedef struct { uint16_t from, to, ms, rest; uint8_t warble, depth, metal, ratio, level, ring; } chirp_t;
                                                /* Hz, Hz, ms, ms of silence after; warble Hz, percent; ring: fades like a bell */
static const chirp_t boot[] = {
    {  240,  620, 420,  0, 27,  4, 150, 44,  85, 0 },      /* something inside wakes up */
    { 1350, 2350,  70, 30,  0,  0,  40, 32,  90, 0 },
    { 2350, 1650,  60, 40,  0,  0,  40, 32,  90, 0 },
    { 1850, 1950, 150, 50, 34, 14,  30, 32,  90, 0 },      /* it looks around */
    { 1175, 1175, 110,  0,  0,  0,  70, 56,  95, 0 },
    { 1760, 1760, 480,  0,  6,  1,  70, 56, 100, 1 } };    /* the Light is back */
static const chirp_t ready[] = {
    { 1200, 1900,  60, 25,  0,  0,  40, 32,  90, 0 },
    { 1500, 2500,  60, 45,  0,  0,  40, 32,  90, 0 },
    { 1568, 1568,  90,  0,  0,  0,  70, 56,  95, 0 },
    { 2093, 2093, 380,  0,  6,  1,  60, 56, 100, 1 } };
static const chirp_t setup[] = {                           /* a question, asked twice */
    {  900, 1500, 110, 40, 30,  5,  60, 32,  95, 0 },
    { 1500, 2100, 130, 170, 0,  0,  50, 32,  95, 0 },
    {  900, 1500, 110, 40, 30,  5,  60, 32,  95, 0 },
    { 1500, 2400, 260,  0, 14,  4,  50, 32, 100, 1 } };
static const chirp_t lost[] = {                            /* it droops */
    { 1250,  820, 170, 60, 20,  6,  80, 32,  95, 0 },
    {  900,  520, 200, 60, 20,  8, 110, 36,  95, 0 },
    {  620,  290, 480,  0, 11, 10, 150, 44, 100, 1 } };
static const struct { const chirp_t *c; uint8_t n; } tune[] = { { boot, 6 }, { ready, 4 }, { setup, 4 }, { lost, 3 } };
#define TAIL (CHIRP_ECHO * 4u)

static const chirp_t *now;
static uint8_t left;
static uint32_t at, tail, pitch_ph, metal_ph, warble_ph, echo_at;
static int16_t *memory;

static uint32_t samples(unsigned ms) { return ms * (CHIRP_RATE / 1000u); }
/* A sine near enough, from a whole turn of 2^32: result -32767..32767 */
static int32_t wave(uint32_t ph)
{
    int32_t x = (int32_t)ph >> 16, a = x < 0 ? -x : x;
    int32_t y = (int32_t)(((int64_t)x * (32768 - a)) >> 13);                       /* a parabola */
    a = y < 0 ? -y : y;
    y = y + ((int32_t)((((int64_t)y * a) >> 15) - y) * 7 >> 5);                     /* bent towards a sine */
    return y > 32767 ? 32767 : y < -32767 ? -32767 : y;
}
static uint32_t step(uint32_t hz16) { return (uint32_t)(((uint64_t)hz16 << 28) / CHIRP_RATE); }   /* hz16: Hz times 16 */

uint32_t chirp_length(int which)
{
    uint32_t n = TAIL;
    if (which < 0 || which >= (int)(sizeof tune / sizeof *tune)) return 0;
    for (unsigned i = 0; i < tune[which].n; i++) n += samples(tune[which].c[i].ms) + samples(tune[which].c[i].rest);
    return n;
}

void chirp_begin(int which, int16_t *echo)
{
    left = 0;
    if (which < 0 || which >= (int)(sizeof tune / sizeof *tune)) { tail = 0; return; }
    now = tune[which].c; left = tune[which].n;
    at = pitch_ph = metal_ph = warble_ph = echo_at = 0;
    tail = TAIL;
    memory = echo;
    if (echo) memset(echo, 0, CHIRP_ECHO * sizeof *echo);
}

static int32_t next(void)
{
    if (!left) return 0;
    uint32_t n = samples(now->ms);
    int32_t y = 0;
    if (at < n) {
        int32_t hz = (int32_t)now->from * 16 + (int32_t)((int64_t)((int32_t)now->to - now->from) * 16 * (int32_t)at / (int32_t)n);
        hz += (int32_t)(((int64_t)hz * now->depth / 100 * wave(warble_ph)) >> 15);
        warble_ph += step(now->warble * 16u);
        pitch_ph += step((uint32_t)hz);
        metal_ph += step((uint32_t)hz * now->ratio / 16);
        y = wave(pitch_ph + (uint32_t)(wave(metal_ph) * (int32_t)now->metal * 128));
        uint32_t to_end = n - at, edge = at < 64 ? at * 512 : 32768;                /* 4 ms in: no clicks */
        if (now->ring) { uint32_t f = (to_end << 15) / n; f = (f * f) >> 15; if (f < edge) edge = f; }
        else if (to_end < 160 && to_end * 204 < edge) edge = to_end * 204;          /* 10 ms out */
        y = (int32_t)(((int64_t)y * (int32_t)edge) >> 15) * now->level / 100;
    }
    if (++at >= n + samples(now->rest)) { at = 0; now++; left--; }
    return y;
}

uint32_t chirp_fill(int16_t *out, uint32_t n)
{
    uint32_t i = 0;
    for (; i < n && (left || tail); i++) {
        if (!left) tail--;
        int32_t y = next();
        if (memory) {
            int32_t e = memory[echo_at];
            memory[echo_at] = (int16_t)((y * 5 >> 4) + (e * 6 >> 4));               /* fits: 32767 * 5/16 / (1 - 6/16) = 16383 */
            if (++echo_at == CHIRP_ECHO) echo_at = 0;
            y = (y * 11 >> 4) + e;
        }
        out[i] = (int16_t)(y > 32767 ? 32767 : y < -32767 ? -32767 : y);
    }
    return i;
}
