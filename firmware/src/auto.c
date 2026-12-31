#include "auto.h"
#include <stdlib.h>
enum { OUT, EYE, DOT };
#define SECONDS(n) ((n) * 50u)

unsigned light_wave(unsigned t, unsigned period)
{
    unsigned x = t % period * 510 / period;
    if (x > 255) x = 510 - x;
    return x * x * (765 - 2 * x) / (255 * 255);
}

auto_out_t auto_frame(const auto_in_t *in)
{
    static unsigned t, quiet, level, was = 101, blink = SECONDS(5);    /* was 101: the first volume is not a change */
    static bool muted;
    auto_out_t o = { { 0, 0, 0 }, false };
    t++;
    if (level) level--;
    if (was <= 100 && was != in->volume) level = SECONDS(3) / 2;
    if (level || in->music || in->busy || muted != in->muted) quiet = 0; else if (quiet < SECONDS(600)) quiet++;
    was = in->volume; muted = in->muted;
    if (level) {
        o.v[OUT] = (uint8_t)(10 + in->volume * 245 / 100); o.v[EYE] = 120; o.quick = true;
    } else if (in->music) {
        o.v[EYE] = (uint8_t)(25 + in->voice * 230 / 255);
        o.v[OUT] = (uint8_t)(15 + in->body * 200 / 255);
        o.v[DOT] = (uint8_t)(in->voice > 200 ? (in->voice - 200) * 4 : 0);
        o.quick = true;
    } else if (in->paused) {
        o.v[EYE] = (uint8_t)(20 + light_wave(t, SECONDS(5)) * 60 / 255); o.v[OUT] = 10;
    } else if (quiet >= SECONDS(600)) {
        o.v[EYE] = (uint8_t)(30 + light_wave(t, SECONDS(8)) * 25 / 255);
    } else {
        unsigned w = light_wave(t, SECONDS(6));
        o.v[EYE] = (uint8_t)(90 + w * 70 / 255); o.v[OUT] = (uint8_t)(18 + w * 24 / 255);
        if (blink) blink--; else blink = SECONDS(6) + (unsigned)rand() % SECONDS(8);
        if (blink < 7) { o.v[EYE] = 0; o.quick = true; }                /* the eye shuts for a moment */
    }
    if (in->muted && o.v[DOT] < 40) o.v[DOT] = 40;
    return o;
}
