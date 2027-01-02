<img src="docs/pictures/destiny.gif" alt="The Ghost speaker moves and lights up as it answers: &quot;Is Xûr here?&quot; — &quot;Xûr is here. He leaves Tuesday at 6 PM.&quot;" width="100%">

# Your Ghost is back, Guardian

[![Ghosts back to life](https://img.shields.io/github/downloads/iamslan/ghostlight/counter/counted.txt?displayAssetName=false&label=Ghosts%20back%20to%20life&color=4B68F0&style=for-the-badge)](https://github.com/iamslan/ghostlight/releases/tag/counter)

In 2017 Bungie sold a speaker in the shape of a Destiny 2 Ghost. It was made to talk about your Guardian. Then its service went away, and it
went silent. Ghostlight puts new software on it, over Wi-Fi, without a screwdriver. It knows your Destiny again, and it answers whatever else you ask.

[**See the real one talk**](docs/film/ghost-real.mp4) (15 seconds) · [Watch the film](docs/film/ghostlight.mp4) (65 seconds) · [Install it](#install-it) · [How we got in](docs/how-we-got-in.md) · [FAQ](docs/faq.md)

## It knows your Destiny

It asks Bungie, so it works whether you play on PC, PlayStation or Xbox. It answers aloud, in English, French, German or Spanish.

| Ask | It tells you |
|---|---|
| "How did my last game go?" | "Victory! 12 minutes, 9 kills, and not a single death. Impressive." |
| "Which raids have a challenge this week?" | this week's raids, the Nightfall, and whether Trials or the Iron Banner are on |
| "Tell me the legend of Thorn." | the story of a weapon, from the thousands of lore entries in the game |
| "What is my Guardian rank?" | your rank and your best ever, your triumph score, your power, your hours |
| "What are my career stats?" | "You have defeated 12480 enemies and died 611 times. I brought you back every time." |
| "What is at my postmaster?" | that, and your vault, glimmer, bright dust, weapons and waiting rewards |
| "Put on my raid loadout." | it does, in orbit or in the Tower |

**It follows your game.** It names the raid you walk into and tells you how it went when you come out. Its lights are calm in the Tower and red in a raid.
**It keeps the week.** It can tell you when the week resets, when Xûr lands, when Trials or the Iron Banner begin, and call you for raid night.

The reset and Xûr's visits need nothing. The rest needs a free key from Bungie, and your own gear needs you to sign in with them. [The Destiny 2 guide](docs/destiny.md)

<img src="docs/pictures/destiny-page.jpg" alt="The Destiny 2 page of Ghostlight: sixteen questions to click, from the weekly reset to your vault" width="100%">

## Ask it anything else

Type your question, press the microphone in the app, or press **Ctrl+Alt+G** in any program, even in a game, and say it. The Ghost blips when it listens.

- **It answers like an AI.** "How do I beat this boss?" "Why is the sky blue?" What the Ghost does not know itself, Claude answers in its place, in a few
  spoken sentences. It remembers what you just talked about and can look things up on the web.
- **Your choice, your key.** The AI is off until you enter your own key from Anthropic, who charge you for each answer. Only the questions your
  Ghost cannot answer itself are sent, as text. Or use [the AI you already have in Home Assistant](docs/home-assistant.md).
- **Your voice stays home.** Your PC writes down what you say by itself. No recording leaves it, and none is kept.

The speaker has no microphone, and never had one. It is your PC that listens: after you press the button or the keys, or all the
time if you turn on "Always listen for its name" and call "Hey Ghost". On your phone, use the microphone of its keyboard.

<img src="docs/pictures/page.jpg" alt="The Ghostlight window: the question When does Xûr arrive, the microphone button, and the answer" width="100%">

## It watches your AI work

<img src="docs/pictures/ghost.gif" alt="The Ghost speaker breathes, blinks red and speaks: Guardian, Claude needs your permission to go on" width="100%">

| | Your Ghost says | Its lights |
|---|---|---|
| **Your AI works** | with Claude, the step it is on | outer lights breathe |
| **It needs you** | "Guardian, Claude needs your permission to go on." | the red light blinks |
| **It is done** | "Guardian, Claude is done. All tests pass." | everything lights up |

One click connects **Claude Code**. **Codex, Cursor, GitHub Copilot CLI and Google Antigravity** work too. What they do stays on your
PC. This part needs no account and costs nothing. [How it works](docs/assistants.md)

## Good company on a desk

| | |
|---|---|
| **It has a voice** | Ten natural voices, made on your PC. What it says is never sent anywhere to be spoken. |
| **It feels alive** | Its eye breathes, blinks and follows each syllable. Now and then it tells you news from your game, or makes a short remark. You can turn that off. |
| **It helps you work** | Focus timer in light, reminders, cheers for your Twitch channel, lights that follow explosions and music. |
| **It joins your home** | Home Assistant finds it as an ESPHome device: one media player, three lights. Doorbell, laundry, or the AI you use there. |
| **It is yours** | Updates are signed with a key that only you have. The Ghost needs no company's server to run. |

The app runs quietly next to the clock. One click there gives you the volume and a quick question.

<img src="docs/pictures/panel.png" alt="The small panel next to the clock: volume, a question to ask, and the button that opens Ghostlight" width="354">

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

Then [connect your Destiny 2 account](docs/destiny.md), or add it to [Home Assistant](docs/home-assistant.md).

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
| [**Destiny 2 and your PC**](docs/destiny.md) | everything you can ask, your account, voice, AI answers, lights, focus, Twitch |
| [AI assistants](docs/assistants.md) | Claude Code, Codex, Cursor, Copilot, Antigravity |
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
natural voices are [Supertonic 3](https://huggingface.co/Supertone/supertonic-3) by Supertone: the app fetches them from there when you ask it to.
What you say is written down by [Whisper](https://huggingface.co/onnx-community/whisper-small) by OpenAI, fetched the same way. The drawing of the speaker is our own, but the design it
shows, Destiny and its Ghost belong to Bungie. You change your own device at your own risk.
