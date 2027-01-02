# Destiny 2 and the PC program

The simple way, with nothing to install: open **Ghostlight.exe** and choose **Open Ghostlight on this PC**. It puts a small
background program in place, starts it every time you sign in to Windows, opens its window, and adds a *Ghostlight*
shortcut to your Start menu. No Python, no ffmpeg — they travel inside it. It finds the Ghost on your network by itself.

### The window and the small panel

<img src="pictures/panel.png" alt="The small panel: volume with a mute button, a box for a question, and the button that opens Ghostlight" width="354">

The icon next to the clock is always there. It is pale while the Ghost is away and has a red dot when an AI assistant waits for you.

- **One click:** the small panel with volume, mute and a question to ask. The Ghost answers aloud.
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
| What should I do next? I'm lost. What changed? | a Bungie API key and your Bungie name |
| When is the weekly reset? The daily one? Is Xûr here? | nothing |
| What is Xûr selling? What's this week's Nightfall? Which raids have a challenge? Are Trials or the Iron Banner on? What season is it? | a Bungie API key |
| Tell me the legend of Thorn. | a Bungie API key |
| What's my power? My Guardian rank? My triumph score? How many hours have I played? | a Bungie API key and your Bungie name |
| What are my career stats? My Crucible record? How many raids have I finished? | the same |
| How did my last game go? What weapons do I carry? How is my clan? | the same |
| How full is my vault? How much glimmer do I have? What is at my postmaster? Any weekly rewards waiting? | also signing in with Bungie |
| Who is online? Who is in my fireteam? Put on my raid loadout. | also signing in with Bungie |
| Equip my strongest gear. My strongest weapons. My strongest gear, but keep my exotic. | also signing in with Bungie |
| Where is my Thorn? Bring me my Thorn. | also signing in with Bungie |
| How was my session? | a Bungie API key and your Bungie name |
| Focus for 25 minutes. Remind me in ten minutes to check the oven. | nothing |
| Anything else | [an AI](#answers-from-an-ai), with your own key or through Home Assistant |

Ask in English, French, German or Spanish, whichever language Ghostlight is set to.

A legend that is heard or written a little wrong is usually still found. Bungie only shows what your privacy settings there allow.

A key from Bungie is free. You enter two things, your Bungie name and the key. Only *signing in* needs more. On the page *Destiny 2*, click *Connect*:
a small window takes you through it.

## Back after years away

Ask *What should I do next?* or simply say *I'm lost*. The steps are the game's own: your Ghost looks up which ones you still need for your next Guardian Rank
and reads you the first. The page *Destiny 2* shows that step and what comes after it. Ask *What has changed?* for what is new since you left.

Turn on **Guide me while I play** and it tells you the next step when you are in orbit, and when you have finished one. Bungie can be a few minutes late.

## Ask with your voice

Press the microphone next to the question box, and speak. It stops by itself when you have finished. The first time, Ghostlight downloads what it needs
to understand you (250 MB).

Your PC writes down what you say with [Whisper small](https://huggingface.co/onnx-community/whisper-small) by OpenAI (Apache 2.0). The sound does not leave
it and is not kept. It listens in the language you chose in the app. Rare names may be written a little wrong: correct them and ask again.

The button is there only on the PC that runs Ghostlight: browsers give a microphone only to pages on the same device or with a certificate. On a phone, tap
the question box and use the microphone of the phone's own keyboard.

It uses the microphone that Windows uses. If it hears nothing, choose another one in the settings, under **Talk to it from anywhere**.

### From anywhere, even in a game

Press **Ctrl+Alt+G** in any program. The small panel next to the clock opens, your Ghost blips, and you speak. The panel shows the answer and closes by
itself. The program you are in keeps the keyboard. Press the keys again to say that you have finished. You can choose other keys in the settings, including
the macro keys F13 to F24 of gaming keyboards, or turn this off. A game that fills the whole screen by itself (exclusive full screen) can hide the panel;
you still hear the Ghost.

### "Hey Ghost"

Turn on **Always listen for its name** in the settings. It is off until you do. Then say "Ghost, is Xûr here?" in one go, or "Hey Ghost", wait for the
blip, and ask. Ghost, Spectre, Geist and Espectro all work, and you can speak English, French, German or Spanish: it answers in the language you spoke.

- The microphone stays on, and Windows shows that it is in use. Whenever somebody speaks near it, your PC writes the sentence down, looks for the name at
  its beginning, and forgets the rest at once. No sound leaves the PC, and nothing is written to disk.
- A question that follows the name is treated like one you typed. If you entered a key for [an AI](#answers-from-an-ai), it can go there as text.
- It uses three to four seconds of processor time, spread over several cores, for each sentence, and keeps about half a gigabyte of memory in use.
- It can miss its name, or hear it in a film. Say "Hey Ghost" rather than "Ghost" alone if that happens. While the Ghost speaks, it does not listen.

## Answers from an AI

The Ghost answers what it knows itself: Destiny 2, reminders, focus. For everything else you can give it an AI, in *Settings*, *Answers from an AI*, with a
key from [Anthropic](https://platform.claude.com/settings/keys). Without a key this is off and nothing is sent.

- **What is sent:** questions the Ghost cannot answer itself, and questions for advice ("how do I...", "what is the best..."), as text, with the last few
  questions and answers, the time, and the times of the resets and of Xûr. Not your Bungie account, and no sound.
- **What is not:** orders such as "turn off the light". They go to Home Assistant, or nowhere.
- **What it costs:** Anthropic charges your account for each answer, and for each web search. Set a limit in their console if you like.
- **What they keep:** the model used here, Claude Opus 5.6, requires Anthropic to keep requests for 30 days. If it declines a question, another Claude model may answer.
- **With Home Assistant connected**, its assistant is asked first, and the AI only when that has no answer. Questions for advice go to the AI directly.

An AI can be wrong, above all about a game that changes every week. It searches the web for that, and is told to say when it is not sure.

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

*Tell me the news* announces the weekly reset (an hour before, and when it comes), Xûr's arrival, and with a Bungie key the start of Trials of Osiris and the Iron Banner, except during `quiet` hours.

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
Windows are used. `apps/voice.py` then adds the character: a small metal body and faint copies of the voice beside it. It is an original effect. Please do not add clones of the game's actors: those voices belong to real people.
