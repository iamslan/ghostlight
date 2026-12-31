/* The firmware's real esphome.c on the PC. usage: esphome_host */
#include <winsock2.h>
#include <stdio.h>
#include <stdlib.h>
#include <stdbool.h>
#include "../src/lights.h"
#include "../src/player.h"
#include "../src/settings.h"
const char *const light_name[LIGHTS] = { "Outer lights", "Inner light", "Red light" };
const char *const fx_name[FX_COUNT] = { "None", "Pulse", "Blink", "Flicker", "Sound", "Auto" };
light_t lights[LIGHTS] = { { 0, 255, 0 }, { 1, 120, 0 }, { 0, 255, 0 } };
void lights_linked(void) { }
static light_t kept[LIGHTS] = { { 0, 255, 0 }, { 1, 120, 0 }, { 0, 255, 0 } };
void lights_set(unsigned i, light_t l) { lights[i] = kept[i] = l; }
void lights_return(void) { for (int i = 0; i < LIGHTS; i++) lights[i] = kept[i]; }
void player_chime(int which) { (void)which; }
settings_t settings; static player_state_t st = PLAYER_IDLE; static bool mu;
uint32_t now_ms(void) { return GetTickCount(); }
bool random_word(uint32_t *r) { *r = 0; return true; }
void wifi_restart(void) { printf("RESTART\n"); fflush(stdout); exit(42); }
bool player_play(const char *u, bool a) { printf("PLAY %d %s\n", a, u); fflush(stdout); st = a ? PLAYER_ANNOUNCING : PLAYER_PLAYING; return true; }
void player_stop(void) { st = PLAYER_IDLE; } void player_pause(bool p) { st = p ? PLAYER_PAUSED : PLAYER_PLAYING; }
void player_volume(unsigned v) { settings.volume = (uint8_t)(v > 100 ? 100 : v); mu = false; } void player_mute(bool m) { mu = m; }
bool player_muted(void) { return mu; } player_state_t player_state(void) { return st; }
void esphome_serve(void); void esphome_name(const char *, const unsigned char *); unsigned esphome_announcement(uint8_t *, uint32_t);
int main(void)
{
    static const unsigned char mac[6] = { 2, 0, 0, 0xA1, 0xB2, 0xC3 }; uint8_t p[640]; WSADATA w;
    settings.volume = 50; WSAStartup(0x202, &w); esphome_name("9.9.9", mac);
    unsigned n = esphome_announcement(p, 0x0100007F); for (unsigned i = 0; i < n; i++) printf("%02x", p[i]);
    printf("\n"); fflush(stdout); esphome_serve(); return 1;
}
