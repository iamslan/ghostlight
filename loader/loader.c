/* Ghost recovery loader for the Destiny 2 Ghost (MT7697).
 *
 * The Ghost's own bootloader jumps to 0x10079000. This code copies itself to
 * RAM, listens on the serial header for about 3 seconds, then starts the main
 * firmware at 0x1007D200 if it is present and intact. With no valid firmware
 * it listens forever. It can rewrite any app sector, including its own, so the
 * original firmware can be put back over serial.
 *
 * An update received by the firmware waits at 0x170000. The loader copies it over
 * the app and only then discards it, so a power cut just makes it start again.
 *
 * It never writes outside 0x079000-0x265FFF: the bootloader, the Wi-Fi
 * firmware and the settings are out of reach.
 *
 * Serial: 115200 8N1 on GPIO2 (RX) / GPIO3 (TX), the header's RX and TX pads.
 * Two methods are tried in turn: the UART hardware, then plain GPIO timing.
 */
#include <stdint.h>

#ifdef HOST_TEST
uint32_t rd(uint32_t a); void wr(uint32_t a, uint32_t v); uint32_t rdb(uint32_t a);
void start_app(uint32_t entry);
#else
static inline uint32_t rd(uint32_t a) { return *(volatile uint32_t *)a; }
static inline void wr(uint32_t a, uint32_t v) { *(volatile uint32_t *)a = v; }
static inline uint32_t rdb(uint32_t a) { return *(volatile uint8_t *)a; }
__attribute__((noreturn)) static void start_app(uint32_t entry)
{
    __asm__ volatile("dsb\n isb\n bx %0\n" :: "r"(entry | 1));
    for (;;) { }
}
#endif

#define VERSION      2
#define XIP          0x10000000u
#define LOADER_AT    0x079000u
#define APP_AT       0x07D000u             /* 512-byte header, then code */
#define APP_CODE     (APP_AT + 0x200u)
#define APP_END      0x266000u
#define APP_MAGIC    0x314F4847u           /* "GHO1" */
#define SLOT         0x0F3000u             /* room for one firmware, header included */
#define STAGE_AT     0x170000u             /* an update waits here, laid out like the app */
#define STAGE_MAGIC  0x31534847u           /* "GHS1" */
#define SECTOR       4096u
#define JEDEC        0x1640C8u             /* GD25Q32: C8 40 16 */

#define UART         0x83030000u
#define WDT_MODE     0x83080030u
#define WDT_SWRST    0x83080044u
#define MUX_0_7      0x81023020u
#define MUX_33_39    0x81023030u
#define PAD_CTRL0    0x81021080u
#define BOOT_FLAG    0x8300C334u
#define GPIO         0x8300B000u
#define SFC          0x83070000u
#define SYST         0xE000E010u

#define CPU_HZ       40000000u             /* confirmed by the pin finder's timing */
#define MS           (CPU_HZ / 1000u)
#define BIT_CYCLES   (CPU_HZ / 115200u)

#define RX_BIT       (1u << 2)
#define TX_BIT       (1u << 3)
#define LIGHT        (1u << 1)             /* GPIO33 in bank 2, active-low */

enum { OK, E_CMD, E_RANGE, E_LOCKED, E_FLASH_ID, E_ERASE, E_PROGRAM, E_VERIFY, E_LENGTH };

static uint8_t  buf[SECTOR + 16];
static uint8_t  out[1100];
static uint32_t diag[6];
static uint32_t software, unlocked, written, app_ok, light, wdt_before;

/* ---- time: SysTick counts down through 24 bits, polled ---- */
static uint32_t now(void)                { return rd(SYST + 8); }
static uint32_t since(uint32_t t)        { return (t - now()) & 0xFFFFFFu; }
static void wait_ms(uint32_t ms)
{
    while (ms--) { uint32_t t = now(); while (since(t) < MS) { } }
}
static void light_set(uint32_t on)       { light = on; wr(GPIO + (on ? 0x78 : 0x74), LIGHT); }

/* ---- serial ---- */
static void serial_setup(uint32_t use_software)
{
    uint32_t f = use_software ? 0x8800u : 0x7700u;
    software = use_software;
    wr(PAD_CTRL0, rd(PAD_CTRL0) | RX_BIT | TX_BIT);            /* pads owned by this CPU */
    wr(GPIO + 0x64, TX_BIT);                                   /* TX idles high   */
    if (use_software) wr(GPIO + 0x94, TX_BIT);
    wr(GPIO + 0x98, RX_BIT);                                   /* RX is an input  */
    wr(GPIO + 0x100, rd(GPIO + 0x100) | RX_BIT);               /* input buffer on */
    wr(GPIO + 0x38, RX_BIT);                                   /* no pull-down    */
    wr(GPIO + 0x04, RX_BIT);                                   /* pull-up         */
    wr(MUX_0_7, (rd(MUX_0_7) & ~0xFF00u) | f);
    if (use_software) return;

    wr(UART + 0x0C, 0xBF); wr(UART + 0x08, 0x10);              /* flow control off */
    wr(UART + 0x10, 0);    wr(UART + 0x18, 0);    wr(UART + 0x08, 0);
    wr(UART + 0x0C, 0);    wr(UART + 0x04, 0);    wr(UART + 0x10, 0);
    wr(UART + 0x44, 0);    wr(UART + 0x48, 0);    wr(UART + 0x3C, 0);
    wr(UART + 0x20, 0);    wr(UART + 0x34, 0);
    wr(UART + 0x24, 3);                                        /* 40 MHz / 2 / 173.6 = 115200 */
    wr(UART + 0x0C, 0x80); wr(UART + 0x00, 2);    wr(UART + 0x04, 0);
    wr(UART + 0x28, 172);  wr(UART + 0x2C, 85);
    wr(UART + 0x58, 0x01); wr(UART + 0x54, 0xB6);
    wr(UART + 0x0C, 0x03);                                     /* 8N1 */
    wr(UART + 0x4C, 1);    wr(UART + 0x08, 0x47);
}

static void put(uint32_t c)
{
    uint32_t t = now(), i, frame;
    if (!software) {
        while (!(rd(UART + 0x14) & 0x20) && since(t) < 5 * MS) { }
        wr(UART, c & 0xFF);
        return;
    }
    frame = ((c & 0xFF) << 1) | 0x200u;
    for (i = 0; i < 10; i++, frame >>= 1) {
        wr(GPIO + ((frame & 1) ? 0x64 : 0x68), TX_BIT);
        while (since(t) < BIT_CYCLES) { }
        t = (t - BIT_CYCLES) & 0xFFFFFFu;
    }
}

/* One byte, or -1 after `ms` milliseconds of silence. */
static int32_t get(uint32_t ms)
{
    uint32_t t = now(), i, c = 0;
    for (;;) {
        if (software ? !(rd(GPIO + 0xC0) & RX_BIT) : (rd(UART + 0x14) & 1)) break;
        if (since(t) >= MS) { t = (t - MS) & 0xFFFFFFu; if (!ms--) return -1; }
    }
    if (!software) return (int32_t)(rd(UART) & 0xFF);
    t = (now() - BIT_CYCLES / 2) & 0xFFFFFFu;                  /* middle of the start bit */
    while (((t - now()) & 0xFFFFFFu) > 0x800000u) { }
    for (i = 0; i < 9; i++) {                                  /* 8 data bits + stop */
        while (since(t) < BIT_CYCLES) { }
        t = (t - BIT_CYCLES) & 0xFFFFFFu;
        c = (c >> 1) | ((rd(GPIO + 0xC0) & RX_BIT) ? 0x100u : 0);
    }
    return (int32_t)(c & 0xFF);
}

static void print(const char *s) { while (*s) put((uint8_t)*s++); }
static void print_hex(uint32_t v)
{
    int32_t i;
    for (i = 28; i >= 0; i -= 4) put((uint8_t)"0123456789abcdef"[(v >> i) & 15]);
}

/* ---- helpers ---- */
static uint32_t crc_step(uint32_t c, uint32_t b)
{
    static const uint32_t t[16] = {
        0x00000000, 0x1DB71064, 0x3B6E20C8, 0x26D930AC, 0x76DC4190, 0x6B6B51F4, 0x4DB26158, 0x5005713C,
        0xEDB88320, 0xF00F9344, 0xD6D6A3E8, 0xCB61B38C, 0x9B64C2B0, 0x86D3D2D4, 0xA00AE278, 0xBDBDF21C };
    c ^= b;
    c = (c >> 4) ^ t[c & 15];
    return (c >> 4) ^ t[c & 15];
}
static uint32_t crc_of(const uint8_t *p, uint32_t n)
{
    uint32_t c = 0xFFFFFFFFu;
    while (n--) c = crc_step(c, *p++);
    return ~c;
}
static uint32_t le32(const uint8_t *p)
{
    return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24;
}
static void st32(uint8_t *p, uint32_t v)
{
    p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); p[3] = (uint8_t)(v >> 24);
}

/* ---- flash chip, through the controller's command mode. RAM code only. ---- */
static uint32_t flash_cmd(uint32_t op, uint32_t addr, uint32_t addr_len,
                          const uint8_t *tx, uint32_t tx_len, uint8_t *rx, uint32_t rx_len)
{
    uint32_t n = 1 + addr_len + tx_len, i, word = 0, t, late = 0;
    for (i = 0; i < n; i++) {
        uint32_t b = i == 0 ? op : i <= addr_len ? (addr >> (8 * (addr_len - i))) & 0xFF : tx[i - 1 - addr_len];
        word |= b << (8 * (i & 3));
        if ((i & 3) == 3 || i == n - 1) { wr(SFC + 0x800 + (i & ~3u), word); word = 0; }
    }
    wr(SFC + 0x10, n);
    wr(SFC + 0x14, rx_len);
    wr(SFC, rd(SFC) | 0x08 | ((rd(SFC + 4) & 1) ? 0x10 : 0));
    wr(SFC, rd(SFC) | 0x0C);
    t = now(); while (!(rd(SFC) & 2)) if (since(t) > 20 * MS) { late = 1; break; }
    t = now(); while (rd(SFC) & 1)    if (since(t) > 20 * MS) { late = 1; break; }
    wr(SFC, rd(SFC) & ~0x10000014u);
    wr(SFC, rd(SFC) & ~0x08u);
    for (i = 0; i < rx_len; i++) rx[i] = (uint8_t)rdb(SFC + 0x800 + n + i);
    return late;
}
static uint32_t flash_status(void)
{
    uint8_t s = 0xFF;
    return flash_cmd(0x05, 0, 0, 0, 0, &s, 1) ? 0xFF : s;
}
static uint32_t flash_wait(uint32_t ms)                        /* 0 = ready */
{
    while (flash_status() & 1) { if (!ms--) return 1; wait_ms(1); }
    return 0;
}
static uint32_t flash_id(void)
{
    uint8_t id[4] = { 0, 0, 0, 0 };
    return flash_cmd(0x9F, 0, 0, 0, 0, id, 3) ? 0 : le32(id);
}
static uint32_t flash_read(uint32_t addr, uint8_t *p, uint32_t n)
{
    while (n) {
        uint32_t k = n > 128 ? 128 : n;
        if (flash_cmd(0x03, addr, 3, 0, 0, p, k)) return 1;
        addr += k; p += k; n -= k;
    }
    return 0;
}
static uint32_t write_enable(void)                             /* 0 = enabled */
{
    flash_cmd(0x06, 0, 0, 0, 0, 0, 0);
    return (flash_status() & 3) != 2;
}

static uint32_t write_sector(uint32_t addr, const uint8_t *p)
{
    uint8_t chunk[128];
    uint32_t i, j;
    if (addr & (SECTOR - 1) || addr < LOADER_AT || addr >= APP_END) return E_RANGE;
    if (addr < APP_AT && !unlocked) return E_LOCKED;
    if (flash_id() != JEDEC) return E_FLASH_ID;
    if (flash_wait(500) || (flash_status() & 0x7C)) return E_ERASE;   /* busy or write-protected */
    written = 1;
    if (write_enable()) return E_ERASE;
    flash_cmd(0x20, addr, 3, 0, 0, 0, 0);
    if (flash_wait(3000)) return E_ERASE;
    for (i = 0; i < SECTOR; i += 128) {
        for (j = 0; j < 128 && p[i + j] == 0xFF; j++) { }
        if (j == 128) continue;                                /* already blank */
        if (write_enable()) return E_PROGRAM;
        flash_cmd(0x02, addr + i, 3, p + i, 128, 0, 0);
        if (flash_wait(100)) return E_PROGRAM;
    }
    for (i = 0; i < SECTOR; i += 128) {
        if (flash_read(addr + i, chunk, 128)) return E_VERIFY;
        for (j = 0; j < 128; j++) if (chunk[j] != p[i + j]) return E_VERIFY;
    }
    return OK;
}

/* Header: magic, code length, CRC-32 of the code, CRC-32 of those 12 bytes. */
static uint32_t check_image(uint32_t at, uint32_t magic)
{
    uint8_t h[16];
    uint32_t i, len, c = 0xFFFFFFFFu;
    for (i = 0; i < 16; i++) h[i] = (uint8_t)rdb(XIP + at + i);
    len = le32(h + 4);
    if (le32(h) != magic || le32(h + 12) != crc_of(h, 12)) return 0;
    if (len < 16 || len > SLOT - 0x200) return 0;
    for (i = 0; i < len; i++) c = crc_step(c, rdb(XIP + at + 0x200 + i));
    return ~c == le32(h + 8) ? len : 0;
}

/* ---- protocol ----
 * PC:    'G' 'L' cmd seq addr(4) len(2) data CRC32(cmd..data)
 * Ghost: 'g' 'l' cmd seq status 0 len(2) data CRC32(cmd..data)
 */
static void reply(uint32_t cmd, uint32_t seq, uint32_t status, const uint8_t *p, uint32_t n)
{
    uint8_t h[6];
    uint32_t i, c = 0xFFFFFFFFu;
    h[0] = (uint8_t)cmd; h[1] = (uint8_t)seq; h[2] = (uint8_t)status; h[3] = 0;
    h[4] = (uint8_t)n;   h[5] = (uint8_t)(n >> 8);
    put('g'); put('l');
    for (i = 0; i < 6; i++) { put(h[i]); c = crc_step(c, h[i]); }
    for (i = 0; i < n; i++) { put(p[i]); c = crc_step(c, p[i]); }
    c = ~c;
    for (i = 0; i < 4; i++) put(c >> (8 * i));
}

static void restart(void)
{
    uint32_t t = now();
    while (!software && !(rd(UART + 0x14) & 0x40) && since(t) < 20 * MS) { }
    wait_ms(5);
    wr(WDT_SWRST, 0x1209);
    wait_ms(200);
    print("\r\nRestart did not happen: unplug and replug the Ghost.\r\n");
}

/* Copy a waiting update over the app, its first sector (the header) last. */
static void install(void)
{
    uint32_t len = check_image(STAGE_AT, STAGE_MAGIC), end, at, i;
    if (!len) return;
    serial_setup(0);
    print("\r\nGHOST LOADER installing an update\r\n");
    end = (0x200 + len + SECTOR - 1) & ~(SECTOR - 1);
    for (at = SECTOR; at <= end; at += SECTOR) {
        uint32_t from = at == end ? 0 : at, same = 1;
        light_set(!light);
        if (flash_read(STAGE_AT + from, buf, SECTOR)) goto failed;
        if (!from) { st32(buf, APP_MAGIC); st32(buf + 12, crc_of(buf, 12)); }
        for (i = 0; i < SECTOR && same; i += 128) {
            uint32_t j;
            if (flash_read(APP_AT + from + i, out, 128)) goto failed;
            for (j = 0; j < 128; j++) if (out[j] != buf[i + j]) same = 0;
        }
        if (!same && write_sector(APP_AT + from, buf) != OK) goto failed;
    }
    for (i = 0; i < SECTOR; i++) buf[i] = 0xFF;
    if (write_sector(STAGE_AT, buf) != OK) goto failed;
    print("done\r\n");
    restart();
    return;
failed:
    print("install failed\r\n");                               /* the update stays, for the next start */
}

static void handle(uint32_t cmd, uint32_t seq, uint32_t addr, uint8_t *p, uint32_t n)
{
    uint32_t i, st = OK, len = 0;
    switch (cmd) {
    case 'I':                                                  /* information */
        out[0] = VERSION; out[1] = (uint8_t)software; out[2] = (uint8_t)app_ok; out[3] = (uint8_t)unlocked;
        st32(out + 4, flash_id());
        for (i = 0; i < 6; i++) st32(out + 8 + 4 * i, diag[i]);
        len = 32;
        break;
    case 'E':                                                  /* echo: tests the link */
        reply(cmd, seq, OK, p, n);
        return;
    case 'R':                                                  /* read up to 1 KB */
        len = n == 2 ? p[0] | (uint32_t)p[1] << 8 : 0;
        if (len == 0 || len > 1024 || addr >= 0x400000 || addr + len > 0x400000) { st = E_RANGE; len = 0; }
        else if (flash_read(addr, out, len)) { st = E_FLASH_ID; len = 0; }
        break;
    case 'C': {                                                /* CRC-32 of a range */
        uint32_t left = n == 4 ? le32(p) : 0, c = 0xFFFFFFFFu;
        if (left == 0 || left > 0x400000 || addr >= 0x400000 || addr + left > 0x400000) { st = E_RANGE; break; }
        while (left) {
            uint32_t k = left > 1024 ? 1024 : left;
            if (flash_read(addr, out, k)) { st = E_FLASH_ID; break; }
            for (i = 0; i < k; i++) c = crc_step(c, out[i]);
            addr += k; left -= k;
        }
        if (st == OK) { st32(out, ~c); len = 4; }
        break;
    }
    case 'S':                                                  /* write one 4 KB sector */
        st = n == SECTOR ? write_sector(addr, p) : E_LENGTH;
        break;
    case 'U':                                                  /* allow replacing the loader itself */
        if (n == 4 && le32(p) == 0x45564F4Cu) unlocked = 1; else st = E_LOCKED;
        break;
    case 'B':                                                  /* restart the Ghost */
        reply(cmd, seq, OK, 0, 0);
        restart();
        return;
    default:
        st = E_CMD;
    }
    reply(cmd, seq, st, out, len);
}

/* Returns 1 if a valid packet was handled, 0 on silence or noise. */
static uint32_t packet(uint32_t ms)
{
    uint32_t i, n, c = 0xFFFFFFFFu;
    int32_t b;
    if (get(ms) != 'G' || get(5) != 'L') return 0;
    for (i = 0; i < 8; i++) { if ((b = get(20)) < 0) return 0; buf[i] = (uint8_t)b; }
    n = buf[6] | (uint32_t)buf[7] << 8;
    if (n > SECTOR) return 0;
    for (; i < 8 + n + 4; i++) { if ((b = get(20)) < 0) return 0; buf[i] = (uint8_t)b; }
    for (i = 0; i < 8 + n; i++) c = crc_step(c, buf[i]);
    if (~c != le32(buf + 8 + n)) return 0;
    handle(buf[0], buf[1], le32(buf + 2), buf + 8, n);
    return 1;
}

static void banner(void)
{
    uint32_t i;
    print("\r\nGHOST LOADER 2 ("); print(software ? "software" : "hardware");
    print(" serial) firmware: "); print(app_ok ? "ok" : "none");
    print(" state:");
    for (i = 0; i < 6; i++) { put(' '); print_hex(diag[i]); }
    print("\r\n");
}

__attribute__((used, noreturn)) void loader_main(void)
{
    uint32_t mode, k, idle;

    wdt_before = rd(WDT_MODE);
    diag[0] = rd(MUX_0_7);    diag[1] = rd(MUX_33_39); diag[2] = rd(BOOT_FLAG);
    diag[3] = rd(UART + 0x0C); diag[4] = rd(UART + 0x4C); diag[5] = rd(SFC + 4);
    wr(WDT_MODE, (wdt_before & ~0xFF01u) | 0x2200u);           /* watchdog off */

    wr(SYST, 0); wr(SYST + 4, 0xFFFFFF); wr(SYST + 8, 0); wr(SYST, 5);
    light_set(1);
    wr(GPIO + 0xA4, LIGHT);
    wr(MUX_33_39, (rd(MUX_33_39) & ~0xF0u) | 0x80u);
    install();
    app_ok = check_image(APP_AT, APP_MAGIC) != 0;

    for (;;) {
        for (mode = 0; mode < 2; mode++) {
            serial_setup(mode);
            banner();
            for (k = 0; k < 6; k++) {                          /* 6 x 250 ms */
                light_set(!light);
                if (!packet(250)) continue;
                for (idle = 0; idle < 120; idle++) {           /* stay 30 s after the last packet */
                    if (packet(250)) idle = 0;
                    light_set(!light);
                }
                break;
            }
        }
        if (written) { restart(); continue; }                  /* never run from a stale cache */
        if (app_ok) {
            light_set(0);
            wr(SYST, 0);
            wr(WDT_MODE, (wdt_before & ~0xFF00u) | 0x2200u);
            start_app(XIP + APP_CODE);
        }
    }
}

#ifndef HOST_TEST
/* Runs from flash at 0x10079000: copy the rest to RAM, clear .bss, go. */
__attribute__((naked, used, section(".entry"))) void entry(void)
{
    __asm__ volatile(
        "cpsid i\n"
        "ldr r0, =0x2003FC00\n mov sp, r0\n"
        "ldr r0, =__ram_start\n ldr r1, =__ram_load\n ldr r2, =__ram_end\n"
        "1: cmp r0, r2\n bhs 2f\n ldr r3, [r1], #4\n str r3, [r0], #4\n b 1b\n"
        "2: ldr r2, =__bss_end\n movs r3, #0\n"
        "3: cmp r0, r2\n bhs 4f\n str r3, [r0], #4\n b 3b\n"
        "4: dsb\n isb\n ldr r0, =loader_main\n bx r0\n"
        ".ltorg\n");
}
#endif
