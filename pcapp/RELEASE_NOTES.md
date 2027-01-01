A maintenance release of the **Ghostlight** PC software. The Ghost's firmware is unchanged (still 0.19.1), so **your Ghost is not re-flashed** — only the Windows app updates.

### What changed
- **Safer self-update.** The updater now refuses any download it cannot verify against the release's published checksum, instead of ever running an unchecked program.
- **No needless re-flash.** A release that only changes the PC app no longer offers to re-flash a Ghost whose firmware is already current.
- **Steadier version checks**, so `0.19` and `0.19.0` are treated as the same.

### Install
New here? Download **`Ghostlight-0.19.2-windows.zip`**, unzip it, and open **`Ghostlight.exe`** — it walks you through putting Ghostlight on your Ghost over Wi-Fi.

Already running Ghostlight? The app offers this update itself (**Check for updates** in the tray), and applies it without touching your Ghost.

The zip carries the app, the companion, the licence, and a `Licenses` folder of third-party notices; `manifest.json` holds the SHA-256 the self-update verifies.

Code and docs: https://github.com/iamslan/ghostlight · PolyForm Noncommercial 1.0.0.
