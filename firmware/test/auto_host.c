/* The Auto lights on the PC: every state looks different, and nothing jumps while idle. */
#include <stdio.h>
#include <stdlib.h>
#include "../src/auto.h"
static int bad; static void ok(const char *n, bool c) { printf("%s Auto: %s\n", c ? "PASS" : "FAIL", n); bad |= !c; }
int main(void)
{
    auto_in_t in = { 0, 0, 60, false, false, false, false }; auto_out_t o; unsigned lo = 255, hi = 0, shut = 0, jump = 0, red = 0, outer = 0, last = 0;
    for (int i = 0; i < 50 * 120; i++) {
        o = auto_frame(&in); if (!o.v[1]) shut++; else { if (last && abs((int)o.v[1] - (int)last) > 3) jump++; if (o.v[1] < lo) lo = o.v[1]; if (o.v[1] > hi) hi = o.v[1]; }
        last = o.v[1]; if (o.v[2]) red++; if (o.v[0] > outer) outer = o.v[0];
    }
    printf("     idle: eye %u to %u, shut %u of 6000 frames, outer up to %u\n", lo, hi, shut, outer);
    ok("idle: the eye breathes, smoothly", lo >= 85 && hi <= 165 && hi - lo > 50 && !jump); ok("and blinks now and then", shut > 40 && shut < 160); ok("faint outer lights, no red", outer < 50 && !red);
    in.volume = 100; o = auto_frame(&in); ok("volume change: the outer lights show it", o.v[0] == 255); in.volume = 10; o = auto_frame(&in); ok("low volume, low light", o.v[0] < 40);
    for (int i = 0; i < 100; i++) o = auto_frame(&in);
    ok("then back to idle", o.v[0] < 50);
    in.music = true; in.voice = in.body = 255; o = auto_frame(&in); ok("loud music: all three", o.v[1] == 255 && o.v[0] > 200 && o.v[2] > 200 && o.quick);
    in.voice = in.body = 0; o = auto_frame(&in); ok("a silent moment: dark", o.v[1] < 30 && !o.v[2]);
    in.music = false; in.paused = true; o = auto_frame(&in); ok("paused: dim", o.v[1] <= 80); in.paused = false;
    in.muted = true; o = auto_frame(&in); ok("muted: a small red glow", o.v[2] == 40); in.muted = false;
    for (int i = 0; i < 50 * 601; i++) o = auto_frame(&in);
    ok("ten quiet minutes: it rests", o.v[1] <= 55 && !o.v[0]);
    in.busy = true; auto_frame(&in); in.busy = false; for (int i = 0; i < 20; i++) o = auto_frame(&in);
    ok("and wakes up", o.v[1] >= 85 || !o.v[1]);
    return bad;
}
