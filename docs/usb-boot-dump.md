# Ingenic USB-boot firmware dump — plan and result

**Status: DONE. Executed successfully on this unit on 2026-12-26 — produced a full 16 MB dump with nothing written to flash. The notes below are kept as the record; the reproducible script is [`scripts/dump_firmware_usbboot.sh`](../scripts/dump_firmware_usbboot.sh).**

## Result (2026-12-26)

It worked on the first try, and the pessimistic "unproven on `suding`" caveat below turned out to be wrong — the entry exploit does apply to this unit.

- **Entry:** `reboot2recovery.py --mode ultra_exploit --early-host 192.168.18.9` (over the dongle's Wi-Fi). The Ingenic recovery device `a108:eaef` appeared within ~1 s — **go/no-go gate passed**.
- **Recovery:** `recovery_fit.py` loaded TPL → DRAM → recovery kernel → U-Boot proper into RAM; root SSH came up at `192.168.51.2` over a USB-ethernet gadget.
- **Dump:** `carlinkit_otalib backup /tmp/backup.bin` → `backup completed!`; downloaded over SFTP. Size exactly **16,777,216 bytes**, sha256 `a5ace416b112ddd319b8564c7833dfda4ca6f4405be5a82b6d299df4bce53af3`. `cmp` confirmed it differs from CatPlay's `x1600-aic8800d80.c2aflash`, i.e. it is this unit's own flash, and the flash step was never run.
- **Contents** (binwalk): U-Boot at `0x0`; Linux 4.4.94 MIPS uImage at `0x20000` (built 2025-12-29, `/home/cxt/project/sdDongle_linux/`); SquashFS rootfs at `0x320000` (~9.5 MB); JFFS2 user-data from `0xCA25C4` to the end. Strings include `custom=suding`, `platform=AX1800M`, `sdDongle`, `NASmartDongle-CFE9`.
- **Restore:** power-cycle (unplug/replug USB) boots the untouched stock firmware normally.
- The dump is saved under `dumps/` (gitignored — the JFFS2 partition holds pairing keys and settings).

---

Goal: pull a full 16 MB copy of this adapter's SPI NOR flash over USB, **without opening the case** and **without writing anything to the flash**, by booting a recovery kernel entirely in RAM and reading the chip from there.

This adapts the community method from [ludwig-v discussion #230](https://github.com/ludwig-v/wireless-carplay-dongle-reverse-engineering/discussions/230) and the [catplay-labs](https://github.com/catplay-labs/catplay) toolchain, both written for **Carlinkit / VehiConn** units. Our unit is `suding` / `AX1800M`. The hardware matches (Ingenic X1600, 16 MB **SPI NOR** — confirmed in our boot log), and the firmware-level entry step, which this plan flagged as unproven on `suding`, turned out to work (see **Result** above).

The safe, no-surprises alternative remains the [SPI-clip read](hardware-dump.md#stage-2-spi-nor-with-a-programmer). This USB route trades the soldering/clip work for software risk.

---

## The core idea, and why dump-only is safe-ish

The X1600 has a **mask boot ROM** — burned in at manufacture, impossible to overwrite. When the chip enters USB boot mode, that ROM accepts a small bootloader (SPL) **into RAM** over USB, which then loads a recovery Linux kernel, also into RAM. None of this is written to the flash. So:

- **Reading** the flash from the RAM-booted recovery system changes nothing on the device.
- A wrong SPL or kernel that fails to run is expected to be recoverable by a **power-cycle**, because the boot ROM itself cannot be damaged. *(Expected from how these boot ROMs work; the sources do not state it explicitly for this exact unit, so treat it as high-confidence, not certain.)*
- The one genuinely dangerous operation is **writing** the flash (`carlinkit_otalib flash`, or the wizard's flash phase). **This plan never does that.**

So the dominant brick risk — a bad flash write — is designed out. What remains is mostly "it won't work," not "it bricks."

---

## Will it even work here? (decide before buying in)

The published entry triggers assume Carlinkit/VehiConn firmware:

- catplay's `wizard.py --preset carlinkit` expects the unit to broadcast a `VehiConn_*` hotspot and answer at factory IP **192.168.50.100**.
- Our unit broadcasts **`SmartDongle-CFE9`** and serves its web UI at **192.168.18.9**. We have **not** seen a `VehiConn` hotspot or a 192.168.50.100 factory mode.

This plan therefore expected the software entry to **likely fail on `suding`**. **It did not** — the `ultra_exploit` is a command injection against `submition.cgi`, which this firmware shares, so pointing `--early-host` at `192.168.18.9` was enough (see **Result**). The reasoning is kept for the record: had it failed, the only remaining way in would have been a **hardware trigger** (pulling an SPI-flash pin — e.g. CLK or DO — low at power-on), which means opening the case anyway, at which point the SPI-clip read is simpler.

catplay also states the flow "protects against bricking incompatible dongles — it just won't progress," and that "the product name alone is not enough"; a different AX1800 revision uses NAND and is unsupported. Ours is SPI NOR, so the right bundle is the NOR one, but compatibility is still not guaranteed.

**Go / no-go gate:** if we cannot get the unit into USB boot mode by software (no `a108:eaef` device appears), stop and switch to the SPI-clip route. Do not pursue a hardware trigger unless you've already decided to open the case.

---

## What you need

- A **Linux host** with a USB port (this laptop is fine).
- The catplay X1600 bundle: `x1600-aic8800d80.7z` from the [catplay releases](https://github.com/catplay-labs/catplay/releases/latest). It contains `tools/wizard.py`, the SPL `ax1800_spi_nor_burner_u-boot-spl.bin`, and the recovery kernel/initrd (`clk-mini-ultra-nor-recov.uzImage.bin`, `clk-mini-ultra-nor-recov.initrd.bin`).
- A `7z` extractor (`p7zip-full`) and Python with `pipx` (wizard.py declares its own deps via PEP 723), or `pip install paramiko pyusb` for the lower-level scripts.
- USB access to the Ingenic boot device `a108:eaef`: on Linux, a udev rule granting your user access is enough — the Creality Windows driver ZIP the threads mention is **not** needed on Linux.
- The adapter, on USB, **nothing else sharing the hub**.

Treat the downloaded bundle as untrusted: extract into its own empty directory, read `wizard.py` before running it, and run it with the device, not from inside the extracted dir as the working directory.

---

## Procedure (dump-only)

### 0. Preparation (no device risk)
1. Extract the bundle into an empty dir; read `tools/wizard.py` and confirm its flags (`--no-flash`, `--already-fel`, `--already-recov`, `--preset`, `--fw`, `--refresh`).
2. Add a udev rule for `a108:eaef`, re-plug nothing yet.
3. `lsusb` baseline (expect the adapter as `05ac:12a8`).

### 1. Enter USB boot mode — software attempt
4. With the adapter in its normal state, try the entry step, e.g. `wizard.py --preset carlinkit --no-flash` (and, if offered, the equivalent of `reboot2recovery.py`).
5. Watch `lsusb` for **`a108:eaef`** ("USB recovery device detected", "CPU info 'X1600'").
   - **If it never appears → STOP (go/no-go gate).** Software entry doesn't work on this unit. Power-cycle to return to normal; fall back to the SPI-clip read.

### 2. Load recovery into RAM
6. Let the wizard upload the SPL (`...spi_nor_burner...`, to `0x80001800`) and the recovery kernel/initrd, with **`--no-flash`** so it **stops after starting recovery** and does not touch the flash.
7. Confirm recovery is reachable over SSH at **192.168.51.2**.

### 3. Read the flash (no writes)
8. SSH to `192.168.51.2` and run the read only:
   ```
   carlinkit_otalib backup /tmp/backup.bin
   ```
   Expect `backup completed!`. `/tmp` is RAM — download it **before** power-cycling.
9. Download it to the host (scp or the tool's `--download`), then verify size is exactly **16,777,216** bytes.
10. **Do not run `carlinkit_otalib flash`. Do not pass `--fw`. Do not let the wizard proceed to its flash phase.** The read is finished.

### 4. Return to normal + verify
11. Power-cycle the adapter (unplug/replug). It boots its normal firmware from the untouched flash. Confirm CarPlay still works.
12. On the host: `sha256sum` the dump (twice if you can repeat the whole read, and compare); `binwalk backup.bin` to list contents. Store it under `dumps/` (gitignored) with the board/firmware notes.

---

## Brick-risk summary

| Step | Writes flash? | Risk | Recovery |
|---|---|---|---|
| Enter USB boot mode | No | Low — RAM/boot-ROM only | Power-cycle |
| Load SPL + recovery kernel | No | Low — RAM only | Power-cycle |
| `carlinkit_otalib backup` | No (read) | Low — worst case it errors | Power-cycle |
| `carlinkit_otalib flash` / wizard flash phase | **Yes** | **High — can brick** | **Not part of this plan; never run it** |

Residual risks even dump-only:
- **Won't progress** on a `suding` unit (most likely failure mode; not a brick).
- A mismatched recovery image that hangs — recoverable by power-cycle, assuming the boot-ROM property holds (high-confidence, not certain).
- Accidentally running a flash/write command. Mitigation: `--no-flash` always; never invoke `carlinkit_otalib flash`; never supply `--fw`.
- Power loss mid-read just aborts; nothing is persisted.

## What a dump gives you that we don't already have

We already hold the stock **application** layer (`ax_202610081657`, the `/usr/data/lib` tar). A full dump adds the **bootloader, kernel, rootfs, Wi-Fi firmware, and this unit's own settings/pairing data** — i.e. a true recovery image and the rest of the system for analysis.

## Recommendation

Given the entry step is unproven on `suding`, the realistic outcomes are "won't progress" or needing a hardware trigger (which means opening the case). If you're willing to open the case either way, the **SPI-clip read is the more predictable dump**. Pursue this USB route first only if you specifically want to avoid opening the case and accept it may simply not engage.

None of this runs without your explicit approval of a specific step.
