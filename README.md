<picture><source media="(prefers-color-scheme: dark)" srcset="brand/logo-on-dark.svg"><img src="brand/logo-on-light.svg" alt="Ghostlight" width="420"></picture>

<img src="brand/ghost.svg" alt="The Ghost speaker: outer lights left and right, the eye, and a small red light above it" width="520">

New firmware for the 2017 Destiny 2 Ghost speaker, whose original service is gone. Your Ghost becomes a
Wi-Fi speaker with three lights, works with Home Assistant, and answers questions about Destiny 2.
It is also a base for writing your own firmware.

> **Early version.** It has run on one Ghost so far, and installing it still means opening the speaker once.
> Installing without opening works in a simulation, not yet on a real Ghost: see [docs/install.md](docs/install.md).

## What it does

| | |
|---|---|
| **Speaker** | Music and announcements from any `http://` address: MP3, AAC, Ogg Vorbis, WAV. An announcement pauses the music. |
| **Lights** | Inner, outer and red light, each dimmable, with effects. *Sound* makes them follow what is playing. While the Ghost speaks, the inner light follows each syllable and the outer lights swell with the sentence. |
| **Home Assistant** | Shows up as an ESPHome device: a media player and three lights. [How to](docs/home-assistant.md) |
| **Voice** | An original, slightly metallic Ghost-like voice for any text, made on your PC. |
| **Destiny 2** | Ask about resets, Xûr, the Nightfall or your Guardian from a web page. The Ghost answers aloud. [How to](docs/destiny.md) |
| **Updates** | Over Wi-Fi, signed with a key only you have, or over a serial cable. A recovery loader stays in place if firmware breaks. |

The Ghost has no usable microphone (the original relied on an Alexa device to listen), so you ask from a phone, a PC or Home Assistant.

## Start here

- [Install it](docs/install.md)
- [Write your own app](docs/apps.md) and [build the firmware](docs/building.md)
- [How the hardware works](docs/hardware.md)

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md), copyright iamslan. You may use, change and share this for any
noncommercial purpose, if you pass on the license and the line that starts with `Required Notice:`. Selling it, or
devices that contain it, needs my permission. Because of that limit it is "source available", not open source.

Ghostlight is a fan project. It is not made, approved or supported by Bungie, MediaTek, Amazon or the maker of the
speaker, and contains none of their code or voices. The drawing of the speaker is our own, but the design it shows, Destiny and its Ghost belong to Bungie. You change your own
device at your own risk.
