/* Ghost board support.
 *
 * Confirmed on hardware: lights are active-low on GPIO0 (outer), GPIO33 (inner)
 * and GPIO36 (red); the serial console is UART1 on GPIO2/3 at 115200.
 * GPIO4,5,7,24,25,26 belong to the flash chip and GPIO34/37 are inputs: never drive them.
 */
#include "board.h"
#include <stdio.h>
#include <stdlib.h>
#include "FreeRTOS.h"
#include "task.h"
#include "hal.h"
#include "syslog.h"
#include "top.h"
#include "mt7687.h"
#include "flash_map.h"
#include "memory_attribute.h"
#include "exception_handler.h"

/* Watchdog, driven directly. Do NOT use the SDK's hal_wdt_init/enable or hal_sys_reboot:
 * with external flash they turn the reset into an interrupt that pulls GPIO1 low and
 * waits forever for a reset circuit the Ghost does not have. */
#define WDT_MODE    (*(volatile uint32_t *)0x83080030)   /* key 0x22 in bits 8-15; bit3 = interrupt instead of reset; bit0 = on */
#define WDT_RESTART (*(volatile uint32_t *)0x83080038)
#define WDT_SWRST   (*(volatile uint32_t *)0x83080044)
#define RESET_SCOPE (*(volatile uint32_t *)0x8300917C)   /* bit16 = reset the Wi-Fi core too: must stay 0 */
void halWDTSetTimeout(uint16_t units_of_32ms);

static const struct { hal_gpio_pin_t pin; uint8_t gpio_mode, pwm_mode; hal_pwm_channel_t pwm; } light[3] = {
    { HAL_GPIO_0,  HAL_GPIO_0_GPIO0,   HAL_GPIO_0_PWM0,   HAL_PWM_0 },
    { HAL_GPIO_33, HAL_GPIO_33_GPIO33, HAL_GPIO_33_PWM34, HAL_PWM_34 },
    { HAL_GPIO_36, HAL_GPIO_36_GPIO36, HAL_GPIO_36_PWM19, HAL_PWM_19 },
};

/* Resets the CPU side only. Tested on the Ghost: Wi-Fi comes back fine after it.
 * Setting RESET_SCOPE bit16, as the SDK does, leaves this board stuck in the chip's
 * factory boot code ("CCCC", waiting for a serial download): see board_full_reset. */
void board_restart(void)
{
    __disable_irq();
    RESET_SCOPE &= ~(1u << 16);
    WDT_MODE = (WDT_MODE & ~0xFF09u) | 0x2200u;
    __DSB();
    WDT_SWRST = 0x1209;
    for (;;) { }
}

/* Resets the Wi-Fi core too: the cure when it hangs, short of unplugging. Needs a serial cable:
 * a full reset disconnects the flash chip's pins, and the factory boot code does not connect them
 * again. It then waits for tools/revive/revive.py, which must be the one to ask for this reset:
 * any other byte on the serial line makes the factory code stop for good, until a replug.
 * Tried without success: the processor's own reset (SYSRESETREQ) with the same scope loses the
 * pins too, and the bit that would make the factory code connect them (0x83009178) is read-only. */
void board_full_reset(void)
{
    vTaskDelay(100);
    __disable_irq();
    RESET_SCOPE |= 1u << 16;
    WDT_MODE = (WDT_MODE & ~0xFF09u) | 0x2200u;
    __DSB();
    WDT_SWRST = 0x1209;
    for (;;) { }
}

/* The SDK calls this after printing a crash report. */
void exception_reboot(void) { board_restart(); }

/* This firmware never writes the flash. The SDK would otherwise store crash dumps in it. */
hal_flash_status_t __wrap_hal_flash_write(uint32_t a, const uint8_t *d, uint32_t n)
{ (void)a; (void)d; (void)n; return HAL_FLASH_STATUS_ERROR; }
hal_flash_status_t __wrap_hal_flash_erase(uint32_t a, hal_flash_block_t b)
{ (void)a; (void)b; return HAL_FLASH_STATUS_ERROR; }

/* The SDK opens its log port at 921600; the Ghost's console is always 115200. */
hal_uart_status_t __real_hal_uart_init(hal_uart_port_t port, hal_uart_config_t *c);
hal_uart_status_t __wrap_hal_uart_init(hal_uart_port_t port, hal_uart_config_t *c)
{
    if (port == HAL_UART_0) c->baudrate = HAL_UART_BAUDRATE_115200;
    return __real_hal_uart_init(port, c);
}

int __io_putchar(int ch)
{
    if (ch == '\n') hal_uart_put_char(HAL_UART_0, '\r');
    hal_uart_put_char(HAL_UART_0, (char)ch);
    return ch;
}

int board_getchar(void)
{
    uint32_t c = hal_uart_get_char_unblocking(HAL_UART_0);
    return c > 0xFF ? -1 : (int)c;
}

/* Fully on and fully off are plain pin levels; in between the PWM hardware dims.
 * The square makes equal steps look equal to the eye. */
static uint32_t pwm_total;
void board_light(unsigned i, unsigned level)
{
    static uint16_t last[3] = { 999, 999, 999 };
    if (level == last[i]) return;
    last[i] = (uint16_t)level;
    if (level == 0 || level >= 255 || !pwm_total) {
        hal_gpio_set_output(light[i].pin, level ? HAL_GPIO_DATA_LOW : HAL_GPIO_DATA_HIGH);
        hal_pinmux_set_function(light[i].pin, light[i].gpio_mode);
    } else {
        hal_pwm_set_duty_cycle(light[i].pwm, pwm_total - pwm_total * (level * level + 255) / (255 * 255 + 255));
        hal_pinmux_set_function(light[i].pin, light[i].pwm_mode);
    }
}

void board_feed_watchdog(void) { WDT_RESTART = 0x1971; }

void board_init(void)
{
    top_xtal_init();
    cmnCpuClkConfigureTo192M();
    cmnSerialFlashClkConfTo64M();

    hal_cache_region_config_t code = { FLASH_BASE + CM4_CODE_BASE, CM4_CODE_LENGTH };
    hal_cache_init();
    hal_cache_set_size(HAL_CACHE_SIZE_32KB);
    hal_cache_region_config(HAL_CACHE_REGION_0, &code);
    hal_cache_region_enable(HAL_CACHE_REGION_0);
    for (int r = HAL_CACHE_REGION_1; r < HAL_CACHE_REGION_MAX; r++) hal_cache_region_disable((hal_cache_region_t)r);
    hal_cache_enable();

    for (int i = 0; i < 3; i++) hal_gpio_init(light[i].pin);
    for (unsigned i = 0; i < 3; i++) board_light(i, 0);  /* level first, then output enable */
    for (int i = 0; i < 3; i++) {
        hal_gpio_set_direction(light[i].pin, HAL_GPIO_DIRECTION_OUTPUT);
        hal_pinmux_set_function(light[i].pin, light[i].gpio_mode);
    }

    if (hal_pwm_init(HAL_PWM_CLOCK_2MHZ) == HAL_PWM_STATUS_OK)
        for (int i = 0; i < 3; i++) {
            hal_pwm_set_frequency(light[i].pwm, 1000, &pwm_total);
            hal_pwm_set_duty_cycle(light[i].pwm, pwm_total);
            hal_pwm_start(light[i].pwm);
        }

    hal_gpio_init(HAL_GPIO_2);
    hal_gpio_init(HAL_GPIO_3);
    hal_gpio_set_direction(HAL_GPIO_2, HAL_GPIO_DIRECTION_INPUT);
    hal_gpio_pull_up(HAL_GPIO_2);
    hal_pinmux_set_function(HAL_GPIO_2, HAL_GPIO_2_UART1_RX_CM4);
    hal_pinmux_set_function(HAL_GPIO_3, HAL_GPIO_3_UART1_TX_CM4);
    log_uart_init(HAL_UART_0);

    hal_flash_init();

    /* After a crash: short report, then restart. The SDK's default prints all of
     * memory, which is slow and could show a Wi-Fi password. */
    exception_dump_config(DISABLE_MEMDUMP_MAGIC);

    uint32_t seed;
    if (hal_trng_init() == HAL_TRNG_STATUS_OK && hal_trng_get_generated_random_number(&seed) == HAL_TRNG_STATUS_OK)
        srand(seed);

    /* If the firmware hangs for 15 s the Ghost restarts, and the loader gets its turn. */
    halWDTSetTimeout(15000 / 32);
    RESET_SCOPE &= ~(1u << 16);
    WDT_MODE = (WDT_MODE & ~0xFF09u) | 0x2201u;
}
