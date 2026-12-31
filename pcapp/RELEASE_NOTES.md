The first public release of **Ghostlight** — new firmware and software for the 2017 Destiny 2 Ghost speaker (MediaTek MT7697). It flashes over Wi-Fi, without opening the shell, and brings the speaker back as:

- **the voice and light of your AI** — Claude Code and other CLIs: it says the step it's on, blinks red when a tool needs permission, lights up when the run is done;
- **a Destiny 2 companion again** — resets, Xûr, the Nightfall, your power and your friends, through Bungie's API;
- **a Home Assistant device** — one media player and three lights (ESPHome).

Ten neural voices, made on your PC, in English, French, German and Spanish. Everything runs locally: no account, no cloud. Updates are signed with a key only you hold.

### What you need
A Ghost speaker, a Windows 10 or 11 PC with Wi-Fi, a phone, and about 15 minutes.

### Install
Download **`Ghostlight-0.19.1-windows.zip`** below, unzip it anywhere, and open **`Ghostlight.exe`**. It leads you through the five steps. Windows will warn that the app is unsigned — choose **More info → Run anyway**. This replaces the original firmware for good; the app cannot put it back.

### What's in the download
`Ghostlight.exe` (the installer/updater) and `GhostlightCompanion` (the PC program that runs the Ghost), a readme, the licence, and a `Licenses` folder with the full third-party notices (ffmpeg, WinDivert, ONNX Runtime, numpy, WebView2). `manifest.json` carries the SHA-256 of the zip, which the built-in self-update checks.

Code and docs: https://github.com/iamslan/ghostlight · PolyForm Noncommercial 1.0.0.
