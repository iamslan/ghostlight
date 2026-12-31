<img src="brand/banner.svg" alt="Ghostlight, and the Ghost speaker: outer lights on both sides, the eye, and a small red light above it" width="100%">

**The 2017 Destiny 2 Ghost speaker lost its service. Ghostlight brings it back.**

It is new software that you install over Wi-Fi, without opening the speaker. Your Ghost plays sound, moves its three
lights to it, joins Home Assistant and answers questions about Destiny 2. And you can put your own programs on it.

[Install it](#install-it) · [What it does](#what-it-does) · [Write your own firmware](#write-your-own-firmware) · [Guides](#guides) · [FAQ](docs/faq.md)

## What it does

| | |
|---|---|
| **Speaker** | Plays music and announcements from any `http://` address: MP3, AAC, Ogg Vorbis, WAV. An announcement pauses the music. |
| **Three lights** | The outer lights, the eye and the red light, each dimmable, with effects. While the Ghost speaks, the eye follows each syllable and the outer lights swell with the sentence. |
| **Home Assistant** | Appears as an ESPHome device: one media player and three lights. Nothing to add. |
| **A voice** | An original, slightly metallic Ghost-like voice for any text, made on your PC. |
| **Destiny 2** | Ask about resets, Xûr, the Nightfall or your Guardian from your PC or phone. The Ghost answers aloud. |
| **Claude** | Start a task in Claude Code and walk away. The Ghost calls you when it is done or needs you, and its lights show it from across the room. |
| **Start sounds** | Original robotic chirps tell you that it wakes up, joined your Wi-Fi, or cannot reach it. |
| **Updates over Wi-Fi** | Signed with a key that only you have. If a firmware breaks, a recovery program inside takes a new one. |

The Ghost cannot hear you: like the original, which left listening to an Alexa device. You ask from a phone, a PC or Home Assistant.

**With the program on your PC**

- **In your game:** it names the raid you enter, tells you how it went, warns about a full postmaster and puts on a loadout when asked.
- **With Claude:** it calls you when Claude Code is done or needs you, so you can walk away. [How](docs/claude.md)
- **With your sound:** explosions and music move its lights.
- **At your desk:** a focus timer in light, reminders, raid nights, and cheers for your Twitch channel.
- **At home:** doorbell, laundry, the garage left open, and an AI that answers in character, through Home Assistant.

Open the app and choose **Open Ghostlight on this PC**: it runs quietly in the background, starts with Windows, and opens in its own window. Its icon next to the clock gives you volume, lights and a quick sentence in one click. No Python to install.

<img src="docs/pictures/panel.png" alt="The small panel next to the clock: volume, three lights, a sentence to say" width="354">

<img src="docs/pictures/page.jpg" alt="The Ghostlight window: the Ghost with its lights on the left, questions, speech, volume and focus timer on the right" width="100%">

## Install it

**You need** a 2017 Ghost speaker, a Windows 10 or 11 PC with Wi-Fi, a phone, and about 15 minutes.
Get `Ghostlight.exe` from [Releases](../../releases) and open it. It is not signed, so Windows asks first: *More info*, then *Run anyway*.

> This replaces the original software for good. The app cannot put it back.

| | |
|---|---|
| **1. Name your Wi-Fi**<br><br>The Ghost will live on this network. It needs 2.4 GHz with WPA2, which most routers offer under the same name. [Which Wi-Fi works?](docs/install.md#which-wi-fi-works) | <img src="docs/pictures/wifi.png" alt="The app asks for the name and password of your Wi-Fi" width="420"> |
| **2. Let the app prepare your PC**<br><br>It opens a small hotspot for the Ghost. Windows asks for permission: choose *Yes*. The app puts everything back at the end. | <img src="docs/pictures/prepare.png" alt="The app prepares the PC" width="420"> |
| **3. Wake the setup mode**<br><br>Quickly slide the small switch next to the Ghost's micro USB port 3 times. Off and back on counts as once. Your phone then sees a network called `GHOST_COMPANION`.<br><br>*Not there?* Slide it 10 times. This resets the Ghost to its factory settings, and the network comes back. | <img src="docs/pictures/wake.png" alt="Quickly slide the switch 3 times" width="420"> |
| **4. Connect the Ghost to your PC**<br><br>Join `GHOST_COMPANION` with the phone and open `192.168.0.1`. Choose `GHOSTLIGHT-INSTALL` and type the password that the app shows.<br><br>*Serial number:* the 8 digits on the sticker at the back. Sticker lost? Type `00000000`. | <img src="docs/pictures/connect.png" alt="The app shows the network and the password for the Ghost" width="420"> |
| **5. Wait**<br><br>The Ghost fetches its new software and restarts. The bar shows how far it is. Do not unplug it. | <img src="docs/pictures/update.png" alt="The Ghost is updating" width="420"> |
| **Done**<br><br>The app finds your Ghost on your Wi-Fi. Save a copy of its key, then choose *Open Ghostlight on this PC*. Only this key can change your Ghost later. | <img src="docs/pictures/done.png" alt="Your Ghost is back" width="420"> |

Then add it to [Home Assistant](docs/home-assistant.md) or start the [Destiny 2 program](docs/destiny.md).

**Mistyped the password, or bought a new router?** Choose *Give it another Wi-Fi* in the app. [What the lights say](docs/install.md#what-the-lights-say).

## Write your own firmware

Many ideas need no firmware at all. From any computer with Python:

```python
from ghostclient import Ghost                       # tools/ghostclient.py
with Ghost("192.168.1.50") as g:
    g.light("Red light", brightness=0.5, effect="Pulse")
    g.say("http://192.168.1.10:8000/hello.wav")     # the Ghost fetches it
```

To run code on the Ghost itself, write one function in C. Wi-Fi, sound, lights and updates are already there:

```c
#include "FreeRTOS.h"
#include "task.h"
#include "ghost.h"

void app_main(void)                                 // red light on while something plays
{
    for (;;) {
        lights[RED] = (light_t){ .on = player_state() != PLAYER_IDLE, .bright = 128 };
        vTaskDelay(pdMS_TO_TICKS(200));
    }
}
```

1. Set up the compiler: [docs/building.md](docs/building.md).
2. Build: `python build.py --app my_app.c` makes `build/ghost.bin`.
3. Open the Windows app, choose *Update my Ghost*, then *Use my own file*. It checks the file, sends it, and confirms that the Ghost runs it.

<img src="docs/pictures/firmware.png" alt="The app offers the update, or your own file" width="420">

[docs/apps.md](docs/apps.md) lists what your code can call, and the few rules that keep your Ghost recoverable.

## Guides

| | |
|---|---|
| [**Questions and answers**](docs/faq.md) | start here when something is unclear or does not work |
| [Installing](docs/install.md) | the app, the command line, the serial pins, and what to do when something is wrong |
| [Home Assistant](docs/home-assistant.md) | speech, lights, ready-made automations, and an AI in character |
| [Destiny 2](docs/destiny.md) | the PC program: your game, sound lights, focus, Twitch |
| [Claude](docs/claude.md) | your Ghost calls you when Claude is done or needs you |
| [Writing apps](docs/apps.md) and [building](docs/building.md) | for your own firmware |
| [How we got in](docs/how-we-got-in.md) | opening the Ghost, the unsigned update, how we replaced its firmware, and the Wi-Fi it refused to join |
| [Hardware](docs/hardware.md) | the pins, the memory and the chips, as we found them |

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md), copyright iamslan. You may use, change and share this for any
noncommercial purpose, if you pass on the license and the line that starts with `Required Notice:`. Selling it, or
devices that contain it, needs my permission. Because of that limit it is "source available", not open source.

Ghostlight is a fan project. It is not made, approved or supported by Bungie, MediaTek, Amazon or the maker of the
speaker. This repository contains none of their code or voices. The drawing of the speaker is our own, but the design it
shows, Destiny and its Ghost belong to Bungie. You change your own device at your own risk.
