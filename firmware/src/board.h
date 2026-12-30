/* Ghost board support: what is wired where, and a safe start-up. */
#pragma once
#include <stdbool.h>
#include <stdint.h>

void board_init(void);              /* clocks, cache, pins, serial, watchdog */
void board_light(unsigned i, unsigned level);   /* light 0-2, brightness 0-255   */
void board_feed_watchdog(void);
void board_restart(void);           /* restart; the loader listens first      */
int  __io_putchar(int ch);           /* one byte out on the serial port      */
int  board_getchar(void);           /* next serial byte, or -1               */
