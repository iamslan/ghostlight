# Destiny 2 and the PC program

```
python apps/server.py --ghost 192.168.1.50
```

Needs Python 3.9 or newer and `ffmpeg`. Voices come from Windows; elsewhere install `espeak-ng`, or `piper` with a voice file.
It prints a link for this PC and one for your phone. The phone's link contains a code: do not post it.
Windows may ask whether other devices may reach the program. The Ghost must, to fetch what it says.

## What you can ask

| Question | Needs |
|---|---|
| When is the weekly reset? The daily one? Is Xûr here? | nothing |
| What is Xûr selling? What's this week's Nightfall? | a Bungie API key |
| What's my power? How many hours have I played? | a Bungie API key and your Bungie name |

A key is free: create an application at bungie.net/en/Application (OAuth: *Not Applicable*). Put it in `apps/config.json`
as `bungie_key`, and your name with its number as `bungie_name`, then restart the program. The answers that need a key
are tested with made-up data only so far.

*Speak up by itself* announces the weekly reset (an hour before, and when it comes) and Xûr's arrival, except during `quiet` hours.

## Try it without a Ghost

```
python apps/fakeghost.py
python apps/server.py --ghost 127.0.0.1
```

## For other programs

`POST /api/say {"text": "...", "chime": true}`, `/api/ask {"text": "..."}`, `/api/light {"name": "Red light", "on": true,
"brightness": 0.5, "effect": "Sound"}`, `/api/volume {"level": 0.4}`, `/api/stop {}`, all JSON. Programs on other devices
add the header `X-Ghostlight-Code`. `tools/ghostclient.py` talks to the Ghost directly, without this program.

## The voice

`apps/voice.py` turns text into speech and adds the character: a little higher and quicker, a small metal body, a faint
second voice. It is an original effect. Please do not add clones of the game's actors: those voices belong to real people.
