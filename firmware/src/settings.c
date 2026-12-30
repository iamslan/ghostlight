#include "settings.h"
#include <string.h>
#include "flash.h"
#include "hal.h"

#define MAGIC 0x31434847u           /* "GHC1" */
settings_t settings;
typedef char size_check[sizeof(settings_t) == 512 ? 1 : -1];
static uint8_t sector[FLASH_SECTOR];

static const settings_t *copy(int i) { return (const settings_t *)flash_ptr(FLASH_SETTINGS + i * FLASH_SECTOR); }
static bool good(const settings_t *s) { return s->magic == MAGIC && s->crc == crc32(s, sizeof *s - 4); }

bool settings_save(void)
{
    bool ok = true;
    settings.magic = MAGIC;
    settings.seq++;
    settings.crc = crc32(&settings, sizeof settings - 4);
    /* One after the other, so a power cut always leaves one good copy; both, so a
     * forgotten password is really gone. */
    int first = good(copy(0)) && (!good(copy(1)) || copy(0)->seq >= copy(1)->seq) ? 1 : 0;
    for (int k = 0; k < 2; k++) {
        memset(sector, 0xFF, sizeof sector);
        memcpy(sector, &settings, sizeof settings);
        ok = flash_write_sector(FLASH_SETTINGS + (first ^ k) * FLASH_SECTOR, sector) && ok;
    }
    memset(sector, 0, sizeof sector);
    return ok;
}

void settings_load(void)
{
    const settings_t *a = copy(0), *b = copy(1);
    const settings_t *s = good(a) && (!good(b) || a->seq >= b->seq) ? a : good(b) ? b : 0;
    if (s) { settings = *s; settings.ssid[32] = settings.pass[64] = 0; return; }
    memset(&settings, 0, sizeof settings);
    settings.volume = 50;
    for (unsigned i = 0; i < sizeof settings.update_key; i += 4) {
        uint32_t r;
        if (hal_trng_get_generated_random_number(&r) != HAL_TRNG_STATUS_OK) return;   /* no key: updates stay off */
        memcpy(settings.update_key + i, &r, 4);
    }
    settings_save();
}
