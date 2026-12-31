# Destiny 2 and the PC program

The simple way, with nothing to install: open **Ghostlight.exe** and choose **Open Ghostlight on this PC**. It puts a small
background program in place, starts it every time you sign in to Windows, opens its window, and adds a *Ghostlight*
shortcut to your Start menu. No Python, no ffmpeg — they travel inside it. It finds the Ghost on your network by itself.

### The window and the small panel

<img src="pictures/panel.png" alt="The small panel: volume with a mute button, a box for a sentence, and the button that opens Ghostlight" width="354">

The icon next to the clock is always there. It is pale while the Ghost is away and has a red dot when an AI assistant waits for you.

- **One click:** the small panel with volume, mute and a sentence to say. A ✓ means that the Ghost confirmed it.
- **Two clicks:** the full window. Closing it leaves the icon in place.
- **Right click:** stop the sound, start with Windows, or quit.

In the window, under *Settings*, you can turn *Start with Windows* off, or quit the program (*Something does not work?*). To use it
on your phone, point the phone's camera at the picture there. The picture carries a code: do not post it. Windows may ask whether other devices may reach the program; the Ghost must, to fetch what it says.

### From the source (for development)

```
python apps/server.py --ghost 192.168.1.50
```

Needs Python 3.9 or newer and `ffmpeg`. Voices come from Windows; elsewhere install `espeak-ng`, or `piper` with a voice file.
It prints a link for this PC and one for your phone.

## What you can ask

| Question | Needs |
|---|---|
| When is the weekly reset? The daily one? Is Xûr here? | nothing |
| What is Xûr selling? What's this week's Nightfall? | a Bungie API key |
| What's my power? How many hours have I played? | a Bungie API key and your Bungie name |
| Who is online? Put on my raid loadout. | also signing in with Bungie |
| Focus for 25 minutes. Remind me in ten minutes to check the oven. | nothing |
| Anything else | an [AI in Home Assistant](home-assistant.md#talk-with-an-ai-in-character) |

Ask in English, French, German or Spanish, whichever language Ghostlight is set to.

A key is free. The page explains it step by step: *Destiny 2*, *Connect your Destiny 2 account*.

## It follows your game

Turn on *Follow my Destiny 2 game*. It works for PC, PlayStation and Xbox, because it asks Bungie and never touches the game.

- **Arrivals:** it names the raid, dungeon or match, and the lights fit: calm in the Tower, red in a raid.
- **Debriefs:** time, kills and deaths, once Bungie has filed the report.
- **Between activities**, when signed in: a postmaster that is almost full, weekly rewards you have not collected.
- **Loadouts**, when signed in: by number or name. Bungie allows it in orbit, in social places and while you are offline.

Bungie does not share health, ammunition or kills while you play, so the Ghost does not know them either.

### Signing in

1. At bungie.net/en/Application choose OAuth client type *Confidential*, redirect URL `https://localhost/`, and tick the scopes to
   read your Destiny vault and inventory, to move or equip items, and to read your user data (for friends).
2. Copy the key, client_id and client_secret into Ghostlight (*Destiny 2*, *Connect your Destiny 2 account*), on the PC that runs Ghostlight. Choose *Save*, then *Sign in with Bungie*.
3. A window with Bungie's own page opens. Sign in and allow it; the window then closes by itself.
   In a browser, Bungie instead ends on a page that does not open. That is expected: copy its whole address into the box and choose *Finish*.

Never give anybody `apps/config.json` or that address. *Sign out* makes Ghostlight forget the pass.

## Lights follow this PC's sound

On Windows, explosions, music and films move the lights. Windows itself keeps a loudness meter and Ghostlight reads that number.
It records nothing, and works with every game.

## Focus, reminders and raid nights

The outer lights shrink as your focus time runs out, then the Ghost sends you on a break. Reminders survive a restart. A raid
night is a day and a time: the Ghost calls half an hour before and at the start and, when signed in, says which friends are there.

## Twitch

Enter your channel under *Settings*, *Twitch*. The Ghost celebrates subscriptions, gifts, raids and cheers, and reads messages that
start with `!ghost`, without links and at most one every 15 seconds. It reads the public chat, so it needs no Twitch account.
New followers do not appear in chat, so it cannot announce them.

*Tell me the news* announces the weekly reset (an hour before, and when it comes) and Xûr's arrival, except during `quiet` hours.

## Try it without a Ghost

```
python apps/fakeghost.py
python apps/server.py --ghost 127.0.0.1
```

## For other programs

`POST /api/say {"text": "...", "chime": true}`, `/api/ask {"text": "..."}`, `/api/light {"name": "Red light", "on": true,
"brightness": 0.5, "effect": "Sound"}`, `/api/volume {"level": 0.4}`, `/api/focus {"minutes": 25}`, `/api/stop {}`, all JSON. Programs on other devices
add the header `X-Ghostlight-Code`. `tools/ghostclient.py` talks to the Ghost directly, without this program.

## The voice

`apps/natural.py` reads aloud with [Supertonic 3](https://huggingface.co/Supertone/supertonic-3), on your PC and without a graphics card. The
model is Supertone's, under the OpenRAIL-M license; it is not in this repository, the app fetches it when you ask. Without it, the voices of
Windows are used. `apps/voice.py` then adds the character: a small metal body and a faint second voice. It is an original effect. Please do not add clones of the game's actors: those voices belong to real people.
