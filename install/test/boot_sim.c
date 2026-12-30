/* MediaTek's real bootloader update code (from the SDK, not included here), running on a file instead of a flash chip.
 * usage: boot_sim FLASH.bin [stop after N flash operations]     exit: 0 = nothing to do, 10 = updated, 11 = refused, 42 = power cut */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "hal_flash.h"
#include "hal_sha.h"
#include "hal_wdt.h"
#include "fota_internal.h"
#include "fota_config.h"
static uint8_t f[0x400000]; static char *name; static long budget = -1;
static void save(void) { FILE *o = fopen(name, "wb"); fwrite(f, 1, sizeof f, o); fclose(o); }
static void bad(const char *w, unsigned a) { printf("VIOLATION %s at %x\n", w, a); exit(3); }
static void spend(void) { if (budget >= 0 && budget-- == 0) { save(); exit(42); } }
hal_flash_status_t hal_flash_init(void) { return HAL_FLASH_STATUS_OK; }
hal_flash_status_t hal_flash_read(uint32_t a, uint8_t *b, uint32_t n) { if (a + n > sizeof f) bad("read", a); memcpy(b, f + a, n); return HAL_FLASH_STATUS_OK; }
hal_flash_status_t hal_flash_erase(uint32_t a, hal_flash_block_t b) { if (b != HAL_FLASH_BLOCK_4K || a % 4096 || a >= sizeof f || a < 0x10000) bad("erase", a); spend(); memset(f + a, 0xFF, 4096); return HAL_FLASH_STATUS_OK; }
hal_flash_status_t hal_flash_write(uint32_t a, const uint8_t *b, uint32_t n) { if (a + n > sizeof f || a < 0x10000) bad("write", a); spend(); while (n--) f[a++] &= *b++; return HAL_FLASH_STATUS_OK; }
hal_wdt_status_t hal_wdt_feed(uint32_t m) { (void)m; return HAL_WDT_STATUS_OK; }
void fota_port_isr_disable(void) { } void fota_port_isr_enable(void) { }
int hw_uart_printf(const char *s, ...) { (void)s; return 0; }
/* SHA-1 */
static uint32_t H[5]; static uint64_t total; static uint8_t blk[64];
#define ROL(x, n) ((x) << (n) | (x) >> (32 - (n)))
static void one(void) { uint32_t w[80], a = H[0], b = H[1], c = H[2], d = H[3], e = H[4], t; int i;
    for (i = 0; i < 16; i++) w[i] = blk[4*i] << 24 | blk[4*i+1] << 16 | blk[4*i+2] << 8 | blk[4*i+3];
    for (; i < 80; i++) w[i] = ROL(w[i-3] ^ w[i-8] ^ w[i-14] ^ w[i-16], 1);
    for (i = 0; i < 80; i++) { t = ROL(a, 5) + e + w[i] + (i < 20 ? ((b & c) | (~b & d)) + 0x5A827999 : i < 40 ? (b ^ c ^ d) + 0x6ED9EBA1 : i < 60 ? ((b & c) | (b & d) | (c & d)) + 0x8F1BBCDC : (b ^ c ^ d) + 0xCA62C1D6); e = d; d = c; c = ROL(b, 30); b = a; a = t; }
    H[0] += a; H[1] += b; H[2] += c; H[3] += d; H[4] += e; }
hal_sha_status_t hal_sha1_init(hal_sha1_context_t *c) { static const uint32_t s[5] = { 0x67452301, 0xEFCDAB89, 0x98BADCFE, 0x10325476, 0xC3D2E1F0 }; (void)c; memcpy(H, s, 20); total = 0; return HAL_SHA_STATUS_OK; }
hal_sha_status_t hal_sha1_append(hal_sha1_context_t *c, uint8_t *p, uint32_t n) { (void)c; while (n--) { blk[total++ % 64] = *p++; if (total % 64 == 0) one(); } return HAL_SHA_STATUS_OK; }
hal_sha_status_t hal_sha1_end(hal_sha1_context_t *c, uint8_t *o) { uint64_t bits = total * 8; uint8_t x = 0x80; int i; hal_sha1_append(c, &x, 1); x = 0; while (total % 64 != 56) hal_sha1_append(c, &x, 1);
    for (i = 7; i >= 0; i--) { x = (uint8_t)(bits >> (8 * i)); hal_sha1_append(c, &x, 1); } for (i = 0; i < 20; i++) o[i] = (uint8_t)(H[i / 4] >> (24 - 8 * (i % 4))); return HAL_SHA_STATUS_OK; }
int main(int n, char **v)
{
    static uint8_t buffer[4096]; FILE *i = fopen(name = v[1], "rb"); int r = 0;
    if (!i || fread(f, 1, sizeof f, i) != sizeof f) return 2; fclose(i); if (n > 2) budget = atol(v[2]);
    fota_init(&fota_flash_default_config);                                      /* from here on: process_fota() of the bootloader */
    if (fota_is_empty(FOTA_PARITION_TMP) == FOTA_STATUS_IS_FULL) { fota_seek(FOTA_PARITION_TMP, 0); fota_seek(FOTA_PARITION_CM4, 0); r = fota_copy(FOTA_PARITION_CM4, FOTA_PARITION_TMP, buffer, sizeof buffer) == FOTA_STATUS_OK ? 10 : 11; }
    save(); return r;
}
