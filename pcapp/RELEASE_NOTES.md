**Your Ghost talks about your game, and less about itself.** The Ghost's own firmware is unchanged (still 0.19.1), so your Ghost is not re-flashed: only the Windows app updates.

### New in 0.22.1
- **Stuck on step 4 of the installation?** After a while the installer now tells you to unplug the Ghost for ten seconds and plug it in again. A second owner waited ten minutes there, and that got it going. Thank you for telling us!
- The [questions and answers](https://github.com/iamslan/ghostlight/blob/main/docs/faq.md#the-installer-stays-on-step-4) say what else to try.

### New in 0.22.0
- **News from your game** in quiet moments: your last Crucible match, a postmaster that is almost full, weekly rewards you have not collected, a Guardian you have not played for a month, Xûr's last day, the coming reset. The postmaster and the rewards need you to sign in with Bungie.
- **A break** is suggested after three hours of play.
- **All its remarks are new:** 25 short ones instead of 49 long ones, without a joke at the end of each. A reader on Reddit told us that the old lines read like nonstop AI writing. That was fair: Claude wrote them, and they all used the same trick. We rewrote every one with Claude, plainer this time. Thank you for the feedback!

## New in 0.21.0
**Talk to your Ghost from anywhere, even in a game.**

- **Ctrl+Alt+G in any program:** the small panel next to the clock opens, your Ghost blips, and you speak. It shows the answer and closes by itself. Your game keeps the keyboard. Choose other keys in the settings, including macro keys F13 to F24.
- **"Hey Ghost", if you want it:** turn on "Always listen for its name" in the settings. The microphone then stays on; your PC looks for the name and forgets everything else at once. No sound leaves it. Off until you turn it on.
- **Ghost, Spectre, Geist, Espectro:** speak English, French, German or Spanish, and it answers in the same language.
- **A blip** from the Ghost tells you that it listens, also when you press the microphone in the app.
- **A new robot voice:** "Ghost" and "Deep" sound more like a small machine, and "Machine" is new. A new installation starts with the first female voice. Choose in the settings.
- **Choose your microphone** in the settings. If no sound comes from it, Ghostlight now says so, with its name.
- The Ghost always gets its voice compressed, a seventh of the size. That leaves more room for a weak moment of the Wi-Fi.
- **Fixed:** the switch for automatic lights could show "off" while your AI assistant was using the lights. Your choice was always kept; now the switch shows it.
- Understanding you takes far less work and memory from your PC.

## New in 0.20.0
**Your Ghost knows a lot more Destiny, and you can talk to it.**

### Destiny 2
- **Your Guardian:** rank, triumph score, career, Crucible record, raids finished, clan, your last game and the weapons you carry.
- **Your things** (after signing in with Bungie): vault, glimmer and bright dust, postmaster, weekly rewards, fireteam.
- **The week:** raid challenges, the season, and whether Trials of Osiris or the Iron Banner are on. It can tell you when they begin.
- **Legends:** "Tell me the legend of Thorn", and it reads from the game's own lore.

### Ask it anything
- **Your voice:** press the microphone and speak. Your PC understands you by itself; no sound leaves it. One download of 250 MB, when you first use it.
- **Answers from an AI, if you want them:** with your own key from Anthropic, Claude answers what the Ghost does not know. Off until you enter a key. Anthropic charges your account.
- "Have it say something" is gone. The box in the app and in the small panel now asks your Ghost.

### Fixed
- The page no longer runs off the side of a phone's screen.

### Install
New here? Download **`Ghostlight-0.22.1-windows.zip`**, unzip it, and open **`Ghostlight.exe`**: it walks you through putting Ghostlight on your Ghost over Wi-Fi.

Already running Ghostlight? The app offers this update itself (**Check for updates** in the tray), and applies it without touching your Ghost.

The zip carries the app, the companion, the licence, and a `Licenses` folder of third-party notices; `manifest.json` holds the SHA-256 the self-update verifies.

Code and docs: https://github.com/iamslan/ghostlight · PolyForm Noncommercial 1.0.0.
