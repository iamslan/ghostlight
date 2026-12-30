# Installing

## The state of things

| Way | State |
|---|---|
| Opening the Ghost, once, with a flash clip and a serial adapter | Works (done on one Ghost) |
| Every update after that, over Wi-Fi | Worked twice; the sending was reworked in 0.11 and awaits its test on a real Ghost |
| Every update after that, over the serial pins | Works |
| Without opening it, through the original update system | Works in a simulation with the original updater's own code, **not proven on a real Ghost**. Do not try it on a Ghost you cannot open |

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

## Without opening it (not proven yet)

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
- What a simulation cannot show: the timing and the hardware of a real Ghost, and originals with another firmware version.

## The Ghost cannot reach its Wi-Fi

A mistyped password or a new router does not mean opening the Ghost. When its network stays away, it also looks for a
network called GHOSTLIGHT-SETUP, about every 3 minutes. Its password follows from the Ghost's update key, so only the owner can offer it.

```
python install/install.py rescue
```

If the Ghost is still connected and you only want to move it: `python tools/ghostota.py wifi "New network"`.

## When something is wrong

- **"Wi-Fi chip stuck" in `info`:** unplug the Ghost for a few seconds. With a serial cable connected, `python tools/revive/revive.py` does the same without unplugging.
- **The firmware does not start:** the loader listens on the serial pins at every start. Run `ghostflash.py flash ...`, then replug.
- **Back to the original:** `ghostflash.py restore YOUR_DUMP.bin` puts back the app area. It has not been tried on a real Ghost yet.
