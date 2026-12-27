# Flashing CatPlay (and rolling back to stock) — plan for review

**Status: REVIEW DRAFT. Nothing here has been run. No step writes to the chip until this plan is approved.**

Goal: replace the stock `suding` firmware with the open-source [CatPlay](https://github.com/catplay-labs/catplay) firmware for the Ingenic X1600 + AIC8800D80 (`AX1800M`) platform, using the same USB-boot recovery path proven in [docs/usb-boot-dump.md](usb-boot-dump.md), and be able to **restore the stock firmware** from the backup we already hold.

Unlike the dump (read-only), this **writes to NOR**. That is the real change in risk: a dump cannot brick the device; a flash can. Read "Recoverability" before deciding.

---

## What we already have going for us

- **Entry is proven.** The `submition.cgi` injection puts this exact unit into Ingenic USB boot mode (`a108:eaef`), and the RAM recovery boots with root SSH at `192.168.51.2`.
- **A full stock backup**: `dumps/flash-backup-20261226-171853.bin`, 16,777,216 bytes, sha256 `a5ace416b112ddd319b8564c7833dfda4ca6f4405be5a82b6d299df4bce53af3`. Includes bootloader, kernel, rootfs, and the `property`/`Keychains` user-data (your pairing).
- **A ready CatPlay image**: the bundle contains `x1600-aic8800d80.c2aflash` (full 16 MB image, includes its own bootloader) and `x1600-aic8800d80.c2aota` (OTA image).
- **No signing wall**: CatPlay flashes unsigned community images on this platform, and the stock OTA path has no signature check — so there is nothing blocking a custom image.

**Verified (2026-12-26):** `.c2aflash` is a raw full-NOR image — exactly 16,777,216 bytes, `0xFF`-padded tail, no container header, and its first bytes carry the same Ingenic SPL signature (`06 05 04 03 02 55 aa 55 aa …`) as our dump, with "X1600 flash SPL" at `0x5000` and a kernel/FIT after it. So `carlinkit_otalib flash` writes a raw 16 MiB NOR image verbatim, and **our stock dump is directly flashable for rollback** (same object class). The `.c2aota` image is a different, packaged format (12.3 MB, SPL behind a ~0x25000 header), i.e. the update-package route, not a raw image.

---

## Decision gates (settle these BEFORE any write)

1. **Vehicle / phone compatibility — checked 2026-12-26: amber, leaning green.** The target car (from the dump's user-data) is a **VAG car with an MIB2 head unit**, paired with a **recent iPhone**. CatPlay doesn't list this exact head unit explicitly, but lists two other VAG **MIB2** units — SEAT Leon (TechniSat MIB2) and Audi/Porsche (HARMAN MIB2) — as fully compatible, "Issues: None", no caveats; yours is the same MIB2 class with a different supplier. The dongle already does CarPlay in this car on stock firmware, and the OMKE project ran CarPlay on an Audi MIB with this same `suding` dongle. So **probably compatible, not guaranteed** — CatPlay warns some cars simply aren't detected. Confirm the iPhone is on **iOS 26+** before flashing. CarPlay Ultra is not supported (irrelevant here). If it turns out incompatible the failure is benign (no detection) and you roll back to the stock dump.
2. **Accept data loss.** A full flash wipes the stock firmware and your stored pairing/settings (`Client.privatekey`, `Keychains/default.keychain`, `property/*`). CarPlay will need to be re-paired. (We hold a copy in the dump, but it belongs to the stock stack, not CatPlay.)
3. **Accept the brick-recovery tradeoff.** The appeal of this dongle was "no case opening." Flashing changes that: the worst-case recovery (a bad bootloader write) can require opening the case (see Recoverability tier 3). If that's unacceptable, don't flash.
4. **Backups verified.** Re-check the stock dump's sha256 matches the value above before starting.

---

## Recoverability model

| Tier | Scenario | Recovery | Case open? |
|---|---|---|---|
| 1 | CatPlay boots but you want stock back | Re-enter recovery via CatPlay's `wizard.py --refresh` (USB vendor request) → flash the stock dump | No |
| 2 | CatPlay won't boot, but its bootloader is intact | Force recovery via the bootloader / `--refresh`; if unavailable, tier 3 | Usually no |
| 3 | Bootloader itself is corrupt (interrupted write) | Force the Ingenic BootROM to USB mode by **hardware** (pull an SPI-flash pin — CLK or DO — low at power-on), then recovery_fit → flash stock | **Yes** |
| — | Silicon | The mask BootROM cannot be damaged, so the device is never permanently dead | — |

Two independent rollback images exist: (a) our dump `flash-backup-20261226-171853.bin`, and (b) the **auto-backup** `flash.py --fw` takes of the live flash immediately before it writes (saved to the laptop as `backup_<timestamp>.bin`). Keep both.

**Mitigations that collapse the risk:**
- Flash from a laptop on **AC power**, dongle on a direct port (no hub), and **do not interrupt** the write.
- Use the **full `.c2aflash`** (not OTA) for the stock→CatPlay transition, and let `flash.py --fw` take its pre-write backup.
- Before trusting rollback, confirm the stock dump is directly flashable (Open questions) — ideally do a dry check, not discover it mid-crisis.

---

## Procedure — flash CatPlay

Prerequisites are identical to the dump (CatPlay bundle extracted, Python env with pyusb/paramiko/cryptography, run as root). Steps 1–2 are exactly the proven dump flow.

1. **Verify backups.** `sha256sum dumps/flash-backup-20261226-171853.bin` → must equal `a5ace416…`.
2. **Enter USB boot mode** (over the dongle Wi-Fi): `reboot2recovery.py --mode ultra_exploit --early-host 192.168.18.9`; confirm `a108:eaef`. (Gate: no device → stop.)
3. **Boot recovery into RAM**: `recovery_fit.py --tpl …u-boot-tpl.bin --kernel …recov.fitImage --proper …u-boot-proper.bin`; confirm SSH at `192.168.51.2`.
4. **Flash the full image** (this is the write):
   ```
   flash.py --host 192.168.51.2 --fw <bundle>/x1600-aic8800d80.c2aflash --backup-dir dumps/
   ```
   `--fw` makes `flash.py` first run `carlinkit_otalib backup` and pull a fresh `backup_<ts>.bin` to `dumps/`, then upload the image and run `carlinkit_otalib flash`, then reboot. **Do not pass `--ota` for the first install from stock.**
5. **First boot.** The dongle reboots into CatPlay (~30 s). Follow CatPlay's pairing/setup, then test CarPlay in the car.

## Procedure — roll back to stock

1. Enter recovery again: on CatPlay use `wizard.py --refresh` (vendor request) to reach USB boot; then `recovery_fit.py` as above for SSH at `192.168.51.2`. (If CatPlay won't boot, use the hardware BootROM trigger — tier 3.)
2. Upload and flash the stock image over SSH: `uploader.py` puts `dumps/flash-backup-20261226-171853.bin` at `/tmp/fw.bin`, then `carlinkit_otalib flash /tmp/fw.bin`, then reboot. (The raw dump is a valid full image — verified above.)
3. Reboot; confirm the stock `SmartDongle-CFE9` AP and web UI return. Re-pair CarPlay.

---

## Open questions — status

- **Is our raw dump directly flashable?** — **Resolved: yes.** `.c2aflash` is a raw 16 MiB NOR image (see "Verified" above); the dump is the same object class and flashes the same way.
- **OTA vs full image** — **Resolved:** use the full `.c2aflash` for stock→CatPlay; `.c2aota` is the packaged update route (different structure, 12.3 MB).
- **Does `carlinkit_otalib flash` write the bootloader region?** — **Resolved: yes.** The SPL sits at offset 0 of the raw image, so a full flash rewrites the bootloader. **Tier-3 risk is therefore real** — an interrupted write can corrupt the bootloader and force the hardware BootROM trigger (case opening). Flash on AC power, don't interrupt.
- **CatPlay car/iOS support for your vehicle** — **checked: probably compatible** (VAG MIB2 head unit — same class as the listed SEAT/Audi MIB2 units; dongle already works in-car on stock). Not an explicit listed match, so it's a good bet rather than a guarantee; failure mode is benign + reversible. Remaining action: confirm the iPhone is on iOS 26+. See decision gate 1.

---

## Recommendation

Technically this is very feasible and well cushioned (two rollback images + an unbrickable BootROM). The honest cost is: it writes to flash (real brick window), worst-case recovery may need opening the case, and it trades the known stock behaviour for CatPlay's. If the goal is specifically the mid-drive drops, consider analysing the stock `sdDongle`/`S32carplay_init` first — a smaller, reversible app-layer patch (OTA tar) may address it without a full replacement. If you want CatPlay for its own sake, close the four open questions above, then I can write a `flash_catplay.sh` + `restore_stock.sh` pair mirroring `scripts/dump_firmware_usbboot.sh`.

Nothing runs without explicit approval of a specific step.
