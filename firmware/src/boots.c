#include "boots.h"
#include <string.h>
#include "flash.h"

#define MAGIC 0x31434247u       /* "GBC1" */
static uint8_t sector[FLASH_SECTOR];

static bool store(uint32_t n)   /* 0 = blank, as ghostflash.py's test expects this sector */
{
    uint32_t head[3] = { MAGIC, n, MAGIC ^ n };
    memset(sector, 0xFF, sizeof sector);
    if (n) memcpy(sector, head, sizeof head);
    return flash_write_sector(FLASH_SPARE, sector);
}

static uint32_t stored(void)    /* half-written by a power cut counts as nothing */
{
    uint32_t head[3];
    memcpy(head, flash_ptr(FLASH_SPARE), sizeof head);
    return head[0] == MAGIC && head[2] == (MAGIC ^ head[1]) && head[1] < BOOTS_FOR_SETUP ? head[1] : 0;
}

bool boots_count(void)
{
    uint32_t n = stored() + 1;
    bool setup = n >= BOOTS_FOR_SETUP;
    store(setup ? 0 : n);
    return setup;
}

void boots_calm(void)
{
    const uint8_t *p = flash_ptr(FLASH_SPARE);
    for (uint32_t i = 0; i < 16; i++) if (p[i] != 0xFF) { store(0); return; }
}
