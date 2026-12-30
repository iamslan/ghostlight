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
SDK functions that hang this board? `firmware/test/all.sh`, `apps/test_server.py` and `apps/test_destiny.py` run on a PC
without a Ghost. `loader/test/` plays the recovery loader against a simulated flash chip and needs `GHOST_DUMP`, your own dump.

Do not replace the recovery loader unless you can open the Ghost and use a flash clip.

To send `build/ghost.bin` to your Ghost, use the Windows app ("Put firmware on my Ghost") or `tools/ghostota.py`: see [install.md](install.md).
