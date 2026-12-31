# Questions and answers

**Setting it up:** [Which Ghost?](#which-ghost-does-this-work-with) · [Open it?](#do-i-have-to-open-it) · [Mac?](#can-i-use-a-mac-or-linux) · [Break it?](#can-i-break-it) · [Go back?](#can-i-go-back-to-the-original-software)
**Every day:** [PC always on?](#does-my-pc-have-to-stay-on) · [Can it hear me?](#can-it-hear-me) · [Bluetooth?](#is-it-a-bluetooth-speaker) · [Battery?](#does-it-run-on-a-battery) · [Too loud?](#the-start-sound-is-too-loud)
**Trouble:** [Not found](#the-app-does-not-find-my-ghost) · [Wi-Fi](#it-does-not-join-my-wi-fi) · [Sound breaks off](#the-sound-breaks-off) · [Lost key](#i-lost-my-key)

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
Only for what the PC does: speaking your texts, Destiny 2, Claude, focus timer, reminders. Home Assistant talks to the Ghost
directly, without your PC.

### Where is the program? I closed its window.
It keeps running next to the clock. If you do not see its icon, click the small arrow there. One click opens the
[small panel](destiny.md#the-window-and-the-small-panel) for volume, lights and a quick sentence. Two clicks open the window. To stop it,
right-click the icon and choose *Quit Ghostlight*.

### Can it hear me?
No. You ask from the PC, your phone or [Home Assistant](home-assistant.md#talk-with-an-ai-in-character), and the Ghost answers aloud.

### Is it a Bluetooth speaker?
No. It plays what it is given over Wi-Fi: announcements, and music from an `http://` address or Home Assistant. It does not
replace your PC's speakers.

### Does it run on a battery?
No. It needs its micro USB cable.

### Which languages does it speak?
The programs come in English, French, German and Spanish. The Ghost reads English and French with a matching voice, if Windows has one.
Questions about Destiny 2 are in English. With an AI in Home Assistant you can ask in any language.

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
The Ghost does not call any company's server. The program on your PC asks Bungie for Destiny 2, and Twitch if you enter a channel. With
[Claude](claude.md), the events stay on your PC.

### Can the Ghost really call me when Claude is done?
Yes. One click connects it. [Your Ghost and Claude](claude.md)

## Trouble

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
The key is on the PC that set the Ghost up: open the app there and choose *My key*. If no copy is left, the Ghost keeps
working, but changing it needs the serial pins inside. So save a copy now.

### May I sell Ghosts with this on them?
Not without permission. Using, changing and sharing it for noncommercial purposes is fine: see the [license](../LICENSE.md).
