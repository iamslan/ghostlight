#include "wifi.h"
#include <stdio.h>
#include <string.h>
#include "FreeRTOS.h"
#include "task.h"
#include "wifi_api.h"
#include "wifi_private_api.h"   /* wifi_config_set_tx_power / get_tx_power */
#include "lwip/netif.h"
#include "lwip/inet.h"
#include "lwip/dhcp.h"
#include "lwip/pbuf.h"
#include "ethernetif.h"
#include "wifi_lwip_helper.h"
#include "board.h"
#include "esphome.h"
#include "ghost.h"
#include "lights.h"
#include "player.h"
#include "settings.h"
#include "sha256.h"
#include "update.h"

#define MAX_APS 24
static volatile bool wifi_up, scan_done, joined, wanted;
static volatile bool stuck, setup_now, offering;   /* offering: only GHOSTLIGHT-SETUP will do */
static volatile bool scanning, joining;  /* one scan at a time; wifi_join is still trying */
static volatile unsigned away;           /* half seconds without a network */

static wifi_scan_list_item_t aps[MAX_APS];
extern struct netif sta_if;

static struct netif *sta(void) { return netif_find_by_type(NETIF_TYPE_STA); }

/* The SDK gives the interface a made-up 192.168.1.101 until the router answers,
 * so an address only counts once DHCP has supplied it. */
static bool online(void)
{
    struct netif *n = sta();
    return n && netif_is_link_up(n) && dhcp_supplied_address(n) && !ip4_addr_isany_val(n->ip_addr);
}

bool wifi_is_stuck(void) { return stuck; }
uint32_t wifi_address(void) { return online() ? sta()->ip_addr.addr : 0; }
bool wifi_is_up(void) { return wifi_up; }
/* The header says int32_t, but the library writes a single signed byte. */
int wifi_signal(void) { int32_t r = 0; return online() && wifi_connection_get_rssi((void *)&r) >= 0 ? (int8_t)r : 0; }

static int32_t on_joined(wifi_event_t e, uint8_t *p, uint32_t n) { (void)e; (void)p; (void)n; joined = true; return 1; }
/* Payload: port, reason (2 bytes); the reasons are wifi_reason_code_t in wifi_api.h. */
static int32_t on_failed(wifi_event_t e, uint8_t *p, uint32_t n)
{
    (void)e;
    if (p && n >= 3) printf("Joining failed, reason %u\n", p[1] | p[2] << 8);
    return 1;
}
static int32_t on_scan(wifi_event_t e, uint8_t *p, uint32_t n) { (void)e; (void)p; (void)n; scan_done = true; return 1; }

/* The Wi-Fi core keeps running through a restart, so packets can arrive before the
 * network code is ready for them. Without this the SDK then jumps to address 0. */
static err_t throw_away(struct pbuf *p, struct netif *n) { (void)n; pbuf_free(p); return ERR_OK; }

/* The Wi-Fi core remembers its state through a restart and our side does not.
 * Off, then on, puts both in the same known state. Only at the start: done in the middle of a
 * scan, the SDK waits 30 s for that scan's end before it does anything else. */
static void radio_cycle(void)
{
    wifi_config_set_radio(0);
    vTaskDelay(200);
    if (wifi_config_set_radio(1) < 0) printf("The radio did not switch on.\n");
    /* The owner's choice: the highest value the SDK takes, asked for each time the radio comes up.
     * 190 means 31.5 dBm. The SDK does not clamp it, and what the radio really sends was never
     * measured. The usual limit at 2.4 GHz in Europe is 20 dBm: 167 here. */
    wifi_config_set_tx_power(190);
}

static void tune_radio(void)
{
    uint8_t p = 0;
    if (wifi_config_get_tx_power(&p) >= 0) printf("Transmit power setting: %d half-dBm\n", (int)p - 127);
    /* A narrow channel holds up better on a weak link. */
    if (wifi_config_set_bandwidth(WIFI_PORT_STA, WIFI_IOT_COMMAND_CONFIG_BANDWIDTH_20MHZ) < 0) printf("The channel width was refused.\n");
    if (wifi_config_set_country_region(WIFI_BAND_2_4_G, 1) < 0) printf("The channel list was refused.\n");   /* channels 1-13 */
}

static int32_t use_network(const char *ssid, const char *pass, uint8_t *bssid)     /* bssid: this access point only; NULL: any */
{
    size_t n = strlen(pass);
    int32_t r = wifi_config_set_ssid(WIFI_PORT_STA, (uint8_t *)ssid, strlen(ssid));
    if (r >= 0 && n) {
        r = wifi_config_set_security_mode(WIFI_PORT_STA, WIFI_AUTH_MODE_WPA_PSK_WPA2_PSK, WIFI_ENCRYPT_TYPE_TKIP_AES_MIX);
        if (r >= 0) r = wifi_config_set_wpa_psk_key(WIFI_PORT_STA, (uint8_t *)pass, n);
    } else if (r >= 0) {
        r = wifi_config_set_security_mode(WIFI_PORT_STA, WIFI_AUTH_MODE_OPEN, WIFI_ENCRYPT_TYPE_WEP_DISABLED);
    }
    if (r >= 0 && bssid) r = wifi_config_set_bssid(bssid);     /* counts for this one reload */
    joined = false;
    return r >= 0 ? wifi_config_reload_setting() : r;
}

/* Several access points may carry the same name. The SDK does not take the strongest, and with
 * some this old chip never even asks to join, whatever their signal (the ones seen send beacons
 * of more than 512 bytes, see docs/install.md). So: the strongest one first, and
 * whoever did not let the Ghost in is skipped until everyone had a turn. */
static uint8_t chosen[6], refused[8][6];
static unsigned refusals;
static bool picked;                                            /* `chosen` is being tried */

static struct { uint8_t bssid[6]; int8_t rssi; uint8_t channel; } known[8];   /* one short scan easily misses some */
static unsigned knowns;

static void look_around(const char *ssid)
{
    size_t n = strlen(ssid);
    if (scanning) return;
    scanning = true;
    wifi_connection_disconnect_ap();                           /* or the SDK's own joining gets in the way of the scan */
    memset(aps, 0, sizeof aps);
    scan_done = false;
    if (wifi_connection_scan_init(aps, MAX_APS) >= 0 && wifi_connection_start_scan((uint8_t *)ssid, (uint8_t)n, NULL, 0, 0) >= 0)
        for (int i = 0; i < 50; i++) {
            vTaskDelay(100);
            if (scan_done && i < 35) { scan_done = false; wifi_connection_start_scan((uint8_t *)ssid, (uint8_t)n, NULL, 0, 0); }
        }
    wifi_connection_stop_scan();
    wifi_connection_scan_deinit();
    for (int i = 0; i < MAX_APS; i++) {
        unsigned k = 0;
        if (!aps[i].is_valid || aps[i].ssid_length != n || memcmp(aps[i].ssid, ssid, n)) continue;
        while (k < knowns && memcmp(known[k].bssid, aps[i].bssid, 6)) k++;
        if (k == sizeof known / sizeof *known) continue;
        if (k == knowns) knowns++;
        memcpy(known[k].bssid, aps[i].bssid, 6);
        known[k].rssi = aps[i].rssi;
        known[k].channel = aps[i].channel;
    }
    scanning = false;
}

static bool strongest(uint8_t *bssid)
{
    int best = -1;
    for (unsigned k = 0; k < knowns; k++) {
        bool skip = best >= 0 && known[k].rssi <= known[best].rssi;
        for (unsigned i = 0; i < refusals; i++) if (!memcmp(refused[i], known[k].bssid, 6)) skip = true;
        if (!skip) best = (int)k;
    }
    if (best < 0) return false;
    memcpy(bssid, known[best].bssid, 6);
    printf("Trying the access point %02x:%02x on channel %u, %d dBm (%u found)\n", bssid[4], bssid[5], known[best].channel, known[best].rssi, knowns);
    return true;
}

/* Joins the owner's network. Call it again when that did not work: it moves on to the next access point. */
static int32_t go_home(const char *ssid, const char *pass)
{
    if (picked && !joined) {
        printf("No luck with the access point %02x:%02x\n", chosen[4], chosen[5]);
        if (refusals < 8) memcpy(refused[refusals++], chosen, 6);
    }
    if (joined) knowns = 0;                                    /* it was in and lost it: start with a fresh look */
    look_around(ssid);
    picked = strongest(chosen);
    if (!picked) refusals = knowns = 0;                       /* nobody left: any of them, then all over again */
    if (offering) return 0;                                    /* setup was asked for during the scan */
    return use_network(ssid, pass, picked ? chosen : NULL);
}

/* A mistyped password must not lock anybody out of a closed Ghost. So when its own network
 * stays away, it also looks for this one, which its owner's PC can open. The password comes
 * from the update key: nobody else can offer the Ghost a network it would accept. */
static void use_setup_network(void)
{
    uint8_t mac[32];
    char pass[17];
    hmac_t m;
    hmac_start(&m, settings.update_key, 16);
    hmac_add(&m, "ghost-setup-net", 15);
    hmac_end(&m, mac);
    for (int i = 0; i < 8; i++) snprintf(pass + 2 * i, 3, "%02x", mac[i]);
    if (update_key_open()) { use_network("GHOSTLIGHT-SETUP", NEW_KEY_PASSWORD, NULL); return; }   /* the owner has no key to derive it from */
    use_network("GHOSTLIGHT-SETUP", pass, NULL);
}

static void update_task(void *arg) { (void)arg; update_serve(GHOST_VERSION); }
static void connected_task(void *arg)
{
    unsigned silent = 0, hold = 0;
    bool was_on = false, greet = true;                         /* tunes: once after a start or setup, never for a passing drop */
    (void)arg;
    for (unsigned t = 0;; t++) {
        bool on = online();
        show_t show = lights_show;
        bool mine = show != SHOW_SPEAKING && show != SHOW_UPDATING;  /* leave the player and updater alone */
        if (setup_now) {                                       /* the owner slid the switch: offer new Wi-Fi now */
            setup_now = false; hold = 600;                     /* 5 minutes of looking for GHOSTLIGHT-SETUP */
            offering = greet = true;
            wanted = *settings.ssid != 0;                      /* so it goes home again afterwards */
            printf("Setup mode: looking for GHOSTLIGHT-SETUP.\n");
            if (mine) lights_show = SHOW_SETUP;
            player_chime(CHIME_SETUP);
            picked = false; use_setup_network();
        } else if (on) {
            if (!was_on) {                                     /* just came online */
                if (mine && show != SHOW_NOTHING) lights_show = SHOW_READY;
                if (greet) player_chime(CHIME_READY);
                offering = greet = false; hold = 0;
            }
        } else if (mine && wanted && show != SHOW_SETUP) {     /* a drop of under 5 s shows nothing */
            if (away > 90) { if (greet && show != SHOW_NOWIFI) player_chime(CHIME_LOST); greet = false; lights_show = SHOW_NOWIFI; }
            else if (show == SHOW_BOOTING || (show == SHOW_NOTHING && away > 10)) lights_show = SHOW_CONNECTING;
        }
        was_on = on;
        away = on || !wanted ? 0 : away + 1;
        if (hold) {                                            /* switch-triggered setup: re-offer, then give up to home */
            hold--;
            if (!on && hold % 60 == 0) use_setup_network();
            if (!hold && !on) {
                offering = false; away = 0;
                if (mine) lights_show = wanted ? SHOW_CONNECTING : SHOW_NOTHING;
                picked = false;
                if (wanted) go_home(settings.ssid, settings.pass);
            }
        } else if (away && away % 90 == 0 && !stuck && !joining) {   /* every 45 s; three times home, once the setup network */
            bool setup = update_key_open() ? away % 180 == 0 : away % 360 == 270;
            printf(setup ? "Looking for GHOSTLIGHT-SETUP...\n" : "No Wi-Fi, joining again...\n");
            if (setup) { picked = false; use_setup_network(); } else go_home(settings.ssid, settings.pass);
        }
        if (away && t % 20 == 0) {                              /* does the Wi-Fi core still answer at all? */
            uint8_t radio;
            silent = wifi_config_get_radio(&radio) < 0 ? silent + 1 : 0;
            if (silent == 3) { stuck = true; printf("The Wi-Fi chip stopped answering. Unplug the Ghost for a moment, or use tools/revive over serial.\n"); }
            if (!silent) stuck = false;
        }
        vTaskDelay(500);
    }
}

void wifi_start(void)
{
    static const char none[] = "ghost-not-configured";
    wifi_config_t c;
    wifi_config_ext_t more;
    if (wifi_up) return;
    printf("Starting Wi-Fi...\n");
    memset(&c, 0, sizeof c);
    c.opmode = WIFI_MODE_STA_ONLY;
    memcpy(c.sta_config.ssid, none, sizeof none - 1);
    c.sta_config.ssid_length = sizeof none - 1;
    sta_if.input = throw_away;
    /* The Ghost has a plug, not a battery: a radio that never sleeps loses fewer packets. */
    memset(&more, 0, sizeof more);
    more.sta_power_save_mode_present = 1;
    more.sta_power_save_mode = WIFI_POWER_SAVING_MODE_OFF;
    wifi_init(&c, &more);
    lwip_network_init(c.opmode);
    lwip_net_start(c.opmode);
    wifi_connection_register_event_handler(WIFI_EVENT_IOT_SCAN_COMPLETE, on_scan);
    wifi_connection_register_event_handler(WIFI_EVENT_IOT_PORT_SECURE, on_joined);
    wifi_connection_register_event_handler(WIFI_EVENT_IOT_CONNECTION_FAILED, on_failed);
    vTaskDelay(2000);                       /* let the supplicant task get ready */
    radio_cycle();
    tune_radio();
    wifi_up = true;
    xTaskCreate(update_task, "update", 4096 / sizeof(StackType_t), NULL, 4, NULL);
    xTaskCreate(connected_task, "net", 3072 / sizeof(StackType_t), NULL, 4, NULL);
    uint8_t m[6] = { 0 };
    if (wifi_config_get_mac_address(WIFI_PORT_STA, m) >= 0)
        printf("Wi-Fi is up, address %02x:%02x:%02x:%02x:%02x:%02x\n", m[0], m[1], m[2], m[3], m[4], m[5]);
    esphome_start(GHOST_VERSION, m);
}

static bool seen_before(int k)
{
    for (int i = 0; i < k; i++) if (aps[i].is_valid && !memcmp(aps[i].bssid, aps[k].bssid, 6)) return true;
    return false;
}

void wifi_scan(void)
{
    unsigned rounds = 0;
    wifi_start();
    if (scanning) { printf("The Ghost is looking for its own network. Try again in a moment.\n"); return; }
    scanning = true;
    memset(aps, 0, sizeof aps);
    scan_done = false;
    if (wifi_connection_scan_init(aps, MAX_APS) < 0 || wifi_connection_start_scan(NULL, 0, NULL, 0, 0) < 0) {
        wifi_connection_scan_deinit();
        scanning = false;
        printf("The scan did not start.\n");
        return;
    }
    /* The Wi-Fi stack also scans by itself, and its "complete" event looks just like
     * ours. So listen for a fixed time, and scan again whenever one ends. */
    printf("Listening for 6 seconds...\n");
    for (int i = 0; i < 60; i++) {
        vTaskDelay(100);
        if (!scan_done) continue;
        scan_done = false;
        rounds++;
        if (i < 45) wifi_connection_start_scan(NULL, 0, NULL, 0, 0);
    }
    wifi_connection_stop_scan();
    wifi_connection_scan_deinit();
    int n = 0;
    for (int i = 0; i < MAX_APS; i++) {
        if (!aps[i].is_valid || seen_before(i)) continue;
        unsigned len = aps[i].ssid_length > 32 ? 32 : aps[i].ssid_length;
        printf("  %4d dBm  channel %2u  %s  %.*s\n", aps[i].rssi, aps[i].channel,
               aps[i].auth_mode == WIFI_AUTH_MODE_OPEN ? "open  " : "locked", (int)len,
               len ? (const char *)aps[i].ssid : "(hidden)");
        n++;
    }
    scanning = false;
    printf("%d network(s), %u scan(s) completed\n", n, rounds);
}

void wifi_enter_setup(void) { wifi_start(); setup_now = true; }

void wifi_join(const char *ssid, const char *pass)
{
    int32_t r;
    /* Saved before trying, so a Wi-Fi hiccup never means typing it again. */
    if (strcmp(settings.ssid, ssid) || strcmp(settings.pass, pass)) {
        strcpy(settings.ssid, ssid);
        strcpy(settings.pass, pass);
        printf(settings_save() ? "Saved: the Ghost will join by itself from now on.\n" : "Could not save it.\n");
    }
    wifi_start();
    if (lights_show == SHOW_BOOTING || lights_show == SHOW_NOTHING || lights_show == SHOW_NOWIFI || lights_show == SHOW_SETUP)
        lights_show = SHOW_CONNECTING;
    away = 0;
    offering = false;
    picked = false;
    refusals = knowns = 0;
    joining = true;
    printf("Joining %s...\n", ssid);
    r = go_home(ssid, pass);
    if (r < 0) { joining = false; printf("Wi-Fi refused the settings (%d).\n", (int)r); return; }
    wanted = true;
    for (int i = 0; i < 900; i++) {
        vTaskDelay(100);
        if (joined && online()) {
            printf("Connected in %d s. The Ghost is at %s\n", (i + 5) / 10, inet_ntoa(sta()->ip_addr));
            joining = false;
            return;
        }
        if (offering) { joining = false; return; }     /* the owner chose setup meanwhile */
        if (i % 150 == 149 && !joined) go_home(ssid, pass);
    }
    joining = false;
    printf(joined ? "Joined, but the router gave no address. Still trying.\n" : "Not joined yet. Check the name and password. Still trying.\n");
}

void wifi_restart(void)
{
    if (wifi_up) {
        wifi_connection_disconnect_ap();
        vTaskDelay(300);                    /* switching the radio off too keeps it from joining again */
    }
    board_restart();
}
