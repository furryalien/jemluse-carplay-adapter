# Hardware firmware dump plan

Goal: a verified copy of the BY969d's flash chip, without changing the adapter. **Not tried yet.** The adapter's boot log shows an Ingenic X1600 processor and a **16 MB SPI NOR** flash chip, so stage 2 is the route to use. The flash chip's exact model and voltage are still unknown; stage 1 must settle those.

Opening the case may damage it and will probably end any warranty or return. For the mid-drive drops alone, follow the [README troubleshooting plan](../README.md#troubleshooting-carplay-drops-mid-drive) first.

## Rules

- **Read only.** Never use an erase or write option (`-E`, `-w`, `erase`, `write`) at any stage.
- **One power source.** Never connect the adapter's USB and a flash programmer at the same time.
- **Check voltage first.** Many flash chips are 1.8 V. A 3.3 V or 5 V programmer can destroy them.
- **Stop if unsure** which chip or pin you are looking at.

## Stage 0: without opening it

1. `python3 scripts/check_firmware.py` lists the maker's update packages. One dated `20251204` may match the installed version.
2. Logs: done. They gave the processor, flash type and [partition layout](../README.md#chipset).

## Stage 1: open and identify

Needed: plastic pry tool, good light, phone camera or magnifier.

1. Unplug the adapter and let it cool. Pry gently along the seam; the case may be glued.
2. Photograph both sides of the board in focus, before touching anything else.
3. Record the markings on the largest chips, and any labelled pads (`TX`, `RX`, `GND`, `BOOT`, `FEL`).
4. Look up the flash chip's datasheet for its type, **supply voltage** and pin 1.

| Flash package | Likely type | Route |
|---|---|---|
| 8 legs (SOIC-8), marking like `25Q128` | SPI NOR | Stage 2 |
| 8 flat pads (WSON-8), no legs | SPI NOR or SPI NAND | NOR: stage 2 with a probe or desoldering. NAND: stage 3 |
| Large chip with hidden solder balls | eMMC or parallel NAND | Stage 3, or specialist help |
| No separate flash visible | Built into the processor package | Stage 3 |

## Stage 2: SPI NOR with a programmer

Needed: SPI programmer, SOIC-8 clip and multimeter. `flashrom` and `binwalk` are already installed on this laptop.

**CH341A warning:** many of these cheap programmers put 5 V on the data lines even when set to 3.3 V [1]. With nothing attached, measure the supply and data pins. Don't use it on a 3.3 V chip unless they all read about 3.3 V. A 1.8 V chip also needs a 1.8 V adapter that shifts the data lines as well as the supply.

1. Unplug the adapter from USB.
2. Fit the clip with its pin 1 wire on the chip's pin 1 (the dot), then plug in the programmer.
3. Preview the commands: `python3 scripts/dump_flash.py --dry-run`
4. Read the chip: `python3 scripts/dump_flash.py`

The script reads three times, which can take several minutes each. It only reports OK if every copy is identical and the size matches the chip. Results go to `dumps/`, which git ignores.

| Problem | Likely cause |
|---|---|
| Could not open the programmer | Not plugged in, or its jumper is in serial rather than SPI mode |
| No chip found | Clip seating, pin 1 reversed, or it is not SPI NOR |
| Several possible chips | Pass the name matching the chip's markings with `--chip` |
| Reads differ | Poor contact, or the processor is waking up and using the chip |
| Still failing | The chip may need to be removed to read it, which risks the board. Stop and reconsider. |

## Stage 3: other routes

Choose only after stage 1 identifies the processor.

**USB recovery mode.** Many processors can start in a USB loader, often by holding a pad or button while plugging in. Check with `lsusb`: if a different device appears instead of `05ac:12a8`, note its ID.

- This is an Ingenic X1600, so Allwinner tools such as `xfel` do not apply. No read-only Ingenic tool has been checked yet.
- Chip makers' own tools are often built for flashing and may erase by default, so avoid any without a clear read-only option.

**Serial console.** Find ground with the multimeter, and measure the TX pad's voltage before connecting a matching 3.3 V or 1.8 V USB serial adapter. Connect only ground and the board's TX at first, so you can only listen:

```bash
picocom -b 3000000 /dev/ttyUSB0
```

The boot log gives the console as `ttyS2` at 3,000,000 baud, which the USB serial adapter must support. The earlier boot loader stage may use another speed; try 115200 if it is garbled. Connect RX only if there is a prompt worth using.

## Stage 4: check and store

`dump_flash.py` has already checked the size, compared the reads and saved a `binwalk.txt` listing. For other routes, do those checks by hand.

The dump should be exactly 16,777,216 bytes.

1. To recheck later, run `sha256sum -c SHA256SUMS` inside the dump folder.
2. Keep a second copy elsewhere, with the board photos.
3. If binwalk recognised nothing, the contents may be encrypted.
4. To unpack a dump, work on a copy in an empty folder: `binwalk -e copy.bin`. Treat the extracted files as untrusted and don't run them. This laptop's binwalk package is 2.3.4, which includes the fix for a known extraction flaw (CVE-2022-4510), although the program still reports itself as 2.3.3.

Keep dumps private. They may hold pairing keys and phone details, and the firmware is the maker's copyrighted code.

A verified full dump is a possible recovery image, but restoring it is a separate, riskier job that this plan does not cover.

## Source

1. [OpenIPC: CH341A voltage fix](https://github.com/OpenIPC/wiki/blob/master/en/hardware-programmer-ch341a-voltage-fix.md) (seen in search results only)
