#include "esphome.h"
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#ifdef HOST_TEST
#include "host.h"
#else
#include "FreeRTOS.h"
#include "task.h"
#include "lwip/sockets.h"
#include "board.h"
#include "wifi.h"
static uint32_t now_ms(void) { return xTaskGetTickCount() * portTICK_PERIOD_MS; }
#endif
#include "lights.h"
#include "player.h"
#include "settings.h"

#define CLIENTS 3
enum { K_PLAYER = 1, K_LIGHT = 2, K_RESTART = 10 };
/* pause, volume, mute, play media, volume steps, stop, play, browse, announce */
#define PLAYER_FEATURES (1u | 4 | 8 | 512 | 1024 | 4096 | 16384 | 131072 | 1048576)

typedef struct { int fd; bool subscribed; uint32_t heard; unsigned n; uint8_t in[1100];
                 light_t light[LIGHTS]; uint8_t player, volume, muted; bool borrowed; } client_t;
static client_t cl[CLIENTS];
static const char *version;
static char name[20], mac_text[18];

/* ---- writing protobuf messages ---- */
static uint8_t out[640];
static unsigned at;
static void put(uint8_t b) { if (at < sizeof out) out[at++] = b; }
static void varint(uint32_t v) { while (v > 127) { put((uint8_t)(v | 128)); v >>= 7; } put((uint8_t)v); }
static void num(unsigned f, uint32_t v) { if (v) { varint(f << 3); varint(v); } }
static void fix(unsigned f, uint32_t v) { varint(f << 3 | 5); for (int i = 0; i < 4; i++) put((uint8_t)(v >> 8 * i)); }
static void flt(unsigned f, float x) { uint32_t v; memcpy(&v, &x, 4); if (v) fix(f, v); }
static void str(unsigned f, const char *s) { if (*s) { varint(f << 3 | 2); varint((uint32_t)strlen(s)); while (*s) put((uint8_t)*s++); } }

static bool send_all(int fd, const uint8_t *p, unsigned n)
{
    while (n) { int k = lwip_send(fd, p, n, 0); if (k <= 0) return false; p += k; n -= (unsigned)k; }
    return true;
}
/* Sends what has been written so far as message `type`. */
static bool reply(client_t *c, unsigned type)
{
    static uint8_t f[sizeof out + 8];
    unsigned n = at, body = at;
    if (at >= sizeof out) { at = 0; return false; }
    memcpy(f + 8, out, body);
    at = 0; put(0); varint(n); varint(type);
    unsigned h = at; at = 0;
    memmove(f + 8 - h, out, h);
    return send_all(c->fd, f + 8 - h, h + body);
}

static bool send_player(client_t *c)
{
    static const uint8_t to[] = { 0, 1, 2, 3, 4 };
    c->player = (uint8_t)player_state(); c->volume = settings.volume; c->muted = player_muted();
    fix(1, K_PLAYER); num(2, to[c->player]); flt(3, (float)c->volume / 100); num(4, c->muted);
    return reply(c, 64);
}
static bool send_light(client_t *c, unsigned i)
{
    light_t l = c->light[i] = lights[i];
    fix(1, K_LIGHT + i); num(2, l.on); flt(3, (float)l.bright / 255); num(11, 3); str(9, fx_name[l.fx]);
    return reply(c, 24);
}

static bool describe(client_t *c)
{
    static const char *const icon[LIGHTS] = { "mdi:hexagon-outline", "mdi:eye-circle", "mdi:alarm-light" };
    static const char *const id[LIGHTS] = { "outer_lights", "inner_light", "red_light" };
    for (unsigned i = 0; i < LIGHTS; i++) {
        str(1, id[i]); fix(2, K_LIGHT + i); str(3, light_name[i]); num(12, 3); str(14, icon[i]);
        for (int k = 0; k < FX_COUNT; k++) str(11, fx_name[k]);
        if (!reply(c, 15)) return false;
    }
    str(1, "speaker"); fix(2, K_PLAYER); str(3, "Speaker"); str(5, "mdi:speaker-wireless"); num(8, 1); num(11, PLAYER_FEATURES);
    for (unsigned purpose = 0; purpose < 2; purpose++) {        /* what Home Assistant converts everything into */
        unsigned size_at = at + 1;
        varint(9 << 3 | 2); put(0);
        if (purpose) { str(1, "wav"); num(2, 22050); num(3, 1); num(4, 1); num(5, 2); }     /* speech: exact light effects */
        else { str(1, "mp3"); num(2, 44100); num(3, 2); num(6, 160); }
        out[size_at] = (uint8_t)(at - size_at - 1);
    }
    if (!reply(c, 63)) return false;
    str(1, "restart"); fix(2, K_RESTART); str(3, "Restart"); num(7, 1); str(8, "restart");
    return reply(c, 61) && reply(c, 19);
}

/* ---- reading them ---- */
typedef struct { const uint8_t *p, *end; unsigned field, len; uint32_t v; const uint8_t *s; } reader_t;
static bool get_varint(reader_t *r, uint32_t *v)
{
    uint32_t x = 0;
    for (unsigned sh = 0; r->p < r->end && sh < 70; sh += 7) {
        uint8_t b = *r->p++;
        if (sh < 32) x |= (uint32_t)(b & 127) << sh;
        if (b < 128) { *v = x; return true; }
    }
    return false;
}
static bool next(reader_t *r)
{
    uint32_t t;
    if (r->p >= r->end || !get_varint(r, &t)) return false;
    r->field = t >> 3; r->len = 0; r->v = 0;
    switch (t & 7) {
    case 0: return get_varint(r, &r->v);
    case 1: r->p += 8; return r->p <= r->end;
    case 5: if (r->end - r->p < 4) return false; memcpy(&r->v, r->p, 4); r->p += 4; return true;
    case 2: if (!get_varint(r, &t) || t > (uint32_t)(r->end - r->p)) return false; r->s = r->p; r->len = t; r->p += t; return true;
    }
    return false;
}
static unsigned scaled(uint32_t bits, unsigned top)             /* float 0..1 to 0..top */
{
    float f; memcpy(&f, &bits, 4);
    return f >= 1 ? top : f > 0 ? (unsigned)(f * (float)top + 0.5f) : 0;
}

/* A "flash" command borrows the light: it is not remembered, and ends with the connection at the latest. The PC program
 * shows Claude, games and sound that way. */
static void light_command(client_t *c, reader_t r)
{
    bool borrow = false;
    uint32_t key = 0, has = 0, on = 0, bright = 0; const uint8_t *fx = NULL; unsigned fxn = 0;
    while (next(&r)) switch (r.field) {
        case 1: key = r.v; break;
        case 2: has |= r.v ? 1 : 0; break;
        case 3: on = r.v; break;
        case 4: has |= r.v ? 2 : 0; break;
        case 5: bright = r.v; break;
        case 16: borrow = r.v; break;
        case 18: has |= r.v ? 4 : 0; break;
        case 19: fx = r.s; fxn = r.len; break;
    }
    if (key < K_LIGHT || key >= K_LIGHT + LIGHTS) return;
    light_t l = lights[key - K_LIGHT];
    if (has & 1) l.on = on;
    if (has & 2) { l.bright = (uint8_t)scaled(bright, 255); if (!l.bright) { l.on = false; l.bright = 1; } }
    if (has & 4) for (uint8_t k = 0; k < FX_COUNT; k++) if (strlen(fx_name[k]) == fxn && fx && !memcmp(fx, fx_name[k], fxn)) l.fx = k;
    if (borrow) { lights[key - K_LIGHT] = l; c->borrowed = true; } else lights_set(key - K_LIGHT, l);
}

static void player_command(reader_t r)
{
    static char url[512];
    uint32_t key = 0, has = 0, cmd = 0, vol = 0, ann = 0; unsigned n = 0;
    while (next(&r)) switch (r.field) {
        case 1: key = r.v; break;
        case 2: has |= r.v ? 1 : 0; break;
        case 3: cmd = r.v; break;
        case 4: has |= r.v ? 2 : 0; break;
        case 5: vol = r.v; break;
        case 6: has |= r.v ? 4 : 0; break;
        case 7: n = r.len < sizeof url ? r.len : 0; memcpy(url, r.s, n); break;
        case 9: ann = r.v; break;
    }
    if (key != K_PLAYER) return;
    if (has & 2) player_volume(scaled(vol, 100));
    if ((has & 4) && n) { url[n] = 0; player_play(url, ann); return; }
    if (!(has & 1)) return;
    unsigned v = settings.volume;
    switch (cmd) {
    case 0: player_pause(false); break;
    case 1: player_pause(true); break;
    case 2: player_stop(); break;
    case 3: player_mute(true); break;
    case 4: player_mute(false); break;
    case 5: player_pause(player_state() == PLAYER_PLAYING); break;
    case 6: player_volume(v + 5); break;
    case 7: player_volume(v > 5 ? v - 5 : 0); break;
    }
}

static bool handle(client_t *c, unsigned type, const uint8_t *p, unsigned n)
{
    reader_t r = { p, p + n, 0, 0, 0, NULL };
    switch (type) {
    case 1:                                                     /* hello */
        num(1, 1); num(2, 14); str(3, "Ghost"); str(4, name);
        return reply(c, 2);
    case 3: return reply(c, 4);                                 /* old login: no password here */
    case 5: reply(c, 6); return false;
    case 7: return reply(c, 8);
    case 9:
        str(2, name); str(3, mac_text); str(4, version); str(6, "Ghost speaker"); str(8, "Ghostlight.Ghost speaker");
        str(9, version); str(12, "Ghostlight"); str(13, "Ghost");
        return reply(c, 10);
    case 11: return describe(c);
    case 20: {
        static bool greeted;                            /* once per start: the first app or HA to connect gets a brief hello */
        c->subscribed = true;
        if (!greeted) { greeted = true; lights_linked(); }
        for (unsigned i = 0; i < LIGHTS; i++) if (!send_light(c, i)) return false;
        return send_player(c);
    }
    case 32: light_command(c, r); return true;
    case 65: player_command(r); return true;
    case 62:
        while (next(&r)) if (r.field == 1 && r.v == K_RESTART) wifi_restart();
        return true;
    }
    return true;                                                /* anything newer is none of our business */
}

/* Takes complete frames out of c->in. false: hang up. */
static bool frames(client_t *c)
{
    for (;;) {
        uint32_t size, type;
        reader_t r = { c->in + 1, c->in + c->n, 0, 0, 0, NULL };
        if (!c->n) return true;
        if (c->in[0]) return false;                             /* 1 = encrypted, which we do not speak */
        if (!get_varint(&r, &size) || !get_varint(&r, &type)) return c->n < 12;
        unsigned head = (unsigned)(r.p - c->in);
        if (size > sizeof c->in - 12) return false;
        if (c->n < head + size) return true;
        if (!handle(c, type, c->in + head, size)) return false;
        c->n -= head + size;
        memmove(c->in, c->in + head + size, c->n);
    }
}

static void drop(client_t *c) { lwip_close(c->fd); c->fd = -1; if (c->borrowed) lights_return(); }

void esphome_serve(void)
{
    struct sockaddr_in a;
    int ls = lwip_socket(AF_INET, SOCK_STREAM, 0);
    memset(&a, 0, sizeof a);
    a.sin_family = AF_INET;
    a.sin_port = lwip_htons(ESPHOME_PORT);
    for (int i = 0; i < CLIENTS; i++) cl[i].fd = -1;
    if (ls < 0 || lwip_bind(ls, (struct sockaddr *)&a, sizeof a) < 0 || lwip_listen(ls, 2) < 0) { printf("Home Assistant support could not start.\n"); return; }
    for (;;) {
        fd_set rd;
        struct timeval tick = { 0, 100000 };
        int top = ls;
        FD_ZERO(&rd); FD_SET(ls, &rd);
        for (int i = 0; i < CLIENTS; i++) if (cl[i].fd >= 0) { FD_SET(cl[i].fd, &rd); if (cl[i].fd > top) top = cl[i].fd; }
        int ready = lwip_select(top + 1, &rd, NULL, NULL, &tick);
        for (int i = 0; i < CLIENTS; i++) {
            client_t *c = &cl[i];
            if (c->fd < 0) continue;
            bool ok = now_ms() - c->heard < 150000;
            if (ready > 0 && FD_ISSET(c->fd, &rd)) {
                int k = lwip_recv(c->fd, (void *)(c->in + c->n), sizeof c->in - c->n, 0);
                ok = k > 0;
                if (ok) { c->n += (unsigned)k; c->heard = now_ms(); ok = frames(c); }
            }
            for (unsigned l = 0; ok && c->subscribed && l < LIGHTS; l++) if (memcmp(&c->light[l], &lights[l], sizeof(light_t))) ok = send_light(c, l);
            if (ok && c->subscribed && (c->player != (uint8_t)player_state() || c->volume != settings.volume || c->muted != player_muted())) ok = send_player(c);
            if (!ok) drop(c);
        }
        if (ready > 0 && FD_ISSET(ls, &rd)) {
            int s = lwip_accept(ls, NULL, NULL), i = 0;
            while (i < CLIENTS && cl[i].fd >= 0) i++;
            if (s >= 0 && i == CLIENTS) lwip_close(s);
            else if (s >= 0) { memset(&cl[i], 0, sizeof cl[i]); cl[i].fd = s; cl[i].heard = now_ms(); }
        }
    }
}

/* ---- being found: an mDNS announcement every 20 s ---- */
static void label(const char *s) { put((uint8_t)strlen(s)); while (*s) put((uint8_t)*s++); }
static void service(void) { label("_esphomelib"); label("_tcp"); label("local"); put(0); }
static void two(unsigned v) { put((uint8_t)(v >> 8)); put((uint8_t)v); }
static void record(unsigned type, unsigned cls, unsigned ttl) { two(type); two(cls); two(0); two(ttl); two(0); }
static void sized(unsigned from) { out[from - 2] = (uint8_t)((at - from) >> 8); out[from - 1] = (uint8_t)(at - from); }
static void txt(const char *k, const char *v) { put((uint8_t)(strlen(k) + 1 + strlen(v))); while (*k) put((uint8_t)*k++); put('='); while (*v) put((uint8_t)*v++); }

unsigned esphome_announcement(uint8_t *to, uint32_t ip_as_in_memory)
{
    static const uint8_t head[12] = { 0, 0, 0x84, 0, 0, 0, 0, 4 };
    char bare[13]; unsigned from, n = 0;
    for (const char *m = mac_text; *m; m++) if (*m != ':') bare[n++] = (char)(*m >= 'A' && *m <= 'F' ? *m + 32 : *m);
    bare[n] = 0;
    at = 0;
    for (unsigned i = 0; i < 12; i++) put(head[i]);
    service(); record(12, 1, 4500); from = at; label(name); service(); sized(from);
    label(name); service(); record(33, 0x8001, 120); from = at; two(0); two(0); two(ESPHOME_PORT); label(name); label("local"); put(0); sized(from);
    label(name); service(); record(16, 0x8001, 4500); from = at;
    txt("friendly_name", "Ghost"); txt("version", version); txt("mac", bare); txt("platform", "MT7697"); txt("network", "wifi"); sized(from);
    label(name); label("local"); put(0); record(1, 0x8001, 120); from = at; for (int i = 0; i < 4; i++) put(((uint8_t *)&ip_as_in_memory)[i]); sized(from);
    n = at; at = 0;
    memcpy(to, out, n);
    return n;
}

void esphome_name(const char *v, const unsigned char m[6])
{
    version = v;
    snprintf(name, sizeof name, "ghost-%02x%02x%02x", m[3], m[4], m[5]);
    snprintf(mac_text, sizeof mac_text, "%02X:%02X:%02X:%02X:%02X:%02X", m[0], m[1], m[2], m[3], m[4], m[5]);
}

#ifndef HOST_TEST
static void api_task(void *arg) { (void)arg; esphome_serve(); vTaskDelete(NULL); }
static void announce_task(void *arg)
{
    static uint8_t p[400];
    struct sockaddr_in a;
    int s = -1;
    (void)arg;
    for (unsigned i = 0;; i++) {
        uint32_t ip = wifi_address();
        if (ip) {
            if (s < 0) {
                s = lwip_socket(AF_INET, SOCK_DGRAM, 0);
                memset(&a, 0, sizeof a);
                a.sin_family = AF_INET; a.sin_port = lwip_htons(5353);
                if (s >= 0) lwip_bind(s, (struct sockaddr *)&a, sizeof a);
                a.sin_addr.s_addr = lwip_htonl(0xE00000FBu);
            }
            taskENTER_CRITICAL();                       /* `out` is shared with the other task */
            unsigned keep = at; static uint8_t saved[sizeof out]; memcpy(saved, out, keep);
            unsigned n = esphome_announcement(p, ip);
            memcpy(out, saved, keep); at = keep;
            taskEXIT_CRITICAL();
            if (s >= 0) lwip_sendto(s, p, n, 0, (struct sockaddr *)&a, sizeof a);
        }
        vTaskDelay(ip && i > 3 ? 20000 : 2000);
    }
}
void esphome_start(const char *v, const unsigned char m[6])
{
    esphome_name(v, m);
    xTaskCreate(api_task, "api", 3072 / sizeof(StackType_t), NULL, 5, NULL);
    xTaskCreate(announce_task, "mdns", 1536 / sizeof(StackType_t), NULL, 4, NULL);
}
#endif
