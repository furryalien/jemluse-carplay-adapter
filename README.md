# Jemluse BY969d wireless CarPlay adapter

Research notes, captured 26 December 2026. The model name comes from the owner; the device never reports "Jemluse" or "BY969d" in anything captured here.

## Quick reference

| | |
|---|---|
| Wi-Fi / Bluetooth name | `SmartDongle-CFE9` (last four digits of the Bluetooth address) |
| Wi-Fi password | `12345678` (default, confirmed working) |
| Settings page | `http://192.168.18.9` (type the `http://`) |
| System version | `202512290958C` |
| Protocol version | `20251204172451` |
| Wi-Fi address | `CC:C4:B2:04:3C:82`, 5 GHz, channel 48, WPA2 |
| Bluetooth address | `02:95:EE:7A:CF:E9` |
| Wi-Fi address block owner | Shenzhen Trolink Technology Co., Ltd. [1] |
| Platform code | `AX1800M` |
| Customer code | `suding` |
| Processor | Ingenic X1600 family, 64 MB memory |
| Wi-Fi/Bluetooth chip | AIC8800D80 |
| Storage | 16 MB SPI NOR flash |

## What it is

A USB dongle that turns a car's wired CarPlay into wireless. To the car it pretends to be a wired iPhone; the real iPhone connects to it over Wi-Fi, after Bluetooth pairing.

- **USB identity:** `05ac:12a8`, "Apple Inc. / iPhone", revision `10.01`. The revision matches the iPhone 8 numbering, so it was probably copied from one.
- **Signs it is not an iPhone:** `usbmuxd` dropped it immediately, the tethering interface failed with error -32, its serial has the wrong format, and its descriptors say self-powered while its live status says bus-powered.
- **Open ports:** 80 (`lighttpd/1.4.76`, settings page) and 51466 (`AirTunes/320.17.6`, AirPlay). Of the other TCP ports, 65,500 refused and 33 timed out.
- **Build date:** the system version reads as 29 Dec 2025, 09:58. The page file is dated 02:06 GMT that day, which is 10:06 in China, so the version looks like a China-time build stamp.

### Who makes it

Most likely **Shenzhen Suding Technology**, sold under brands such as Jemluse. Hardware may come from **Shenzhen Trolink**.

- **Suding:** the adapter reports its customer code as `suding`. Shenzhen Suding Technology Co., Ltd. is a real company in Bao'an District, Shenzhen, with FCC approval for a "car dongle", the DGSD112 [8]. No FCC entry for a BY969 was found under its code, `2BD3L` [9].
- **Trolink:** owns this unit's Wi-Fi address block [1], and sells several CarPlay adapters listed with "CPU: AX1800" [10], close to this unit's `AX1800M`. None is labelled BY969.
- **Other brands:** a retail listing shows model BY969D under the brand MYCRITEE [2]. A generic "Wireless CarPlay Adapter" manual matches this unit's network naming, password and settings address [3].

The roles are inferred: "customer" suggests Suding ordered the product and someone else wrote the firmware.

### Chipset

From the adapter's own boot log, collected 26 December 2026:

- **Processor:** Ingenic X1600 family, single core at 1.1 GHz, 64 MB memory. That amount matches the X1600E [12]. The firmware calls the machine "Ax1800", which is where `AX1800M` comes from.
- **Wi-Fi/Bluetooth:** AIC8800D80. It runs as Wi-Fi 5; the log shows Wi-Fi 6 off, so "AX1800" is not a Wi-Fi 6 rating here.
- **System:** Linux 4.4.94, built 29 December 2025, 10:06 China time.
- **Storage:** 16 MB SPI NOR flash:

| Start | End | Partition |
|---|---|---|
| `0x000000` | `0x020000` | uboot |
| `0x020000` | `0x320000` | kernel |
| `0x320000` | `0xca0000` | rootfs (squashfs, read-only) |
| `0xca0000` | `0x1000000` | userdata (settings, pairing data, logs) |

## Settings

Values are those shown in `192.168.18.9.pdf`. Changing any dropdown saves immediately; there is no Save button.

Descriptions come from the adapter's own help text (the `?` icon; `language.json`).

| Setting | Current | What it does |
|---|---|---|
| Audio stream mode | not set | 44100 or 48000. Switch it if music is noisy or sounds poor. |
| Start-up delay | 0s | Wait before talking to the car. Raise it if the car only sees the adapter after replugging; aim for roughly the time the car's screen takes to load its icons. |
| Wi-Fi channel | 48 | Change it if other 5 GHz networks interfere. |
| Background Mode | No | Hides the adapter's own connection screen on the car display. See below. |
| GPS | Yes | Sends the car's GPS position to the phone. |
| Audio Delay | 1000ms | Lower keeps sound closer to the picture; too low causes stuttering. |
| Force Display | Yes | Yes always brings up wireless CarPlay; No leaves it to the car. |

Start-up delay, Wi-Fi channel, Background Mode and GPS all call a function named `reset()`. Despite the name, it only saves those four values. The real factory reset is a separate button with a confirmation, and it sets channel 36 and delay 0.

### Background Mode

The adapter has its own connection screen, which it shows on the car's display. Background Mode controls only whether that screen appears.

- **No (current):** the adapter shows its connection screen.
- **Yes:** the connection screen is hidden. The help text says to use this if the car's screen glitches or goes black after a phone connects.

What follows is inferred from that text, not tested:

- CarPlay itself should look and work the same either way.
- With Yes, there is less on screen to show whether the adapter is waiting, connecting or stuck, so No is more useful while troubleshooting.
- It is not a power-saving or "keep running" option, and is not expected to fix mid-drive drops.

In the page's code the setting is `showui`, where `0` is Yes and `1` is No.

## Troubleshooting: CarPlay drops mid-drive

**Symptom:** CarPlay occasionally disconnects while driving and only returns after unplugging and replugging the adapter. The cause is not known. This plan tests Wi-Fi channel, USB power and heat. Start-up delay is left at 0s because it only affects connecting when the car starts.

Change one thing at a time, and only while parked. Test each change for about twice the usual gap between drops: if it drops weekly, allow two weeks.

### At each drop

Before unplugging, once it is safe to stop, turn the iPhone's Wi-Fi and Bluetooth off and on in Settings.

- **CarPlay returns:** probably the wireless link. Stay on step 1.
- **Only replugging works:** suspect power, heat or the adapter hanging. Go to steps 2 and 3.

### What the logs show so far

The adapter keeps logs from its last five starts. Three were in the car and two on the laptop. Only one car log includes a phone connection:

| Time since power-on | Event |
|---|---|
| 0:13 | iPhone connected; CarPlay started normally on channel 48 |
| 25:34 | The **car** took back the screen, then the audio a second later |
| 26:09 | The iPhone left the adapter's Wi-Fi |
| 26:17 | CarPlay reconnected by itself |
| 26:22 | The car took back the screen again; the log ends here |

- This could simply be the end of a trip or someone switching to the car's own screen. It is not proof of a mid-drive drop.
- The session summary reported no lost packets. No crash, restart or overheating message was found, but the adapter may not log heat or power problems.
- In this case the adapter recovered without being unplugged.

**The logs miss the final moments.** The main log is saved in chunks: when collected, it was about 30 minutes behind. Unplugging the adapter loses whatever was not yet saved, so a drop followed by a replug will usually leave no trace. To catch one, leave the adapter powered and run `scripts/fetch_logs.py` from a laptop before unplugging. The Wi-Fi log appeared up to date even though the main log was not.

### 1. Wi-Fi channel

**Status:** the latest log shows the adapter now running on channel 149 (5745 MHz).


1. Join `SmartDongle-CFE9` and open `http://192.168.18.9`.
2. Change the channel from 48 to **149**. It saves immediately.
3. Replug the adapter, then reload the page to check the change stuck.
4. If drops continue, try **161**. If neither helps, move on.

Points to this: drops in busy areas or the same places, or audio stuttering first.

### 2. USB power

1. Plug straight into the car's CarPlay port, with no hub or extension.
2. Swap any cable or USB-A/C converter, and check the plug does not wobble.
3. Leave neighbouring USB ports empty for a few drives.

Points to this: drops over bumps, when the plug is touched, or when another device starts charging; or the adapter's light goes out or restarts.

### 3. Heat

1. Move the adapter into open air, away from sun, heater vents and wireless chargers.
2. Add a short USB extension only after finishing the power test, as it can cause problems of its own.

Points to this: drops after a similar time each drive, mostly on hot days, or working again only after cooling. Warm is normal; too hot to hold is not.

### If nothing helps

- Use wired CarPlay for a few drives. If that also drops, suspect the car or the phone.
- Otherwise the adapter's firmware may be hanging. Replacing it is probably safer than updating it; see [Firmware updates](#firmware-updates).

### Drop log

| Date | Change being tested | Minutes into drive | Place | Adapter heat / light | Did toggling Wi-Fi and Bluetooth fix it? |
|---|---|---|---|---|---|
| | | | | | |

## Web interface

All under `http://192.168.18.9/cgi-bin/`. The page sends no login or token with any of them.

| Endpoint | Purpose | Changes the device? |
|---|---|---|
| `getversion.cgi` | Versions, settings, platform, customer code, car details, serial | No |
| `minizip.cgi?logID=` | Returns a zip of logs | Writes a zip to its own storage (about 100 KB); not known whether it is deleted, so avoid fetching often |
| `setprop.cgi`, `audioselect.cgi`, `showui.cgi` | Save settings | Yes |
| `switch_p2p.cgi` | Switches Wi-Fi mode (button shown only on Android) | Yes |
| `factoryreset.cgi` | Factory reset | Yes |
| `downfile.cgi` | Receives firmware in 10 KB pieces | **Yes** |
| `submition.cgi?filename=` | Installs the uploaded firmware | **Yes** |
| `reboot.cgi` | Restarts it | Yes |

### Extracting the firmware over USB or Wi-Fi

The normal web and USB interfaces cannot read the firmware off the device, but the **Ingenic USB boot route works and has been used to pull a full 16 MB dump of this unit** (2026-12-26) without opening the case or writing to flash. See [docs/usb-boot-dump.md](docs/usb-boot-dump.md) and [scripts/dump_firmware_usbboot.sh](scripts/dump_firmware_usbboot.sh).

- **Web interface:** the firmware path is one-way. `downfile.cgi` receives a new image in chunks and `submition.cgi` installs it; nothing reads the flash or any file back out. `minizip.cgi` only zips the log folder, so it is not a back door to the firmware. There is no download, backup, export or file-read endpoint.
- **USB, normal mode:** no extraction path. The port only presents the fake-iPhone interfaces (PTP, usbmux, NCM); there is no mass-storage or debug interface.
- **USB, Ingenic boot mode (done):** the full 16 MB was dumped this way without opening the case. A command injection in `submition.cgi` writes the Ingenic boot-select magic and watchdog-resets the X1600 into USB boot mode; the [CatPlay](https://github.com/catplay-labs/catplay) toolchain [16] loads a recovery kernel entirely into RAM and exposes root SSH at `192.168.51.2`; `carlinkit_otalib backup` reads the 16,777,216-byte NOR over SFTP. Nothing is written to flash (the backup is read-only; the flash step is never run), so done this way it does not brick the device. The dump confirmed the partition map: U-Boot, Linux 4.4.94 kernel, SquashFS rootfs, JFFS2 user-data. Dumps live in `dumps/` (gitignored: the JFFS2 partition holds pairing keys and settings).
- **Vendor package, cloud copy (done):** `check_firmware.py` listed and `downLoad` fetched the vendor package for this platform code — see [Firmware updates](#firmware-updates). It is the stock app layer, not a read of your unit: no settings or pairing data, no kernel/bootloader/Wi-Fi firmware.

## Firmware updates

The browser, not the adapter, talks to the update server at `http://120.79.59.57:8080/device-web/`, which is hosted on Alibaba Cloud in China [4]. It downloads the firmware, passes it to the adapter, and the adapter checks and installs it.

**"Already the latest version" is not reliable.** It is the page's default text, shown even if the update check never ran. A laptop on the adapter's Wi-Fi has no internet route through it, so the check probably failed. A phone with mobile data may reach both. The adapter's help text tells Android users to press "Switch P2P" first.

**The vendor package has been downloaded and inspected** (26 December 2026). Querying the server with the codes `AX1800M` / `suding` returned one build, `ax_202610081657` (8 October 2026, newer than the installed December 2025 build), md5 `fa902131b3c7a11fdd00012b8baceb5a` (verified). It is a **1.77 MB tar archive**, not a full flash image: five MIPS userspace files — the `sdDongle` CarPlay app and `libSdAuto/Common/Utils/SampleRate.so`. `submition.cgi` installs it with `tar -xvf ... -C /usr/data/lib/` [13], so it replaces only the application layer, leaving the kernel, bootloader, Wi-Fi firmware and settings untouched. The file is kept locally under `data/firmware/` (gitignored) and was not installed.

**Don't update a working adapter.** A manual for a similar SmartDongle gives the same advice [5]. No recovery method is known if an update fails.

## Security

From reading the page's code; none of this was tested against the device.

1. **Default password.** Anyone in range can try `12345678`. No option to change it was found on the page.
2. **No visible login.** Anyone on its Wi-Fi can probably change settings, and possibly upload firmware.
3. **Unencrypted updates.** Firmware and its MD5 checksum come from the same server over plain HTTP. Someone able to tamper with that traffic could replace both. No signature check is visible, though the adapter might do one internally.
4. **Problem reports leave the device.** "Submit" sends your email, car details, description and a zip of adapter logs to the same server, unencrypted.
5. **Shared signing key.** The key that signs those reports is written into the page, so it proves nothing about the sender.

Related work on other adapters: Ohio State's "CarPlay at Risk" paper [6], and a write-up on gaining root on a $50 dongle [7]. Only search summaries of these were read, not the full texts.

Practical advice: leave the problem form alone, don't update without a reason, and unplug the adapter when parked if the default password worries you.

## Related projects

This is a generic platform (Ingenic X1600 + AIC8800D80, vendor code `AX1800M` / `suding`) sold under several names, with active community work:

- **OMKE/wireless-carplay-virtual-cockpit** [13] — the closest match: same `AX1800M` / `suding` device, same `ax_*.tar` layout (`sdDongle` + `libSd*.so`), same update endpoints. Its purpose (CarPlay maps on an Audi cockpit) differs, but its `flash.py` confirms the update mechanism exactly: `getversion.cgi` -> `downfile.cgi` (10 KiB chunks; first chunk `name.0`, middle `name.1`, last `name:<md5>.2`) -> `submition.cgi?filename=` -> `reboot.cgi`, with no signature or login. It publishes a stock `ax_202609051445.tar` (the version before ours) and uses host `192.168.200.1` (ours is `192.168.18.9`). MIT-licensed.
- **catplay-labs/catplay** and **catplay-firmware** [14][15] — open-source (Rust + Yocto) replacement CarPlay firmware. Lists this exact chip as a **stable** port, vendor ID `AX1800M`, marketed as the Carlinkit Mini Ultra. Could replace the stock software entirely; flashed with its own `wizard.py`.
- **ludwig-v/wireless-carplay-dongle-reverse-engineering** [16] — the reverse-engineering hub; discussion #230 documents the Ingenic X1600 USB-boot dump/recovery method noted above.

Nothing names `suding` except OMKE (as the vendor string). None of these tools has been run here.

## Open questions

- The exact flash chip and its voltage. See the [hardware dump plan](docs/hardware-dump.md).
- Whether newer firmware exists.
- What the logs show during a real mid-drive drop.
- What the car details look like after use in a car. Manufacturer, model and version were all unset in this capture.

## Files

| Path | Contents |
|---|---|
| `192.168.18.9.pdf` | Settings page as displayed (original) |
| `view-source_192.168.18.9.html` | Saved source view (original) |
| `data/capture-20261226-140915/` | Settings page, all 12 translations, and current values, straight from the adapter |
| `data/probe-20261226-135639.txt` | Network probe. The laptop's MAC address is redacted. |
| `data/usb-descriptors.txt` | Full USB descriptors |
| `scripts/probe_dongle.py` | Finds the adapter, scans its ports, reads front pages |
| `scripts/capture_settings.py` | Saves the page, translations and current values |
| `scripts/check_firmware.py` | Asks the maker's update server which versions it offers. Not yet run against the real server. |
| `scripts/fetch_logs.py` | Saves the adapter's log archive locally. Git ignores the results: they contain phone and car identifiers. |
| `scripts/dump_flash.py` | Reads an SPI NOR flash chip with `flashrom` and verifies the copies. Not yet run on hardware. |
| `docs/hardware-dump.md` | Plan for dumping the firmware |

The first two scripts are read-only, wait up to 30 minutes for you to join `SmartDongle-CFE9`, and write to `data/`. `check_firmware.py` runs on normal Wi-Fi instead; it contacts a server in China over plain HTTP but downloads no firmware. Use `--dry-run` to see the request without sending it. Run with `python3 scripts/capture_settings.py`.

## Sources

1. [maclookup.app, CC:C4:B2](https://maclookup.app/macaddress/ccc4b2) (registered 8 December 2025; not cross-checked with the IEEE)
2. [desertcart listing, MYCRITEE BY969D](https://www.desertcart.sg/products/549050093) (seen in search results only)
3. [Wireless CarPlay Adapter manual](https://m.media-amazon.com/images/I/91XfXCiu-OL.pdf), page 10: password `12345678`, address `192.168.18.9`
4. [APNIC record for 120.79.59.57](https://rdap.apnic.net/ip/120.79.59.57)
5. [SmartDongle manual](https://m.media-amazon.com/images/I/A1U4EhqxwxL.pdf), "Online update". A different variant: password `88888888`, address `192.168.1.101`
6. [CarPlay at Risk, USENIX VehicleSec 2025](https://www.usenix.org/conference/vehiclesec25/presentation/won)
7. [Reverse engineering a $50 CarPlay dongle](https://medium.com/@louis-e/from-wi-fi-access-to-root-reverse-engineering-a-50-carplay-dongle-a3fbeeeb0be9)
8. [FCC ID 2BD3L-DGSD112](https://fccid.io/2BD3L-DGSD112)
9. [FCC grantee 2BD3L, Shenzhen Suding Technology](https://fccid.io/2BD3L) (the list may be incomplete)
10. [Trolink CarPlay adapters](https://www.trolinkiot.com/carplay-adapter/), for example [B17](https://trolinkiot.com/products/2649.html)
11. [Amkette Drive adapter](https://www.amkette.com/products/drive-wireless-carplay-android-auto-adapter) (seen in search results only)
12. [Lumissil X1600/X1600E datasheet](https://www.mouser.lt/datasheet/2/198/X1600_X1600E_DS-3196268.pdf) (memory sizes from search results only)
13. [OMKE/wireless-carplay-virtual-cockpit](https://github.com/OMKE/wireless-carplay-virtual-cockpit) (same AX1800M/suding device; flash.py and HOW_IT_WORKS.md)
14. [catplay-labs/catplay](https://github.com/catplay-labs/catplay) (open CarPlay firmware; X1600/AIC8800D80 = AX1800M listed stable)
15. [catplay-labs/catplay-firmware](https://github.com/catplay-labs/catplay-firmware)
16. [ludwig-v reverse-engineering, discussion #230](https://github.com/ludwig-v/wireless-carplay-dongle-reverse-engineering/discussions/230) (Ingenic X1600 USB-boot dump)
