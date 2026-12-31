#include "player.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "FreeRTOS.h"
#include "task.h"
#include "lwip/sockets.h"
#include "lwip/netdb.h"
#include "lights.h"
#include "settings.h"
#include "sound.h"

#define URL_MAX 480
enum { MUSIC, VOICE };

/* An open HTTP answer. left: bytes still to come in this chunk or file, -1 = until the end. */
typedef struct { int fd; uint8_t b[1024]; int n, at; bool chunked, started; int32_t left; uint32_t total; } stream_t;
static stream_t st[2];
static char url[2][URL_MAX];
static volatile bool wanted[2], cancel[2], paused, muted;       /* set by anyone, acted on by the player task */
static volatile player_state_t state = PLAYER_IDLE;
static volatile struct { unsigned hz, ms; } tone;
/* Short status tunes, each a run of (Hz, ms) notes. See player.h for what they mean. */
static const uint16_t chime_boot[]  = { 523,110, 659,110, 784,170 };
static const uint16_t chime_ready[] = { 659,100, 880,100, 1047,180 };
static const uint16_t chime_setup[] = { 784,120, 988,120, 784,170 };
static const uint16_t chime_lost[]  = { 440,170, 349,260 };
static const struct { const uint16_t *note; uint8_t notes; } chime_kind[] = {
    { chime_boot, 3 }, { chime_ready, 3 }, { chime_setup, 3 }, { chime_lost, 2 } };
static volatile const uint16_t *chime;
static volatile uint8_t chime_left;
static volatile TickType_t volume_changed;
static char problem[80] = "none";

static bool stop_now(int k) { return cancel[k] || wanted[k]; }

static int byte(stream_t *s, int k)
{
    for (int tries = 0; s->at == s->n; ) {
        int r = lwip_recv(s->fd, s->b, sizeof s->b, 0);
        if (r > 0) { s->n = r; s->at = 0; break; }
        if (r == 0 || ++tries > 30 || stop_now(k)) return -1;   /* 30 x 0.5 s without a byte */
    }
    return s->b[s->at++];
}
static bool line(stream_t *s, int k, char *t, unsigned max)
{
    unsigned n = 0;
    for (int c; (c = byte(s, k)) != '\n'; ) {
        if (c < 0) return false;
        if (c != '\r' && n < max - 1) t[n++] = (char)c;
    }
    t[n] = 0;
    return true;
}
static void shut(stream_t *s) { if (s->fd >= 0) lwip_close(s->fd); s->fd = -1; }
static bool bad(stream_t *s, const char *why) { snprintf(problem, sizeof problem, "%s", why); printf("Cannot play: %s\n", why); shut(s); return false; }

static bool open_url(int k)
{
    static char l[URL_MAX + 40], u[URL_MAX];
    stream_t *s = &st[k];
    strcpy(u, url[k]);
    for (int hop = 0; hop < 4; hop++) {
        char host[80], *p, *path; int port = 80, code = 0;
        struct sockaddr_in a; struct hostent *h; struct timeval half = { 0, 500000 };
        shut(s);
        if (strncmp(u, "http://", 7)) return bad(s, "only http:// addresses work");
        path = strchr(u + 7, '/');
        size_t n = path ? (size_t)(path - u - 7) : strlen(u + 7);
        if (n >= sizeof host || !n) return bad(s, "strange address");
        memcpy(host, u + 7, n); host[n] = 0;
        if ((p = strchr(host, ':'))) { *p = 0; port = atoi(p + 1); }
        if (!(h = lwip_gethostbyname(host))) return bad(s, "server not found");
        memset(&a, 0, sizeof a);
        a.sin_family = AF_INET; a.sin_port = lwip_htons((uint16_t)port); memcpy(&a.sin_addr, h->h_addr_list[0], 4);
        if ((s->fd = lwip_socket(AF_INET, SOCK_STREAM, 0)) < 0) return bad(s, "no free connection");
        lwip_setsockopt(s->fd, SOL_SOCKET, SO_RCVTIMEO, &half, sizeof half);
        if (lwip_connect(s->fd, (struct sockaddr *)&a, sizeof a) < 0) return bad(s, "the server does not answer");
        if (p) *p = ':';
        n = (size_t)snprintf(l, sizeof l, "GET %s HTTP/1.1\r\nHost: ", path ? path : "/");
        lwip_send(s->fd, l, n, 0);
        n = (size_t)snprintf(l, sizeof l, "%s\r\nUser-Agent: Ghost\r\nConnection: close\r\n\r\n", host);
        lwip_send(s->fd, l, n, 0);
        s->n = s->at = 0; s->chunked = s->started = false; s->left = -1; s->total = 0;
        if (!line(s, k, l, sizeof l)) return bad(s, "no answer from the server");
        if ((p = strchr(l, ' '))) code = atoi(p);
        bool moved = false;
        for (;;) {
            if (!line(s, k, l, sizeof l)) return bad(s, "the answer stopped early");
            if (!*l) break;
            if (!strncasecmp(l, "content-length:", 15)) s->left = atoi(l + 15);
            if (!strncasecmp(l, "transfer-encoding:", 18) && strstr(l + 18, "chunked")) s->chunked = true;
            if (!strncasecmp(l, "location:", 9)) {
                for (p = l + 9; *p == ' '; p++) { }
                if (strncmp(p, "http", 4) || strlen(p) >= sizeof u) return bad(s, "strange redirect");
                strcpy(u, p); moved = true;
            }
        }
        if (code >= 300 && code < 400 && moved) continue;
        if (code != 200) { snprintf(l, 40, "the server said %d", code); return bad(s, l); }
        if (s->chunked) s->left = 0;
        return true;
    }
    return bad(s, "too many redirects");
}

/* Up to 512 bytes of sound; 0 = finished */
static int more(int k, uint8_t *out)
{
    stream_t *s = &st[k];
    int n = 0, c;
    if (s->chunked && !s->left) {
        char l[24];
        if (s->started && !line(s, k, l, sizeof l)) return 0;   /* the empty line after a chunk */
        if (!line(s, k, l, sizeof l)) return 0;
        s->left = (int32_t)strtoul(l, NULL, 16);
        s->started = true;
    }
    while (n < 512 && s->left) {
        if (s->at == s->n) { if (n) break; if ((c = byte(s, k)) < 0) return 0; s->at--; }
        int m = s->n - s->at;
        if (m > 512 - n) m = 512 - n;
        if (s->left > 0 && m > s->left) m = s->left;
        memcpy(out + n, s->b + s->at, (size_t)m);
        s->at += m; n += m;
        if (s->left > 0) s->left -= m;
    }
    s->total += (uint32_t)n;
    return n;
}

static void player_task(void *arg)
{
    static uint8_t b[512];
    int feeding = -1;                               /* whose sound is in the chip right now */
    (void)arg;
    for (;;) {
        for (int k = 0; k < 2; k++) {
            if (cancel[k] || wanted[k]) { shut(&st[k]); if (feeding == k) { sound_finish(); feeding = -1; } cancel[k] = false; }
            if (wanted[k]) { wanted[k] = false; state = k == VOICE ? PLAYER_ANNOUNCING : PLAYER_PLAYING; open_url(k); }
        }
        int k = st[VOICE].fd >= 0 ? VOICE : st[MUSIC].fd >= 0 ? MUSIC : -1;
        state = k == VOICE ? PLAYER_ANNOUNCING : k < 0 ? PLAYER_IDLE : paused ? PLAYER_PAUSED : PLAYER_PLAYING;
        if (lights_show == SHOW_SPEAKING && k != VOICE) lights_show = SHOW_NOTHING;
        if (lights_show == SHOW_NOTHING && k == VOICE) lights_show = SHOW_SPEAKING;
        if (volume_changed && xTaskGetTickCount() - volume_changed > 10000 && k < 0) { volume_changed = 0; settings_save(); }
        if (tone.hz && k < 0) { sound_beep(tone.hz, tone.ms); tone.hz = 0; }
        if (chime && k < 0) { const uint16_t *c = (const uint16_t *)chime; sound_beep(c[0], c[1]); chime = --chime_left ? c + 2 : NULL; }
        if (k < 0 || (k == MUSIC && paused)) { vTaskDelay(20); continue; }
        if (feeding >= 0 && feeding != k) sound_finish();
        if (feeding != k) { sound_begin(); feeding = k; }
        int n = more(k, b);
        if (n) sound_play(b, (uint32_t)n);
        else if (!stop_now(k)) { sound_finish(); feeding = -1; shut(&st[k]); }
    }
}

void player_start(void)
{
    st[MUSIC].fd = st[VOICE].fd = -1;
    if (!sound_init()) { printf("The audio chip does not answer.\n"); return; }
    xTaskCreate(player_task, "player", 3072 / sizeof(StackType_t), NULL, 5, NULL);
    player_chime(CHIME_BOOT);                           /* a little rising tune: the Ghost is awake */
}

bool player_play(const char *u, bool announcement)
{
    int k = announcement ? VOICE : MUSIC;
    if (strlen(u) >= URL_MAX || !sound_init()) return false;
    for (int i = 0; wanted[k] && i < 200; i++) vTaskDelay(10);
    strcpy(url[k], u);
    if (k == MUSIC) paused = false;
    wanted[k] = true;
    return true;
}
void player_stop(void) { cancel[MUSIC] = cancel[VOICE] = true; paused = false; }
void player_pause(bool p) { paused = p; }
void player_volume(unsigned v)
{
    settings.volume = (uint8_t)(v > 100 ? 100 : v);
    muted = false;
    if (sound_init()) sound_volume(settings.volume);
    volume_changed = xTaskGetTickCount() | 1;
}
void player_mute(bool m) { muted = m; if (sound_init()) sound_volume(m ? 0 : settings.volume); }
bool player_muted(void) { return muted; }
player_state_t player_state(void) { return state; }
void player_beep(unsigned hz, unsigned ms) { tone.ms = ms; tone.hz = hz; }
void player_chime(int which)
{
    if (which < 0 || which >= (int)(sizeof chime_kind / sizeof *chime_kind)) return;
    chime_left = chime_kind[which].notes;
    chime = chime_kind[which].note;
}
void player_report(void)
{
    static const char *const n[] = { "?", "idle", "playing", "paused", "announcing" };
    if (sound_init()) sound_report();
    printf("Player %s, volume %u%s, %u bytes of music, %u of speech, last problem: %s\n", n[state], settings.volume, muted ? " (muted)" : "",
           (unsigned)st[MUSIC].total, (unsigned)st[VOICE].total, problem);
}
