/* A tiny program for the MT7697's factory boot code. After a full chip reset that code waits on the
 * serial port for a program (Xmodem, 115200) and runs it from RAM. This one starts the Ghost
 * from its flash, as a normal power-up does.
 *
 * Why it is needed: after a watchdog-type reset the factory code skips connecting the flash chip's pins,
 * but a full reset has just disconnected them. So it reads zeros and waits here. This program calls the
 * factory code's own routines to connect them. It only changes registers and RAM, never the flash contents. */
#include <stdint.h>
#define REG(a) (*(volatile uint32_t *)(a))
#define FACTORY_WAIT 0x0000054Du            /* the factory code's "wait for a program" */
void start(void);
__attribute__((section(".vectors"), used)) static void *const vectors[2] = { (void *)0x2003B000, (void *)start };
static void put(uint32_t c) { for (uint32_t n = 0; !(REG(0x83030014) & 0x20) && n < 100000; n++) { } REG(0x83030000) = c; }
static void text(const char *s) { while (*s) put((uint8_t)*s++); }
static void hex(uint32_t v) { put(' '); for (int i = 28; i >= 0; i -= 4) put((uint8_t)"0123456789abcdef"[v >> i & 15]); }
#define FACTORY(a) ((void (*)(void))((a) | 1u))
#define CONNECT_FLASH_PINS FACTORY(0x678)
#define WAKE_AND_SET_UP_FLASH FACTORY(0x10AC)
static void show(const char *what)
{
    text("\r\n[revive] "); text(what);
    hex(REG(0x81023020)); hex(REG(0x8102302C)); hex(REG(0x83070004)); hex(REG(0x83070008));
    hex(REG(0x830081B8)); hex(REG(0x8308003C)); hex(REG(0x83009174)); hex(REG(0x83009178)); hex(REG(0x8300917C));
    hex(REG(0x10000000)); hex(REG(0x10000004));
}
__attribute__((noreturn)) static void go(uint32_t sp, uint32_t pc)
{ __asm__ volatile("cpsid i\n dsb\n isb\n msr msp, %0\n bx %1\n" :: "r"(sp), "r"(pc)); for (;;) { } }
__attribute__((noreturn)) void start(void)
{
    uint32_t sp, pc;
    show("before");
    REG(0x8300917C) &= ~(1u << 16);         /* or the next restart would be a full reset again */
    CONNECT_FLASH_PINS(); WAKE_AND_SET_UP_FLASH();
    show("after ");
    sp = REG(0x10000000); pc = REG(0x10000004);
    if (sp > 0x20000000 && sp <= 0x20040000 && pc > 0x10000000 && pc < 0x10010000 && (pc & 1)) {
        text(" starting\r\n");
        while (!(REG(0x83030014) & 0x40)) { }
        go(sp, pc);
    }
    text(" flash not readable\r\n");
    go(0x0010F000, FACTORY_WAIT);
}
