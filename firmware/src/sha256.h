#pragma once
#include <stdint.h>
typedef struct { uint32_t h[8]; uint64_t n; uint8_t b[64]; } sha256_t;
void sha256_start(sha256_t *s);
void sha256_add(sha256_t *s, const void *p, uint32_t n);
void sha256_end(sha256_t *s, uint8_t out[32]);
typedef struct { sha256_t in; uint8_t pad[64]; } hmac_t;
void hmac_start(hmac_t *m, const uint8_t *key, uint32_t n);      /* key: up to 64 bytes */
void hmac_add(hmac_t *m, const void *p, uint32_t n);
void hmac_end(hmac_t *m, uint8_t out[32]);
