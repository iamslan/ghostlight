# Questions and answers

**Destiny and questions:** [What can I ask?](destiny.md#what-you-can-ask) · [Can it hear me?](#can-it-hear-me) · [Is it an AI?](#is-it-an-ai)
**Your AI:** [Which assistants?](#which-ai-assistants-work-with-it) · [What leaves my PC?](#does-it-send-anything-to-the-internet)
**Setting it up:** [Which Ghost?](#which-ghost-does-this-work-with) · [Open it?](#do-i-have-to-open-it) · [Mac?](#can-i-use-a-mac-or-linux) · [Break it?](#can-i-break-it) · [Go back?](#can-i-go-back-to-the-original-software)
**Every day:** [PC always on?](#does-my-pc-have-to-stay-on) · [Bluetooth?](#is-it-a-bluetooth-speaker) · [Battery?](#does-it-run-on-a-battery) · [Too loud?](#can-i-silence-the-start-sound)
**Trouble:** [Not found](#the-app-does-not-find-my-ghost) · [Wi-Fi](#it-does-not-join-my-wi-fi) · [Sound breaks off](#the-sound-breaks-off) · [Lost key](#i-lost-my-key) · [Report a problem](#something-else-does-not-work)

## Setting it up

### Which Ghost does this work with?
The **Destiny 2 Ghost speaker from 2017**, the one that worked with Amazon Alexa. Toys and lamps that look like it have other
electronics inside and will not work.

### Do I have to open it?
No. You need a Windows PC with Wi-Fi, your phone, and about 15 minutes. [Install it](../README.md#install-it)

### Can I use a Mac or Linux?
Not for the app: installing needs a Windows 10 or 11 PC once. After that, Home Assistant works with the Ghost without any PC, and the
[Destiny 2 program](destiny.md#from-the-source-for-development) can be started from its source elsewhere, which we have tested less.

### Why does Windows warn me about the app?
Because it is not signed: a signature costs money every year. Choose *More info*, then *Run anyway*. You can also read the source and
[build it yourself](building.md).

### Why does it ask for permission during the installation?
It opens a small hotspot and answers the Ghost's request for an update. Windows only lets an administrator do that. The app puts
everything back at the end.

### I lost the sticker with the serial number.
Type `00000000`. The Ghost accepts it.

### Can I break it?
An update that breaks off changes nothing: the Ghost keeps the software it has. We tested the installation with the power cut at 72 different moments, on a
simulated Ghost, and it always came back. Your own programs can go wrong, and then the serial pins inside bring it back. You still
change your Ghost at your own risk.

### Can I go back to the original software?
No, unless you opened the Ghost and copied its memory first. The original service is gone, so it would not do much.

## Every day

### Does my PC have to stay on?
Only for what the PC does: speaking your texts, your AI assistants, Destiny 2, focus timer, reminders. Home Assistant talks to the Ghost
directly, without your PC.

### Where is the program? I closed its window.
It keeps running next to the clock. If you do not see its icon, click the small arrow there. One click opens the
[small panel](destiny.md#the-window-and-the-small-panel) for volume and a quick question. Two clicks open the window. To stop it,
right-click the icon and choose *Quit Ghostlight*.

### Can it hear me?
The speaker cannot: it has no microphone, and never had one. Your PC can. Press the microphone in the app, speak, and the Ghost answers aloud. Ctrl+Alt+G does the same in any program, and "Hey Ghost" too if you [turn it on](destiny.md#hey-ghost).
Your PC understands you by itself, and no sound leaves it. [How that works](destiny.md#ask-with-your-voice). You can also type, or use your phone or
[Home Assistant](home-assistant.md#talk-with-an-ai-in-character).

### Is it an AI?
Not by itself: it knows Destiny 2, the time and a few jobs, and answers those at once and for free. Give it a key from Anthropic and Claude
answers everything else, in its voice. It is off until you do. [What is sent and what it costs](destiny.md#answers-from-an-ai)

### Is it a Bluetooth speaker?
No. It plays what it is given over Wi-Fi: announcements, and music from an `http://` address or Home Assistant. It does not
replace your PC's speakers.

### Does it run on a battery?
No. It needs its micro USB cable.

### Which languages does it speak?
English, French, German and Spanish: the programs, the voice, and the questions you ask. It follows the language you choose in the app. With an AI in Home Assistant you can ask in any language.

### How do I get the natural voices?
In Ghostlight, open *Settings* and download them once (401 MB). There are five male and five female ones: *Hear it* lets you try each. They
are made on your PC, so your texts do not leave it. Without them, the Ghost uses the voices of Windows.

### It started talking by itself.
Now and then it tells you news from your game, or makes a short remark. *Settings* lets you choose how often, or never. It stays quiet at night.

### Can I turn its lights off, or choose them myself?
Yes, in *Settings*, *Lights*. *Automatic lights* is on at first: the eye breathes and blinks, and all three follow the voice. Turn it off and
each light has its own switch, brightness and effect. The Ghost remembers your choice without power.

### Is that the voice from the game?
No. The voice, the chirps and the drawings are our own. Nothing is taken from the game.

### How do I use it on my phone?
In Ghostlight on your PC, open *Settings* and point the phone's camera at the picture. The phone must be on your home Wi-Fi. The picture
contains a private code, so do not post it.

### How do I update it?
Open the app, choose *Update my Ghost*, then *Update now*. You see how far it is, and the app checks that the Ghost came back with the new
version.

### Can I silence the start sound?
It always plays at half volume, whatever the volume is set to. Mute the Ghost, with the speaker button in the small panel next to the clock or in Home Assistant, and it stays silent.

### Does it send anything to the internet?
The Ghost does not call any company's server. The program on your PC asks Bungie for Destiny 2, and Twitch if you enter a channel. If you
choose the natural voices or the microphone, what they need is downloaded once from Hugging Face. If you enter a key for [an AI](destiny.md#answers-from-an-ai),
questions the Ghost cannot answer itself go to Anthropic. *Count my Ghost* fetches one tiny file from GitHub, which counts how often that
happens. It is only sent when you click it, and says nothing about you. Your voice never does. What your [AI assistant](assistants.md) sends stays on your PC.

### Which AI assistants work with it?
Claude Code, Codex, Cursor, GitHub Copilot CLI and Google Antigravity, on the same PC as Ghostlight. One click connects each. [What each one can tell](assistants.md#connect-them)

## Trouble

### The installer stops at step 2.
Get the newest Ghostlight first: older versions stopped when Windows protected a file that is not even needed. If it still stops, pause your
antivirus for a few minutes, then choose *Try again*. Still nothing: choose *Report a problem* at the bottom left. Since 0.22.3 the file says what Windows refused.

### The installer stays on step 4.
Did you tap *Connect to Network* on the phone? Losing the Ghost's Wi-Fi after that is normal, and step 5 should follow within a minute or two.
If it does not:
1. Unplug the Ghost for ten seconds, then plug it in again. Nothing is installed before step 5, so this is safe. It helped one owner who had
   waited ten minutes.
2. Look at the grey line on that page. *Waiting for the Ghost…* means that it has not joined your PC: choose *Back to setup mode* and type the
   password again. *A phone seems to have joined* means that your phone is on the wrong network: it belongs on `GHOST_COMPANION`. *Something joined the hotspot* means that its request does not arrive: pause a VPN or an antivirus on the PC.
3. Still nothing: choose *Report a problem* at the bottom left and add the file to an issue on GitHub.

### Ghostlight opens in my browser instead of its own window.
Windows is missing its web component, *Microsoft Edge WebView2 Runtime*. Windows 11 has it; on an older Windows 10 you get it free
from Microsoft. Until then everything works in the browser.

### The app does not find my Ghost.
1. Is it plugged in? Its eye should be lit.
2. Give it a minute after you plug it in.
3. The PC must be on the same network. Guest networks usually keep devices apart.
4. Still nothing: type its address in Ghostlight, under *Settings*, *Something does not work?* Your router shows it.

What the lights mean: [the table](install.md#what-the-lights-say).

### It does not join my Wi-Fi.
It needs 2.4 GHz with WPA2. WPA3 alone does not work. Some new access points do not work either, even right next to the Ghost. A
separate 2.4 GHz network with a **very short name** can solve that. [Why, and which ones](install.md#which-wi-fi-works)

### I have a new router or mistyped the password.
Open the app and choose *Give it another Wi-Fi*. You do not have to open the Ghost.

### The sound breaks off.
The connection is weak. Move the Ghost closer to an access point. Your router's page shows which one it uses.

### I lost my key.
The key is on the PC that set the Ghost up: open the app there and choose *My key*. If no copy is left, your Ghost can make a new one:
choose *I lost my key* in the app and slide the Ghost's switch six times, as it shows you. You need the Ghost in your hands, so nobody can do
it from afar. [How it works](install.md#lost-every-copy)

### Something else does not work.
In Ghostlight, open *Settings*, *Something does not work?*, *Create a report file*. Then [open an issue](../../../issues/new/choose) and add the
file. Passwords, codes, names and addresses are taken out first, and it is a text file, so you can read it before you post it.

### May I sell Ghosts with this on them?
Not without permission. Using, changing and sharing it for noncommercial purposes is fine: see the [license](../LICENSE.md).
