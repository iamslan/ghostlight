/* The slide-switch gesture, on a pretend flash. */
#include <stdio.h>
#include <string.h>
#include "boots.h"
#include "flash.h"
static uint8_t chip[FLASH_SECTOR]; static int writes, bad;
const uint8_t *host_ptr(uint32_t a) { return chip + (a - FLASH_SPARE); }
bool flash_write_sector(uint32_t a, const uint8_t *d) { if (a != FLASH_SPARE) { bad = 1; return false; } writes++; memcpy(chip, d, sizeof chip); return true; }
static void is(const char *what, bool ok) { printf("%s boots: %s\n", ok ? "PASS" : "FAIL", what); if (!ok) bad = 1; }
int main(void)
{
    memset(chip, 0xFF, sizeof chip);
    bool a = boots_count(), b = boots_count(), c = boots_count();
    is("the third quick start asks for setup", !a && !b && c);
    is("and the count starts over", !boots_count());
    boots_calm(); is("a calm start leaves the sector blank", chip[0] == 0xFF && chip[11] == 0xFF);
    int w = writes; boots_calm(); is("nothing is written twice", writes == w);
    boots_count(); boots_count(); boots_calm();
    is("a calm start breaks the row", !boots_count() && !boots_count());
    chip[9] ^= 1; is("a damaged count is nothing", !boots_count() && !boots_count() && boots_count());
    memset(chip, 0, sizeof chip); is("a strange sector is nothing", !boots_count());
    return bad;
}
