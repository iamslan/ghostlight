/* The firmware's real update.c, sha256.c on the PC, with a file as its flash. usage: update_host flash.bin port */
#include <winsock2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include "../src/flash.h"
#include "../src/settings.h"
#include "../src/update.h"
#include "../src/lights.h"
volatile show_t lights_show;
uint8_t flash[0x400000]; settings_t settings; static const char *name;
bool random_word(uint32_t *r) { unsigned v; rand_s(&v); *r = v; return true; }
uint32_t now_ms(void) { return GetTickCount(); }
const uint8_t *host_ptr(uint32_t a) { return flash + a; }
static void save(void) { FILE *f = fopen(name, "wb"); fwrite(flash, 1, sizeof flash, f); fclose(f); }
bool flash_write_sector(uint32_t a, const uint8_t *d)
{ if (a % 4096 || a < FLASH_STAGE || a >= FLASH_STAGE + FLASH_SLOT) { printf("VIOLATION %x\n", a); exit(99); } memcpy(flash + a, d, 4096); return true; }
uint32_t crc32(const void *p, uint32_t n) { const uint8_t *b = p; uint32_t c = ~0u; while (n--) { c ^= *b++; for (int k = 0; k < 8; k++) c = c >> 1 ^ (c & 1 ? 0xEDB88320u : 0); } return ~c; }
bool settings_save(void) { char n[300]; snprintf(n, sizeof n, "%s.wifi", name); FILE *f = fopen(n, "wb"); fwrite(settings.ssid, 1, 33, f); fwrite(settings.pass, 1, 65, f); fclose(f); return true; }
int main(int c, char **v)
{
    WSADATA w; struct sockaddr_in a = { 0 }; DWORD ms = 1500; name = v[1];
    FILE *f = fopen(name, "rb"); fread(flash, 1, sizeof flash, f); fclose(f);
    for (int i = 0; i < 16; i++) settings.update_key[i] = (uint8_t)(i + 1);
    if (c > 3) update_key_offer();                                      /* six quick starts */
    WSAStartup(0x202, &w); SOCKET ls = socket(AF_INET, SOCK_STREAM, 0);
    a.sin_family = AF_INET; a.sin_port = htons((u_short)atoi(v[2])); a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(ls, (struct sockaddr *)&a, sizeof a) || listen(ls, 5)) return 97;
    for (;;) { SOCKET s = accept(ls, 0, 0); setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, (char *)&ms, 4);
        bool ok = update_session((int)s, "test"); save(); shutdown(s, SD_SEND); closesocket(s); if (ok) return 42; }
}
