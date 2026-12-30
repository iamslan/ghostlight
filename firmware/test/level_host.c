/* usage: level_host FILE  ->  one "byte position, level" line per 256 bytes, as the Ghost would show them */
#include <stdio.h>
#include "../src/level.h"
int main(int c, char **v)
{
    FILE *f = fopen(v[1], "rb"); unsigned char b[512]; size_t n; unsigned t = 0; (void)c;
    level_reset();
    while ((n = fread(b, 1, 512, f))) { level_feed(b, (unsigned)n); for (size_t i = 0; i < n; i += 256) { t += 256; level_sent(t); printf("%u %u\n", t, level_now()); } }
    for (int i = 0; i < 9; i++) { t += 256; level_sent(t); printf("%u %u\n", t, level_now()); }
    return 0;
}
