# Installing

## The state of things

| Way | State |
|---|---|
| Opening the Ghost, once, with a flash clip and a serial adapter | Works (done on one Ghost) |
| Every update after that, over Wi-Fi | Worked twice; the sending was reworked in 0.11 and awaits its test on a real Ghost |
| Every update after that, over the serial pins | Works |
| Without opening it, through the original update system | Being built, **not proven**. Do not try it on a Ghost you cannot open |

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

## When something is wrong

- **"Wi-Fi chip stuck" in `info`:** unplug the Ghost for a few seconds. The chip has no other safe reset on this board.
- **The firmware does not start:** the loader listens on the serial pins at every start. Run `ghostflash.py flash ...`, then replug.
- **Back to the original:** `ghostflash.py restore YOUR_DUMP.bin` puts back the app area. It has not been tried on a real Ghost yet.
