/* PC stand-in for the Ghost: runs the real loader.c against a simulated
 * GD25Q32, flash controller, UART and GPIO lines, reachable over TCP.
 * usage: sim flash.bin port [nohw] [verifyfail] ; exit 42 = reset, 43 = started firmware */
#include <winsock2.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
void loader_main(void);
static uint64_t cyc; static LARGE_INTEGER f0, t0;
static uint8_t flash[0x400000]; static FILE *ff; static SOCKET ls, cs = INVALID_SOCKET;
static uint32_t reg[0x400], mux = 0x78774477, mux2 = 0x88770888, sfc[8], pend[0x20], ies, out1 = 0xFFFFFFFF, lcr;
static uint8_t gp[256]; static int nohw, badflash, lossy, cut;
static uint8_t q[1 << 20]; static uint32_t qh, qt;          /* bytes from the PC, in flight */
static uint8_t fifo[16]; static uint32_t fn; static uint64_t arrive;
static int wel; static uint64_t busy;
static int txing, txn; static uint64_t txs; static uint32_t txv;
static uint8_t ob[4096]; static uint32_t on;
#define BYTE_CYC 3472
#define BITC 347.2
static void die(const char *m) { fprintf(stderr, "SIM VIOLATION: %s\n", m); fflush(stderr); exit(99); }
static void flush_out(void) { if (on && cs != INVALID_SOCKET) send(cs, (char *)ob, on, 0); on = 0; }
static void outb(uint32_t c) { ob[on++] = (uint8_t)c; if (on == sizeof ob) flush_out(); }
static void done(int code) { flush_out(); if (cs != INVALID_SOCKET) { shutdown(cs, SD_SEND); Sleep(50); closesocket(cs); } fclose(ff); exit(code); }
static void host(void)
{
    LARGE_INTEGER t; double real; int n; u_long nb = 1;
    flush_out();
    if (cs == INVALID_SOCKET) { cs = accept(ls, 0, 0); if (cs != INVALID_SOCKET) { int one = 1; ioctlsocket(cs, FIONBIO, &nb); setsockopt(cs, IPPROTO_TCP, 1, (char *)&one, 4); } }
    else { char b[8192]; n = recv(cs, b, sizeof b, 0);
        if (n == 0) { closesocket(cs); cs = INVALID_SOCKET; }
        for (int i = 0; i < n; i++) { if (qh == qt && arrive < cyc) arrive = cyc; q[qt++ & 0xFFFFF] = b[i]; } }
    QueryPerformanceCounter(&t); real = (double)(t.QuadPart - t0.QuadPart) / f0.QuadPart * 40e6;
    if ((double)cyc > real + 80000 && qh == qt) Sleep(1);
}
static int hw_on(void) { return !nohw && ((mux >> 8) & 0xFF) == 0x77; }
static void step(void)
{
    static uint32_t k;
    cyc += 6;
    if (!(++k & 1023)) host();
    if (hw_on()) while (qh != qt && cyc >= arrive + BYTE_CYC) {
        if (fn == 16) { if (!lossy) die("UART overrun"); qh++; arrive += BYTE_CYC; continue; }  /* real UART drops it */
        fifo[fn++] = q[qh++ & 0xFFFFF]; arrive += BYTE_CYC; }
    if (txing && cyc >= txs + (uint64_t)((txn + 0.5) * BITC)) {
        uint32_t l = (out1 >> 3) & 1;
        if (txn == 0) { if (l) txing = 0; } else if (txn <= 8) txv |= l << (txn - 1);
        else { if (!l) die("bad stop bit"); outb(txv); txing = 0; }
        txn++; }
}
static uint32_t din(void)
{
    uint32_t v = 0xFFFFFFFF; uint64_t e; int b;
    if (((mux >> 8) & 0xF) != 8 || qh == qt || cyc < arrive || !(ies & 4)) return v;
    e = cyc - arrive; b = (int)(e / BITC);
    if (b >= 10) { arrive += BYTE_CYC; qh++; return qh == qt ? v : din(); }
    b = b == 0 ? 0 : b == 9 ? 1 : (q[qh & 0xFFFFF] >> (b - 1)) & 1;
    return b ? v : v & ~4u;
}
static void persist(uint32_t a, uint32_t n) { fseek(ff, a, SEEK_SET); fwrite(flash + a, 1, n, ff); fflush(ff); }
static void trigger(void)
{
    uint32_t n = sfc[4], r = sfc[5], a = gp[1] << 16 | gp[2] << 8 | gp[3], i; uint8_t c = gp[0];
    if (n + r > 160) die("GPRAM overflow");
    if (!(sfc[0] & 8)) die("trigger without MAC_EN");
    if (cyc < busy && c != 5) die("command while flash busy");
    cyc += (n + r) * 8;
    if (c == 5) gp[n] = (cyc < busy ? 1 : 0) | (wel ? 2 : 0);
    else if (c == 0x9F) { gp[n] = 0xC8; gp[n + 1] = 0x40; gp[n + 2] = 0x16; }
    else if (c == 3) for (i = 0; i < r; i++) gp[n + i] = flash[(a + i) & 0x3FFFFF];
    else if (c == 6) wel = 1;
    else if (c == 0x20 || c == 2) {
        if (!wel) die("erase/program without write enable");
        if (a < 0x79000 || a >= 0x266000) die("write outside the app area");
        wel = 0;
        if (cut && !--cut) {                                   /* power fails halfway through this command */
            if (c == 0x20) { a &= ~4095u; for (i = 0; i < 4096; i++) flash[a + i] |= (uint8_t)(rand() | (i & 1 ? 0xFF : 0)); persist(a, 4096); }
            else { for (i = 4; i < 4 + (n - 4) / 2; i++) flash[a + i - 4] &= gp[i]; persist(a & ~255u, 256); }
            fclose(ff); exit(44); }
        if (c == 0x20) { a &= ~4095u; memset(flash + a, 0xFF, 4096); persist(a, 4096); busy = cyc + 2000000; }
        else { for (i = 4; i < n; i++) { uint32_t x = (a & ~255u) | ((a + i - 4) & 255); flash[x] &= gp[i]; }
               if (badflash && !--badflash) flash[a] ^= 0x10;
               persist(a & ~255u, 256); busy = cyc + 20000; } }
    else die("unknown flash command");
}
uint32_t rdb(uint32_t a)
{
    step();
    if (a >= 0x10000000 && a < 0x10400000) return flash[a - 0x10000000];
    if (a >= 0x83070800 && a < 0x830708A0) return gp[a - 0x83070800];
    die("bad byte read"); return 0;
}
uint32_t rd(uint32_t a)
{
    step();
    switch (a) {
    case 0xE000E018: return (0u - (uint32_t)cyc) & 0xFFFFFF;
    case 0x81023020: return mux; case 0x81023030: return mux2;
    case 0x8300C334: return 0x80000000;
    case 0x8300B0C0: return din(); case 0x8300B100: return ies;
    case 0x83030014: return 0x60 | (hw_on() && fn ? 1 : 0);
    case 0x83030000: { uint32_t v = fifo[0]; if (!fn) die("read empty FIFO"); fn--; memmove(fifo, fifo + 1, 15); return v; }
    case 0x8303000C: return lcr;
    case 0x83070000: return sfc[0] | 2;
    }
    if (a > 0x83070000 && a < 0x83070020) return sfc[(a & 31) / 4];
    return 0;
}
void wr(uint32_t a, uint32_t v)
{
    step();
    if (a >= 0x83070800 && a < 0x830708A0) { memcpy(gp + (a - 0x83070800), &v, 4); return; }
    if (a >= 0x83070000 && a < 0x83070020) { uint32_t i = (a & 31) / 4; uint32_t was = sfc[i]; sfc[i] = v; if (!i && (v & 4) && !(was & 4)) trigger(); return; }
    switch (a) {
    case 0x81023020: if ((v ^ mux) & 0xFFFF00FF) die("changed an unrelated pin"); if ((v ^ mux) & 0xFF00) { fn = 0; txing = 0; } mux = v; return;
    case 0x81023030: if ((v ^ mux2) & ~0xF0u) die("changed an unrelated pin"); mux2 = v; return;
    case 0x8300B064: out1 |= v; return;
    case 0x8300B068: if ((v & 8) && (out1 & 8) && !txing && ((mux >> 12) & 15) == 8) { txing = 1; txn = 0; txs = cyc; txv = 0; } out1 &= ~v; return;
    case 0x8300B100: ies = v; return;
    case 0x8303000C: lcr = v; return;
    case 0x83030000: if (!(lcr & 0x80) && hw_on()) { outb(v); cyc += BYTE_CYC; } return;
    case 0x83080044: if (v == 0x1209) done(42); return;
    }
}
void start_app(uint32_t e) { if (e != 0x1007D200) die("wrong entry"); done(43); }
int main(int c, char **v)
{
    WSADATA w; struct sockaddr_in s = { 0 }; u_long nb = 1;
    for (int i = 3; i < c; i++) { if (!strcmp(v[i], "nohw")) nohw = 1; if (!strcmp(v[i], "lossy")) lossy = 1; if (!strcmp(v[i], "badflash")) badflash = 40; if (!strncmp(v[i], "cut", 3)) cut = atoi(v[i] + 3); }
    ff = fopen(v[1], "r+b"); if (!ff || fread(flash, 1, sizeof flash, ff) != sizeof flash) return 98;
    WSAStartup(0x202, &w); ls = socket(AF_INET, SOCK_STREAM, 0);
    s.sin_family = AF_INET; s.sin_port = htons((u_short)atoi(v[2])); s.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
    if (bind(ls, (struct sockaddr *)&s, sizeof s) || listen(ls, 1)) return 97;
    ioctlsocket(ls, FIONBIO, &nb);
    QueryPerformanceFrequency(&f0); QueryPerformanceCounter(&t0);
    loader_main();
}
