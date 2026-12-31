/* Renders the Ghost's four tunes to WAV files and checks them: length, loudness, no clicks, silent at the end. */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "chirp.h"
int main(int argc, char **argv)
{
    static const char *const name[] = { "boot", "ready", "setup", "lost" };
    static int16_t echo[CHIRP_ECHO], s[CHIRP_RATE * 4];
    int bad = 0;
    for (int k = 0; k < 4; k++) {
        uint32_t n = 0, r, want = chirp_length(k); int peak = 0, clipped = 0, last = 0; double sum = 0;
        chirp_begin(k, echo);
        while ((r = chirp_fill(s + n, 16)) && n < CHIRP_RATE * 3) n += r;
        for (uint32_t i = 0; i < n; i++) { int a = abs(s[i]); if (a > peak) peak = a; clipped += a >= 32767; sum += (double)a * a; if (i + 160 > n && a > last) last = a; }
        int ok = n == want && n < CHIRP_RATE * 25 / 10 && peak > 20000 && clipped < (int)n / 100 && last < 400;
        printf("%s %-5s %.2f s, peak %d, clipped %d, average %.0f, end %d\n", ok ? "PASS" : "FAIL", name[k], n / (double)CHIRP_RATE, peak, clipped, sqrt(sum / n), last);
        bad |= !ok;
        if (argc > 1) {
            char f[300]; uint32_t v, rate = CHIRP_RATE, bytes = n * 2;
            uint8_t h[44] = "RIFF\0\0\0\0WAVEfmt \20\0\0\0\1\0\1\0\0\0\0\0\0\0\0\0\2\0\20\0data";
            v = bytes + 36; memcpy(h + 4, &v, 4); memcpy(h + 24, &rate, 4); v = rate * 2; memcpy(h + 28, &v, 4); memcpy(h + 40, &bytes, 4);
            snprintf(f, sizeof f, "%s/%s.wav", argv[1], name[k]);
            FILE *o = fopen(f, "wb"); if (!o) return 2;
            fwrite(h, 1, 44, o); fwrite(s, 2, n, o); fclose(o);
        }
    }
    chirp_begin(9, echo); bad |= chirp_fill(s, 16) != 0;
    return bad;
}
