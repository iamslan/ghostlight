# The hardware

Found by examining one Ghost. No warranty that yours is the same.

- **Processor:** MediaTek MT7697 (Cortex-M4F, 192 MHz) with a separate Wi-Fi processor, and 4 MB of flash (GD25Q32).
- **Sound:** a VS1053-type decoder chip and an I2S amplifier. It decodes MP3, AAC, Ogg Vorbis and WAV, but not FLAC.
- **Switch:** next to the micro USB port. It cuts the power, so firmware can only notice it by counting starts.
- **Microphone:** a recording test returned nothing, and the original firmware contains no recording code.

| Pin | Use |
|---|---|
| GPIO 0, 33, 36 | lights: outer, inner, red (PWM 0, 34, 19) |
| GPIO 27, 32, 31, 30, 34 | sound chip: select, clock, data out, data in, ready |
| GPIO 2, 3 | second serial port |
| GPIO 37 | perhaps a button |
| GPIO 4, 5, 7, 24, 25, 26 | the flash chip: never drive these |

| Flash | |
|---|---|
| `0x000000` | original bootloader (kept) |
| `0x010000` | Wi-Fi processor's firmware (kept) |
| `0x079000` | our recovery loader |
| `0x07D000` | firmware: 512-byte header, code from `0x07D200` |
| `0x170000` | update received over Wi-Fi, waiting for the loader |
| `0x264000` | our settings, two copies |
| `0x266000` | the original update system's waiting area |
| `0x3F0000` | original settings (never touched) |

## Restarting

The plain CPU reset works. The SDK's whole-chip reset leaves this board stuck in the factory boot code until it is
unplugged. So the Wi-Fi processor keeps running through a restart, and if it hangs, only unplugging helps,
or a serial cable and `tools/revive/revive.py`.

Why it gets stuck: after a watchdog reset the factory code does not connect the flash chip's pins, but a whole-chip reset
has just disconnected them. It reads zeros instead of firmware and waits for a program over serial (Xmodem, 115200, unsigned,
loaded at 0x20000000). `revive.py` asks for the reset, then sends a 0.5 KB program that connects the pins and starts the
Ghost normally. It writes nothing to flash. Send nothing else meanwhile: on an unexpected byte the factory code stops
until the Ghost is unplugged.
