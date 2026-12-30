# How we got in

The Ghost was a closed box: its servers were switched off, there was no documentation, and nothing about it was meant
to be changed. This is how we opened it up, worked out how it ran, and reached the point where a new owner can replace
its firmware over Wi-Fi without ever opening it.

![The opened Ghost with a flash-memory clip on the board and a USB programmer on the right](pictures/teardown.jpg)

Above: the Ghost opened on the bench. A clip on the board reads the memory chip; the small red board on the right is the
USB programmer; the probe is a multimeter, used to find which pin is which.

## 1. Open it and read the memory

Four screws hold the shell. Inside is a MediaTek **MT7697** module (an Arm Cortex-M4 with Wi-Fi) and, next to it, a
separate **4 MB SPI flash** chip that holds everything the Ghost runs.

We clipped a cheap **CH341A** programmer onto that flash chip and read all 4 MB, without changing a byte. That copy was
our map. We never had to guess: we could see the bootloader, the firmware, and the small area where the Ghost keeps its
Wi-Fi details and serial number. The [hardware notes](hardware.md) list the pins and the layout we found.

We also soldered two wires to the board's serial pins and watched the Ghost's own console print as it started. Between the
memory copy and the console, the whole design came into view.

## 2. Find the weak point: the update check

The original Ghost kept itself up to date in the simplest possible way. On start, it fetched two files over **plain HTTP**
(no encryption, no signature):

```
http://d10u8i6su6clvi.cloudfront.net/latest/version.txt      the newest version number
http://d10u8i6su6clvi.cloudfront.net/latest/image.bin         the firmware itself
```

If `version.txt` named a version newer than its own, it downloaded `image.bin` and installed it. **Nothing checked that the
firmware came from Bungie.** There was no signature to forge and no certificate to match. Whoever answered that web address
decided what the Ghost would run. While Bungie ran the service this was invisible; once the service was gone, it was the way
back in.

## 3. Find the setup mode

Owners set the Ghost up over Wi-Fi. The small switch next to the micro-USB port counts how often the Ghost is turned off
and on again in quick succession, and the count chooses a mode:

- **3 times** — setup. The Ghost opens its own Wi-Fi, `GHOST_COMPANION`, and serves a page at `192.168.0.1` that asks for
  your network and a serial number.
- **5 times** — it tries to fetch an update straight away.
- **10 times** — a full reset to factory settings.

The serial-number box looked like a lock. It is not: the firmware only checks that the number is at most 8 digits long and
then stores it. **`00000000` is accepted**, which is why a lost sticker is no problem.

## 4. Put our own firmware on, without Bungie

Putting those three findings together, we could install our firmware the same way the Ghost expected an update — by being
the update service ourselves:

1. The PC opens a small Wi-Fi hotspot. In setup mode, the Ghost joins it looking for its update.
2. The PC answers the Ghost's request to `d10u8i6su6clvi.cloudfront.net` and, in place of Bungie's file, hands it **our**
   `image.bin`.
3. Because nothing is signed, the Ghost's bootloader accepts it and installs it. The original firmware is replaced.

That whole dance is what the Windows app does for you, start to finish. The flash clip from step 1 stays our safety net:
if an experiment ever leaves the Ghost unable to start, we can write a working image straight to the chip and bring it back.

## 5. Close the door behind us

The unsigned update was a gift to us, but left open it would let anyone on your network replace your Ghost's firmware. So
Ghostlight does **not** keep that behaviour. Our firmware:

- accepts an update over Wi-Fi only when it is **signed with a key that was made on your PC** and nowhere else, so only you
  can change it again;
- keeps a **recovery path over the serial pins**, so a broken firmware can always be replaced without a soldering iron;
- never calls out to anyone's servers. There is nothing to switch off this time.

So the same weakness that let us in is shut, and what replaces it is in your hands, not a company's. That is the whole point:
the Ghost outlives the service it was sold with, and you decide what it does next.
