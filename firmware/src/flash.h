/* The only code in this firmware that writes the flash chip. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

#define FLASH_XIP      0x10000000u
#define FLASH_SECTOR   4096u
#define FLASH_APP      0x07D000u    /* running firmware: 512-byte header, then code */
#define FLASH_STAGE    0x170000u    /* an update waits here for the loader          */
#define FLASH_SLOT     0x0F3000u    /* size of each of the two                      */
#define FLASH_SPARE    0x263000u    /* one sector: counts quick power-ons (boots.c)  */
#define FLASH_SETTINGS 0x264000u    /* two copies, one sector each                  */
#define FLASH_LIMIT    0x266000u

/* Erase, write and verify one sector. `data` must be in RAM. Refuses anything
 * outside the update area and the settings. Interrupts are off for about 0.1 s. */
bool flash_write_sector(uint32_t addr, const uint8_t *data);
#ifdef HOST_TEST
const uint8_t *host_ptr(uint32_t addr);
#define flash_ptr host_ptr
#else
static inline const uint8_t *flash_ptr(uint32_t addr) { return (const uint8_t *)(FLASH_XIP + addr); }
#endif
uint32_t crc32(const void *p, uint32_t n);
