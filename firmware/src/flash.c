#include "flash.h"
#include <string.h>
#include "hal.h"
#include "mt7687.h"

#define R(a)     (*(volatile uint32_t *)(a))
#define B(a)     (*(volatile uint8_t *)(a))
#define SFC      0x83070000u
#define IN_RAM   __attribute__((section(".ramTEXT"), noinline))
#define FORCED   static inline __attribute__((always_inline))

/* Same command sequence as the recovery loader. While the chip is busy nothing can
 * be fetched from it, so everything below runs from RAM with interrupts off. */
FORCED uint32_t command(uint32_t op, uint32_t addr, uint32_t addr_len, const uint8_t *tx, uint32_t tx_len, uint32_t rx_len)
{
    uint32_t n = 1 + addr_len + tx_len, i, word = 0, t;
    for (i = 0; i < n; i++) {
        uint32_t b = i == 0 ? op : i <= addr_len ? (addr >> (8 * (addr_len - i))) & 0xFF : tx[i - 1 - addr_len];
        word |= b << (8 * (i & 3));
        if ((i & 3) == 3 || i == n - 1) { R(SFC + 0x800 + (i & ~3u)) = word; word = 0; }
    }
    R(SFC + 0x10) = n;
    R(SFC + 0x14) = rx_len;
    R(SFC) |= 0x08 | ((R(SFC + 4) & 1) ? 0x10 : 0);
    R(SFC) |= 0x0C;
    for (t = 0; !(R(SFC) & 2) && t < 1000000; t++) { }
    for (t = 0; (R(SFC) & 1) && t < 1000000; t++) { }
    R(SFC) &= ~0x10000014u;
    R(SFC) &= ~0x08u;
    return rx_len ? B(SFC + 0x800 + n) : 0;
}
FORCED uint32_t status(void) { return command(0x05, 0, 0, 0, 0, 1); }
FORCED void wait_ready(void) { while (status() & 1) { } }      /* the watchdog covers a dead chip */

IN_RAM static uint32_t write_sector_ram(uint32_t addr, const uint8_t *p)
{
    uint32_t i, j;
    wait_ready();
    if (status() & 0x7C) return 1;                             /* write-protected */
    command(0x06, 0, 0, 0, 0, 0);
    if ((status() & 3) != 2) return 2;
    command(0x20, addr, 3, 0, 0, 0);
    wait_ready();
    for (i = 0; i < FLASH_SECTOR; i += 128) {
        for (j = 0; j < 128 && p[i + j] == 0xFF; j++) { }
        if (j == 128) continue;
        command(0x06, 0, 0, 0, 0, 0);
        if ((status() & 3) != 2) return 3;
        command(0x02, addr + i, 3, p + i, 128, 0);
        wait_ready();
    }
    return 0;
}

bool flash_write_sector(uint32_t addr, const uint8_t *data)
{
    if (addr % FLASH_SECTOR || addr < FLASH_STAGE || addr >= FLASH_LIMIT) return false;
    if ((uint32_t)data - FLASH_XIP < 0x1000000u) return false;
    uint32_t was = __get_PRIMASK(), r;
    __disable_irq();
    hal_cache_invalidate_all_cache_lines();
    hal_cache_disable();
    r = write_sector_ram(addr, data);
    hal_cache_enable();
    __set_PRIMASK(was);
    return r == 0 && memcmp(flash_ptr(addr), data, FLASH_SECTOR) == 0;
}

uint32_t crc32(const void *p, uint32_t n)
{
    const uint8_t *b = p;
    uint32_t c = 0xFFFFFFFFu;
    while (n--) { c ^= *b++; for (int k = 0; k < 8; k++) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0); }
    return ~c;
}
