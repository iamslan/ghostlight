#include "update.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "flash.h"
#include "settings.h"
#include "sha256.h"
#include "lights.h"
#ifdef HOST_TEST
#include "host.h"
#else
#include "FreeRTOS.h"
#include "task.h"
#include "hal.h"
#include "lwip/sockets.h"
#include "ghost.h"
static bool random_word(uint32_t *r) { return hal_trng_get_generated_random_number(r) == HAL_TRNG_STATUS_OK; }
static uint32_t now_ms(void) { return xTaskGetTickCount() * portTICK_PERIOD_MS; }
#endif

#define CODE_MAX (FLASH_SLOT - 512)
volatile bool update_running;
static uint8_t *first, *page;                    /* one sector each, only while updating */
static uint32_t started;

static bool get(int s, uint8_t *p, uint32_t n)
{
    while (n) {
        int k = lwip_recv(s, (void *)p, n, 0);
        if (k <= 0 || now_ms() - started > 180000) return false;
        p += k; n -= (uint32_t)k;
    }
    return true;
}
static void say(int s, const char *t) { lwip_send(s, t, strlen(t), 0); }
static bool fail(int s, const char *why)
{
    char t[64];
    snprintf(t, sizeof t, "ERR %s\n", why);
    say(s, t);
    printf("Wi-Fi update refused: %s\n", why);
    return false;
}
static uint32_t le(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

/* New Wi-Fi details from the owner: "GHWF", name[33] + password[65] encrypted, HMAC.
 * Both the encryption and the HMAC use the update key and this connection's random number. */
static bool new_wifi(int s, const uint8_t *nonce, const uint8_t *start)
{
    uint8_t b[134], mac[32], diff = 0, any = 0;
    hmac_t m;
    memcpy(b, start, 72);
    if (!get(s, b + 72, sizeof b - 72)) return false;
    for (int i = 0; i < 16; i++) any |= settings.update_key[i];
    if (!any) return fail(s, "this Ghost has no update key");
    hmac_start(&m, settings.update_key, 16);
    hmac_add(&m, "ghost-wifi-1", 12);
    hmac_add(&m, nonce, 16);
    hmac_add(&m, b + 4, 98);
    hmac_end(&m, mac);
    for (int i = 0; i < 32; i++) diff |= mac[i] ^ b[102 + i];
    if (diff) return fail(s, "wrong key");
    for (uint8_t i = 0; i < 98; i++) {
        if (i % 32 == 0) {
            uint8_t block = i / 32;
            hmac_start(&m, settings.update_key, 16);
            hmac_add(&m, "ghost-wifi-x", 12);
            hmac_add(&m, nonce, 16);
            hmac_add(&m, &block, 1);
            hmac_end(&m, mac);
        }
        b[4 + i] ^= mac[i % 32];
    }
    const char *ssid = (const char *)b + 4, *pass = (const char *)b + 37;
    if (!ssid[0] || ssid[32] || pass[64]) return fail(s, "not a Wi-Fi name and password");
    memcpy(settings.ssid, ssid, sizeof settings.ssid);
    memcpy(settings.pass, pass, sizeof settings.pass);
    memset(b, 0, sizeof b);
    if (!settings_save()) return fail(s, "flash error");
    say(s, "DONE\n");
    printf("New Wi-Fi details received. Restarting to use them.\n");
    return true;
}

static volatile bool offered;
static uint32_t offered_at;
void update_key_offer(void) { offered_at = now_ms(); offered = true; }
bool update_key_open(void) { if (offered && now_ms() - offered_at > 15 * 60000u) offered = false; return offered; }
static bool new_key(int s)
{
    uint8_t key[16], kept[4];
    char t[40] = "KEY ";
    if (!update_key_open()) return fail(s, "not offering a new key");
    for (int i = 0; i < 4; i++) {
        uint32_t r;
        if (!random_word(&r)) return fail(s, "no random numbers");
        memcpy(key + 4 * i, &r, 4);
    }
    for (int i = 0; i < 16; i++) snprintf(t + 4 + 2 * i, 3, "%02x", key[i]);
    strcat(t, "\n");
    say(s, t);
    if (!get(s, kept, 4) || memcmp(kept, "KEPT", 4)) return false;       /* nobody stored it: the old one stays */
    memcpy(settings.update_key, key, 16);
    if (!settings_save()) return fail(s, "flash error");
    offered = false;                                                    /* once */
    say(s, "DONE\n");
    printf("This Ghost has a new key.\n");
    return false;                                                       /* no restart needed */
}

static bool receive(int s, const char *version)
{
    uint8_t nonce[16], h[72], mac[32], sum[32], diff = 0, any = 0;
    char hello[96];
    uint32_t len, got, at, crc = 0xFFFFFFFFu;
    hmac_t m;
    sha256_t sha;

    started = now_ms();
    for (int i = 0; i < 4; i++) {
        uint32_t r;
        if (!random_word(&r)) return fail(s, "no random numbers");
        memcpy(nonce + 4 * i, &r, 4);
    }
    at = (uint32_t)snprintf(hello, sizeof hello, "GHOST2 %s %08x ", version, (unsigned)le(flash_ptr(FLASH_APP) + 8));
    for (int i = 0; i < 16; i++) at += (uint32_t)snprintf(hello + at, sizeof hello - at, "%02x", nonce[i]);
    strcat(hello, "\n");
    say(s, hello);

    if (!get(s, h, sizeof h)) return false;                              /* only looking */
    if (!memcmp(h, "GHWF", 4)) return new_wifi(s, nonce, h);
    if (!memcmp(h, "GHNK", 4)) return new_key(s);
    if (memcmp(h, "GHUP", 4)) return false;
    for (int i = 0; i < 16; i++) any |= settings.update_key[i];
    if (!any) return fail(s, "this Ghost has no update key");
    hmac_start(&m, settings.update_key, 16);
    hmac_add(&m, "ghost-update-1", 14);
    hmac_add(&m, nonce, 16);
    hmac_add(&m, h + 4, 36);
    hmac_end(&m, mac);
    for (int i = 0; i < 32; i++) diff |= mac[i] ^ h[40 + i];
    if (diff) return fail(s, "wrong key");
    len = le(h + 4);
    if (len < 16 || len > CODE_MAX || len % 16) return fail(s, "wrong size");

    update_running = true;
    lights_show = SHOW_UPDATING;
    printf("Receiving a Wi-Fi update, %u bytes...\n", (unsigned)len);
    first = malloc(FLASH_SECTOR);
    page = malloc(FLASH_SECTOR);
    if (!first || !page) return fail(s, "not enough memory, stop the sound and try again");
    memset(page, 0xFF, FLASH_SECTOR);
    if (memcmp(flash_ptr(FLASH_STAGE), page, 16) && !flash_write_sector(FLASH_STAGE, page)) return fail(s, "flash error");
    say(s, "OK\n");

    sha256_start(&sha);
    for (got = 0, at = 0; got < len; at += FLASH_SECTOR) {
        uint8_t *to = at ? page : first;
        uint32_t skip = at ? 0 : 512, n = FLASH_SECTOR - skip;
        if (n > len - got) n = len - got;
        memset(to, 0xFF, FLASH_SECTOR);
        if (!get(s, to + skip, n)) return fail(s, "the connection stopped");
        sha256_add(&sha, to + skip, n);
        for (uint32_t i = 0; i < n; i++) { crc ^= to[skip + i]; for (int k = 0; k < 8; k++) crc = crc >> 1 ^ (crc & 1 ? 0xEDB88320u : 0); }
        got += n;
        if (at && !flash_write_sector(FLASH_STAGE + at, page)) return fail(s, "flash error");
        /* The CPU stands still while the flash is written. So the sender waits for this
         * before the next block: data pouring in meanwhile can hang the Wi-Fi core. */
        if (got < len) say(s, "+\n");
    }
    sha256_end(&sha, sum);
    if (memcmp(sum, h + 8, 32)) return fail(s, "it arrived damaged");
    crc = ~crc;
    memcpy(first, "GHS1", 4);
    memcpy(first + 4, &len, 4);
    memcpy(first + 8, &crc, 4);
    crc = crc32(first, 12);
    memcpy(first + 12, &crc, 4);
    if (!flash_write_sector(FLASH_STAGE, first)) return fail(s, "flash error");   /* last: now it counts */
    say(s, "DONE\n");
    printf("Update received. Restarting to install it.\n");
    return true;
}

bool update_session(int s, const char *version)
{
    bool ok = receive(s, version);
    free(first); free(page);
    first = page = NULL;
    update_running = false;
    if (!ok) lights_show = SHOW_NOTHING;
    return ok;
}

#ifndef HOST_TEST
void update_serve(const char *version)
{
    struct sockaddr_in a;
    struct timeval patience = { 10, 0 };
    int ls = lwip_socket(AF_INET, SOCK_STREAM, 0);
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET;
    a.sin_port = lwip_htons(UPDATE_PORT);
    if (ls < 0 || lwip_bind(ls, (struct sockaddr *)&a, sizeof a) < 0 || lwip_listen(ls, 1) < 0) {
        printf("Updates over Wi-Fi could not start.\n");
        vTaskDelete(NULL);
    }
    for (;;) {
        int s = lwip_accept(ls, NULL, NULL);
        if (s < 0) { vTaskDelay(1000); continue; }
        lwip_setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &patience, sizeof patience);
        bool ok = update_session(s, version);
        lwip_shutdown(s, SHUT_RDWR);
        vTaskDelay(ok ? 500 : 50);
        lwip_close(s);
        if (ok) wifi_restart();
    }
}
#endif
