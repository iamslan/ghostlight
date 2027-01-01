# Installing

| Way | You need |
|---|---|
| **The Windows app**, without opening the Ghost | a PC with Wi-Fi and a phone |
| The same from the command line | Python as well |
| The serial pins, inside the Ghost | a serial adapter, a flash clip the first time, and patience |

After that, every update goes over Wi-Fi.

## The Windows app

`Ghostlight.exe` needs only a PC with Windows 10 or 11 and Wi-Fi, and a phone. It opens the hotspot, says what to do on
each page, installs without opening the Ghost, and puts the PC back as it was. Later it updates the Ghost (*Update my Ghost*), sends it
your own `ghost.bin` (*Use my own file*) or gives it new Wi-Fi details (*Give it another Wi-Fi*). The [read me](../README.md#install-it) shows its pages.

- **There is no way back to the original firmware**, except with a dump made before (see below).
- `Ghostlight.exe --demo` shows every page with a pretend Ghost and changes nothing.
- The app is not signed, so Windows shows a blue warning at the first start: *More info*, then *Run anyway*.
- Build it with `python pcapp/build.py`, test it with `python pcapp/test/run.py`.
- **Waking the original firmware's setup mode:** the switch next to the micro USB port cuts the power,
  and the firmware counts starts that last less than two seconds. After three, it opens
  the network `GHOST_COMPANION`. Five start an update, ten reset it to its factory settings. A Ghost without a saved Wi-Fi opens
  `GHOST_COMPANION` by itself, so ten also help when three do not.
- **Step 4 does not move on?** Unplug the Ghost for ten seconds and plug it in again. [More](faq.md#the-installer-stays-on-step-4)
- **Lost the sticker with the serial number?** Type `00000000`. The original setup page accepts it as a test number, and the
  Ghost only stores it. Ghostlight does not use it.

The rest of this page is for those who open the Ghost or prefer the command line.

## Before anything else: make a dump

Read the whole 4 MB flash twice and compare the two files. Keep them: they are the only way back to the original
firmware. **Never share a dump.** It contains the names and passwords of the Wi-Fi networks your Ghost has known.

## Serial

3.3 V adapter, 115200 baud. Connect GND, TX and RX only. Never connect the adapter's VCC: the Ghost has its own power.

```
python tools/ghostflash.py info               # start this first, then plug the Ghost in
python tools/ghostflash.py flash firmware/build/ghost.bin
python tools/talk.py 1:info
```

`join` in the console connects the Ghost to your Wi-Fi. The password is stored on the Ghost unencrypted.

## Wi-Fi updates

```
python tools/ghostota.py pair                 # once, over serial: fetches this Ghost's update key
python tools/ghostota.py flash firmware/build/ghost.bin
```

The Ghost checks the key and a checksum, stores the new firmware next to the old one, and the loader swaps them at the
next start. A broken transfer changes nothing. `tools/ghost-key.json` lets its holder install any firmware: keep it private.

### Back up your key, and move it to a new PC

Only your key can change your Ghost's firmware over Wi-Fi, and it lives on the PC that set the Ghost up. In the app, open
**My key** to save a copy to a file, or to restore one on another PC — open that file and this PC can change your Ghost
again. The file (`ghostlight-key.txt`, or the tooling's `ghost-key.json`) is the key itself: keep it private, because
whoever holds it can replace your Ghost's firmware.

### Lost every copy?

Your Ghost can make a new key, for whoever holds it in their hands. In the app, choose *I lost my key* and follow it, or:

```
python tools/ghostota.py newkey
```

Then slide the Ghost's small switch off and on **six times**, leaving it on for about two seconds each time. The red light and the outer
lights take turns: for 15 minutes it hands out a new key, and the old one stops working. Nothing else is erased. This needs firmware 0.19
or newer. With a serial cable, `ghostota.py pair` reads the key that the Ghost already holds.

## Without opening it, from the command line

```
python install/install.py                     # Windows, on the Wi-Fi the Ghost will live on
```

The original firmware asks a web address for updates, over plain HTTP, and checks no signature. The PC opens a hotspot,
answers in place of that address, and offers our package. The Ghost's own updater installs it.

- The package holds the recovery loader, the firmware, your Wi-Fi details and a new update key. No original code is in it,
  and the bootloader and the Wi-Fi processor's firmware stay as they are.
- `install/test/end_to_end.py` runs all of this against the updater's real code (from the MediaTek SDK) and a copied flash:
  damaged packages are refused, and a power cut at any of 72 moments tested left a Ghost that works.
- **There is no way back without a dump**, and a closed Ghost cannot give you one.

## Which Wi-Fi works

The Ghost has a small Wi-Fi chip from before Wi-Fi 6.

- **2.4 GHz only.** It does not see 5 or 6 GHz. A network that offers them too, under the same name, is fine.
- **WPA2.** The mixed WPA2/WPA3 setting works. WPA3 alone does not.
- **Some newer access points do not work**, however close they are. Every access point announces each of its networks several
  times a second. The Ghost's Wi-Fi chip never joins a network whose announcement is longer than about 510 bytes. On one
  UniFi U6 Enterprise with software 8.8.16, it joined a network of 505 bytes and never one of 513, with the same settings.
  That model adds a long list of neighbouring networks. UniFi AC Pro (296 bytes) and U7 Pro XGS (297 to 405) work.

  What helps: a separate 2.4 GHz network with WPA2 only and a very short name, such as `iot`. Each letter less saves a byte.
  That can be just enough, and may stop being enough when the list of neighbours grows.

With several access points, the Ghost tries the strongest first and moves on when it gets no answer (firmware 0.16 or newer).
So it may end up on one that is far away. If sound or updates break off, move it closer to an access point that accepts it. With a
serial cable, it names each one it tries.

## The Ghost cannot reach its Wi-Fi

A mistyped password or a new router does not mean opening the Ghost. When its network stays away, it also looks for a
network called GHOSTLIGHT-SETUP, about every 3 minutes. Its password follows from the Ghost's update key, so only the owner can offer it.

```
python install/install.py rescue
```

**In a hurry?** Slide the small switch off and on three times, leaving it on for about two seconds each time. The Ghost
then looks only for GHOSTLIGHT-SETUP for 5 minutes (the eye and the outer lights take turns), and goes back to its own
Wi-Fi if nobody offers it. Nothing is erased. This needs firmware 0.15 or newer.

If the Ghost is still connected and you only want to move it: `python tools/ghostota.py wifi "New network"`.

## What the lights say

| Lights | Meaning |
|---|---|
| all three breathe together | starting |
| the eye breathes | joining your Wi-Fi |
| the outer lights sweep once | connected |
| the eye breathes, the red light blinks | it cannot reach your Wi-Fi, and keeps trying |
| the eye and the outer lights take turns | waiting for GHOSTLIGHT-SETUP |
| the red and the outer lights take turns | it offers a new key |
| the lights run in a circle | receiving an update: do not unplug it |
| the eye breathes slowly and blinks | all is well (*Automatic lights*) |
| all three follow the sound, red on the loud parts | it speaks or plays |
| the outer lights breathe | your AI assistant works |
| the red light blinks | your AI assistant needs you |
| a faint red glow | it is muted |

It also chirps: once when it wakes up, brightly when it joins your Wi-Fi, like a question when it waits for GHOSTLIGHT-SETUP, and
drooping when it cannot reach your Wi-Fi. These chirps always play at half volume. Mute the Ghost to silence them.

## When something is wrong

The [questions and answers](faq.md#trouble) cover the common cases. These are for those who use the command line:

- **"Wi-Fi chip stuck" in `info`:** unplug the Ghost for a few seconds. With a serial cable connected, `python tools/revive/revive.py` does the same without unplugging.
- **The firmware does not start:** the loader listens on the serial pins at every start. Run `ghostflash.py flash ...`, then replug.
- **Back to the original:** `ghostflash.py restore YOUR_DUMP.bin` puts back the app area.
