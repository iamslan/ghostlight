#include "level.h"
#include <string.h>

#define CHIP_BUFFER 2048u
#define QUEUE 128u                               /* 40 frames a second and more: plenty for 2 KB */
static struct { uint32_t at; uint8_t db; } q[QUEUE];
static volatile uint32_t head, tail;
static volatile uint8_t now;
static uint32_t fed, skip, wav_n, frames;
static uint64_t wav_sum;
static uint8_t h[48], top;
static unsigned have;
static int wav;                                  /* 0 = no, 1 = reading its header, 2 = samples */

void level_reset(void) { head = tail = fed = skip = have = wav_n = frames = 0; wav_sum = 0; wav = 0; now = 0; top = 0; }

static void push(uint32_t at, int db)            /* db: 0-255 in 1.5 dB steps, any zero point */
{
    if (head - tail >= QUEUE) tail++;
    q[head % QUEUE].at = at;
    q[head % QUEUE].db = (uint8_t)(db < 0 ? 0 : db > 255 ? 255 : db);
    head++;
}

static uint32_t bits(unsigned at, unsigned n)
{
    uint32_t v = 0;
    while (n--) { v = v << 1 | (h[at >> 3] >> (7 - (at & 7)) & 1); at++; }
    return v;
}

/* h holds the start of a frame. Returns the frame's length, 0 = not a frame. */
static uint32_t frame(uint32_t at)
{
    static const uint16_t rate[3] = { 44100, 48000, 32000 };
    static const uint16_t kb1[15] = { 0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320 };
    static const uint8_t kb2[15] = { 0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160 };
    unsigned ver = h[1] >> 3 & 3, br = h[2] >> 4, sr = h[2] >> 2 & 3, mono = h[3] >> 6 == 3, v1 = ver == 3;
    if (h[0] != 0xFF || (h[1] & 0xE0) != 0xE0 || ver == 1 || (h[1] >> 1 & 3) != 1 || !br || br == 15 || sr == 3) return 0;
    uint32_t hz = rate[sr] >> (v1 ? 0 : ver == 2 ? 1 : 2);
    uint32_t len = (v1 ? 144000u * kb1[br] : 72000u * kb2[br]) / hz + (h[2] >> 1 & 1);
    unsigned p = 32 + (h[1] & 1 ? 0 : 16), ch = mono ? 1 : 2, gr = v1 ? 2 : 1;
    p += v1 ? 9 + (mono ? 5 : 3) + 4 * ch : 8 + (mono ? 1 : 2);
    for (unsigned g = 0; g < gr; g++) {
        int best = 0;
        for (unsigned c = 0; c < ch; c++, p += v1 ? 59 : 63) {
            int gain = bits(p, 12) ? (int)bits(p + 21, 8) : 0;
            if (gain > best) best = gain;
        }
        push(at + g * len / 2, best);
    }
    return len;
}

/* 1.5 dB steps of a mean square, by halving: log2 in quarters */
static int steps(uint64_t v)
{
    int e = 0;
    if (!v) return 0;
    while (v > 15) { v >>= 1; e++; }
    return 2 * e + (v >= 11 ? 7 : v >= 8 ? 6 : v >= 6 ? 5 : v >= 4 ? 4 : v >= 2 ? 2 : 0);
}

void level_feed(const uint8_t *d, uint32_t n)
{
    if (!fed && n > 12 && !memcmp(d, "RIFF", 4)) wav = 1;
    if (wav) {
        for (uint32_t i = 0; i + 1 < n; i += 2) {
            uint32_t at = fed + i;
            if (at < 44) continue;
            int16_t s = (int16_t)(d[i] | d[i + 1] << 8);
            wav_sum += (uint64_t)((int32_t)s * s);
            if (++wav_n == 512) { push(at, steps(wav_sum / 512)); wav_n = 0; wav_sum = 0; }
        }
        fed += n;
        return;
    }
    while (n) {
        if (skip) { uint32_t k = skip < n ? skip : n; skip -= k; d += k; n -= k; fed += k; continue; }
        h[have++] = *d++; n--; fed++;
        if (have < sizeof h) continue;
        uint32_t len = frame(fed - have);
        if (len > sizeof h) { skip = len - sizeof h; have = 0; }
        else { memmove(h, h + 1, sizeof h - 1); have--; }          /* tags and junk: look one byte further */
    }
}

void level_sent(uint32_t bytes)
{
    while (tail != head && q[tail % QUEUE].at + CHIP_BUFFER <= bytes) {
        unsigned db = q[tail % QUEUE].db;
        tail++;
        if (db > top) top = (uint8_t)(top && db > top + 2u ? top + 2u : db);     /* one odd frame must not set the scale */
        else if (++frames % 32 == 0 && top > 24) top--;            /* follow quieter passages, slowly */
        now = db >= top ? 255 : db + 18 <= top ? 0 : (uint8_t)((18 - (top - db)) * 255 / 18);      /* the upper 27 dB */
    }
}
unsigned level_now(void) { return now; }
