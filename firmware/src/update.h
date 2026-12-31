/* Firmware updates over Wi-Fi, TCP port 4647.
 *
 *  Ghost: "GHOST1 <version> <CRC of the running code> <32 hex digits: a fresh random number>\n"
 *  PC:    "GHUP" length(4) SHA-256(32) HMAC-SHA256(32)      little endian, 72 bytes
 *         the HMAC uses the Ghost's update key, over "ghost-update-1", the random number, length and SHA-256
 *  Ghost: "OK\n" or "ERR reason\n"
 *  PC:    the code
 *  Ghost: "DONE\n" or "ERR reason\n", then restarts; the loader installs it
 *
 * For an owner who lost the key: after six quick starts by hand, and for 15 minutes, "GHNK" (72 bytes, the rest zero)
 * gets "KEY <32 hex digits>\n", a new one. The PC stores it and answers "KEPT"; only then does the Ghost change to it: "DONE\n".
 *
 * Nothing is written before the sender has proved it holds the key, and the update
 * only counts once all of it has arrived intact. */
#pragma once
#include <stdbool.h>
#define UPDATE_PORT 4647
void update_serve(const char *version);       /* never returns */
bool update_session(int socket, const char *version);
extern volatile bool update_running;
void update_key_offer(void);                  /* somebody holds this Ghost in their hands and wants a new key */
bool update_key_open(void);
#define NEW_KEY_PASSWORD "ghostlight-new-key" /* of GHOSTLIGHT-SETUP, during those minutes only */
