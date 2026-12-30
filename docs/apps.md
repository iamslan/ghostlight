# Writing your own app

There are two kinds, and most ideas need only the first.

## 1. On a PC, in Python

No firmware to build. `tools/ghostclient.py` needs only Python:

```python
from ghostclient import Ghost
with Ghost("192.168.1.50") as g:
    g.light("Red light", brightness=0.5, effect="Pulse")
    g.say("http://192.168.1.10:8000/hello.wav")     # the Ghost fetches it
    g.wait_idle()
```

Make speech with `voice.speak("Hello")` from `apps/voice.py`. For lights that follow a voice exactly, send WAV: 22050 Hz,
mono, 16 bit. With MP3 they follow it roughly.

## 2. On the Ghost, in C

Write a file with `void app_main(void)` and build it into the firmware:

```
python build.py --app examples/clock_glow.c
```

`#include "ghost.h"` gives you:

| | |
|---|---|
| `lights[INNER] = (light_t){ .on = true, .bright = 128, .fx = FX_SOUND };` | the lights: `OUTER`, `INNER`, `RED` |
| `level_now()` | loudness of the sound playing right now, 0 to 255 |
| `player_play(url, announcement)`, `player_stop()`, `player_state()`, `player_beep(hz, ms)` | sound |
| `wifi_address()` | 0 while there is no network; lwIP sockets work as usual |

Rules that keep your Ghost recoverable:

- Loop with `vTaskDelay()`. If the console task cannot run for 15 seconds, the watchdog restarts the Ghost.
- Do not touch GPIO 4, 5, 7, 24, 25 and 26: the firmware itself lives on that flash chip.
- Do not use the SDK's `hal_wdt_*` and `hal_sys_reboot`. They hang this board. Use `board_restart()`.
- About 80 KB of memory is free. Your app's task has 3 KB of stack; start another task if you need more.
