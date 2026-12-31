<img src="docs/pictures/ghost.gif" alt="The Ghost speaker breathes, blinks red and speaks: Guardian, Claude needs your permission to go on" width="100%">

# A 2017 toy that tells you when your AI is done

The Destiny 2 Ghost speaker lost its service and became a paperweight. Ghostlight puts new software on it, over Wi-Fi, without a
screwdriver. Now it watches **Claude Code** for you, speaks up when a task is done or needs you, and shows it in light from across the room.

[**Watch the film**](docs/film/ghostlight.mp4) (66 seconds, with its real chirps and voice) · [Install it](#install-it) · [How we got in](docs/how-we-got-in.md) · [FAQ](docs/faq.md)

## Start a task. Walk away.

| | Your Ghost says | Its lights |
|---|---|---|
| **Your AI works** | with Claude, the step it is on | outer lights breathe |
| **It needs you** | "Guardian, Claude needs your permission to go on." | the red light blinks |
| **It is done** | "Guardian, Claude is done. All tests pass." | everything lights up |

One click connects **Claude Code**. **Codex, Cursor, GitHub Copilot CLI and Google Antigravity** work too. What they do stays on your
PC: no account, no cloud, nothing to pay. [How it works](docs/assistants.md)

<img src="docs/pictures/claude.jpg" alt="The AI assistants page: Claude is working on step 3 of 5, with Codex, Cursor, Copilot and Antigravity below" width="100%">

## And it is still a Ghost

| | |
|---|---|
| **It has a voice** | Ten natural voices, made on your PC, in English, French, German and Spanish. Nothing you make it say goes to the internet. |
| **It feels alive** | Its eye breathes, blinks and follows each syllable. Now and then it tells you about its life. You can turn that off. |
| **It knows Destiny 2** | Resets, Xûr, the Nightfall, your power, your friends. It names the raid you enter, tells you how it went, warns about a full postmaster and puts on a loadout when asked. |
| **It lives at your desk** | Focus timer in light, reminders, raid nights, cheers for your Twitch channel, lights that follow explosions and music. |
| **It joins your home** | Home Assistant finds it as an ESPHome device: one media player, three lights. Doorbell, laundry, or an AI that answers in character. |
| **It is yours** | Updates are signed with a key that only you have. Nothing depends on a company's server any more. |

It cannot hear you: like the original, it has no working microphone. You ask from your PC, your phone or Home Assistant.

### Still your Ghost in Destiny

The part it was sold for in 2017, finally working — long after the servers went dark.

<img src="docs/pictures/destiny.jpg" alt="The Ghost and a phone: &quot;Is Xûr here?&quot; — &quot;Xûr is here. He leaves Tuesday at 6 PM.&quot;" width="100%">

- **It follows your game**, on any console or PC, through Bungie's own service. It names the raid or strike you walk into, and afterwards tells you how it went: *"Victory. Twelve minutes, nine kills, not a single death."*
- **It keeps the week for you**: the reset, when Xûr lands and leaves, the Nightfall, your power, the friends who are online, the rewards waiting at the Tower.
- **It sets the scene**: calm blue in the Tower, red in a raid. Ask it to equip a loadout by name or number, hands free, before you drop in.

The whole of it is in the [Destiny 2 guide](docs/destiny.md).

<img src="docs/pictures/page.jpg" alt="The Ghostlight window: on the left the Ghost, moving like the real one; on the right what Claude is doing, questions, speech and volume" width="100%">

The app runs quietly next to the clock. One click there gives you the volume and a quick message.

<img src="docs/pictures/panel.png" alt="The small panel next to the clock: volume, a sentence to say, and the button that opens Ghostlight" width="354">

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
| [**AI assistants**](docs/assistants.md) | Claude Code, Codex, Cursor, Copilot, Antigravity |
| [Destiny 2 and your PC](docs/destiny.md) | your game, sound lights, focus, Twitch |
| [Home Assistant](docs/home-assistant.md) | speech, lights, ready-made automations, and an AI in character |
| [Installing](docs/install.md) | the app, the command line, the serial pins, and what to do when something is wrong |
| [How we got in](docs/how-we-got-in.md) | opening the Ghost, the unsigned update, how we replaced its firmware, and the Wi-Fi it refused to join |
| [Hardware](docs/hardware.md) | the pins, the memory and the chips, as we found them |
| [Writing apps](docs/apps.md) and [building](docs/building.md) | for your own firmware |

**Something does not work?** In Ghostlight, open *Settings*, *Something does not work?*, *Create a report file*, and
[open an issue](../../issues/new/choose) with it. Passwords, codes, names and addresses are taken out first.

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md), copyright iamslan. You may use, change and share this for any
noncommercial purpose, if you pass on the license and the line that starts with `Required Notice:`. Selling it, or
devices that contain it, needs my permission. Because of that limit it is "source available", not open source.

Ghostlight is a fan project. It is not made, approved or supported by Bungie, Anthropic, MediaTek, Amazon or the maker of
the speaker. This repository contains none of their code or voices. The
natural voices are [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) by Supertone: the app fetches them from there when you ask it to. The drawing of the speaker is our own, but the design it
shows, Destiny and its Ghost belong to Bungie. You change your own device at your own risk.
