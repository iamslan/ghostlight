# Building the firmware

You need Python 3.9 or newer, MediaTek's **LinkIt SDK 4.6.2** and **GCC ARM Embedded 4.8.3 (2014q1)**. Neither is included here,
because they are not ours to share. The SDK's Wi-Fi libraries need exactly this old compiler.

```
set GHOST_SDK=C:\path\to\LinkIt_SDK_V4.6.2
set GHOST_GCC=C:\path\to\gcc-arm-none-eabi-4.8.3-2014q1
cd firmware
python build.py                                  # makes build/ghost.bin
python check.py %GHOST_GCC%\bin\arm-none-eabi-   # do this before every install
```

`check.py` looks at the finished image: does it fit, does it start where the loader jumps to, does it stay away from the
SDK functions that hang this board? `firmware/test/all.sh`, `apps/test_*.py` run on a PC
without a Ghost. `loader/test/` plays the recovery loader against a simulated flash chip and needs `GHOST_DUMP`, your own dump.

Do not replace the recovery loader unless you can open the Ghost and use a flash clip.

To send `build/ghost.bin` to your Ghost, use the Windows app (*Update my Ghost*, then *Use my own file*) or `tools/ghostota.py`: see [install.md](install.md).

## Making a Windows release

Most people never build this: they download the zip from the Releases page. To make that zip yourself:

```
python pcapp/release.py --build        # builds both programs, then zips them
```

It runs two builds and packs the result into `build/Ghostlight-<version>-windows.zip`:

- `pcapp/build.py` makes `Ghostlight.exe`, the installer that puts Ghostlight on a Ghost over Wi-Fi.
- `pcapp/companion_build.py` makes `GhostlightCompanion\`, the program that runs the Ghost from the PC.
- `pcapp/window_build.py`, which it calls, makes its window, tray icon and small panel. It needs Microsoft's `Microsoft.Web.WebView2` package
  in your NuGet folder. Keep the build in a short folder: past 260 characters Windows cannot load the window, and the browser opens instead.

Run the two builds yourself (leave off `--build`) when you only want to repack after a change. The zip also carries a plain-English readme, a `Third-party notices.txt`, and a `Licenses` folder.

The zip bundles third-party software — ffmpeg (GPLv3) to make the voice, WinDivert (LGPLv3) for the Wi-Fi setup, and ONNX Runtime, numpy and WebView2 for the neural voices and the window. `release.py` ships each one's licence in the `Licenses` folder (the texts live in [`pcapp/notices/`](../pcapp/notices/)); keep that folder up to date if you change a dependency. Everything else in the zip is Ghostlight's own code, under the licence in [LICENSE.md](../LICENSE.md). The zip itself is **not** in git.
