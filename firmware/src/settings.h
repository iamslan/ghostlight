/* Settings that survive a restart. The Wi-Fi password is stored unencrypted. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

typedef struct {
    uint32_t magic, seq;
    char     ssid[33], pass[65];
    uint8_t  update_key[16];        /* only its holder can send firmware over Wi-Fi */
    uint8_t  volume, reserved[385];
    uint32_t crc;
} settings_t;                       /* 512 bytes */

extern settings_t settings;
void settings_load(void);           /* makes an update key on the first start */
bool settings_save(void);           /* overwrites both copies                 */
