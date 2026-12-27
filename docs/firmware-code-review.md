# Firmware code review — Jemluse BY969d

Target: Ingenic X1600 (XBurst MIPS32), Linux 4.4.94, 16 MB SPI NOR.
Reviewed: 2026-12-27.

## Scope

The device's *source-readable* code is the shell/config layer of the
extracted rootfs (~5.9k lines: `/etc/init.d/*`, `/etc/*.sh`,
`/etc/ota_bin/*`, and the `/etc/*.conf|*.ini` configs). The actual
CarPlay/Wi-Fi logic lives in **stripped MIPS binaries** (`sdDongle`,
`sdsdk`, the `.cgi` ELFs) and is not reviewable as source beyond the
handful of functions decompiled with Ghidra (see `dumps/decomp/`,
gitignored). Findings below come from the readable layer plus those
functions. File references are paths inside the extracted rootfs
(`dumps/extract/rootfs/...`, gitignored).

Severity key: 🔴 critical · 🟠 high · 🟡 reliability · 🔵 performance ·
⚪ quality · ⚫ testability.

---

## 🔴 Critical — security

1. **Unsigned firmware updates (no authenticity check).**
   `etc/ota_bin/ota_update.sh` validates images with **MD5 + a
   cksum/XOR "CRC" only** — there is no cryptographic signature anywhere
   in the update path (`grep -i openssl|rsa|sign|verify` over the shell
   layer returns nothing). The expected checksums are read *from the same
   package being installed*:
   `dd if=$ota_site bs=2048 count=1 of=ota_update.in`. An attacker
   therefore supplies both the image and the checksums that "verify" it.
   The only real gate is a monotonic `ota_version` (anti-downgrade).
   → Arbitrary firmware (kernel / rootfs / rtos) can be installed.

2. **ADB (root debug bridge) enabled by default.**
   `etc/init.d/adb/S310adb` starts `adbd` unless `/usr/data/disableadb`
   exists (it does not ship). `adb shell` gives an unauthenticated **root
   shell over USB**.

3. **Unauthenticated web admin + CGI on port 80.**
   `etc/init.d/S60swupdate` starts `lighttpd` as root; `etc/lighttpd.conf`
   loads **no auth module** and `cgi.assign` executes every `.cgi`. The
   CGIs include `submition.cgi` (installs firmware via `tar -x`),
   `setprop.cgi`, `factoryreset.cgi`, `reboot.cgi`. Anyone on the AP can
   drive all of them; chained with #1 this is remote arbitrary-firmware
   install.

4. **Hardcoded, trivial Wi-Fi AP password.**
   `etc/hostapd.conf`: `wpa_passphrase=12345678`, fixed `ssid=ap_suding`.
   That single credential protects #2/#3 and the live CarPlay session, and
   is universal across units.

## 🟠 High — security

5. **Root everywhere, no privilege separation.** Every daemon
   (`sdDongle`, `lighttpd`, `adbd`, `mdnsd`, `factory_test`) runs as root.
   `lighttpd.conf` has `server.username=www-data` present but commented
   out.
6. **Unauthenticated root serial console.** `etc/inittab`:
   `console::respawn:-/bin/sh` — UART access = instant root.
7. **Perpetual WPS push-button.** `etc/switch_p2p.sh`:
   `while true; do wpa_cli ... wps_pbc; sleep 5; done &` keeps WPS-PBC open
   indefinitely (normally a ~120 s window) → trivial AP join in P2P mode.
8. **Pairing secrets in cleartext on flash.** `Client.privatekey`,
   `Client.crt`, `AndroidAuto.crt` and keychains are stored unprotected and
   copied around by `S32carplay_init`. Station side is unencrypted
   (`key_mgmt=NONE` in `wpa_supplicant.conf`).
9. **Shared hardcoded USB serial.** `etc/start_apple_dev.sh` defaults every
   unit to serial `1c5514ce01454668012ab231` when none is supplied.

## 🟡 Reliability

10. **Crash → wipe + reboot watchdog.** `S32carplay_init` runs a
    `while true; sleep 5` loop; if `sdDongle` dies it does
    **`rm -rf /usr/data/lib/*` then `reboot`**. A transient crash destroys
    the OTA-installed app and can trigger a reboot loop. Relevant to the
    mid-drive drops: a hiccup could nuke the app dir.
11. **`ap_max_inactivity=10` (`etc/hostapd.conf`).** The AP disassociates
    the phone after 10 s of inactivity → `AP-STA-DISCONNECTED` →
    `carplay_stop`. Plausible real contributor to the mid-drive drops, and
    tunable.
12. **Ordering bug.** `S32carplay_init` runs `du -s /usr/data/log` *before*
    the `if [ ! -d /usr/data/log ]` that creates it → empty `$log_size` →
    `[ : -gt 1024 ]` error on first boot.
13. **Glob in file test.** `[ -e /tmp/sdDongle_*.log ]` breaks ("too many
    arguments") once more than one such log exists.
14. **Unquoted vars in tests throughout** (`[ $show_ui == "1" ]`,
    `[ $box_type == ... ]`): empty/multi-word values cause `test` syntax
    errors. `sta_disconnect.sh` also passes a multi-MAC `list_sta` blob as
    a single argument to `disassociate`.
15. **`etc/udhcpd.conf` is corrupted** — its first line is a pasted shell
    prompt (`root@CarPlayBox:/# cat /etc/udhcpd.conf`); udhcpd will choke
    on or ignore it.

## 🔵 Performance / resource

16. **Busy-poll architecture.** Multiple infinite `while true … sleep`
    loops (`S14led`, the `S32carplay_init` watchdog, p2p WPS,
    `adbserver.sh`) run forever. Constant wakeups on a passively-cooled SoC
    add heat — another factor flagged for the drops.
17. **`dnsmasq.conf cache-size=102400`** on a 64 MB-RAM device — oversized
    DNS cache; memory-pressure risk.
18. **Running binaries from `/tmp` (tmpfs/RAM).** `S32carplay_init` copies
    `sdDongle` + `*.so` into `/tmp` and execs there, permanently consuming
    scarce RAM.

## ⚪ Quality / code smells

19. Non-POSIX constructs under BusyBox `sh` (`==`, `let`, `source`) used
    throughout.
20. No `set -e` / little error handling — failures silently continue (e.g.
    GPIO `echo > export` re-run errors ignored).
21. Duplicated logic (the `ap_addr` block in `S30custom_config` is written
    twice with a nested retry); dead `box_type` branches (`cp_aa`/`aa`)
    that cannot trigger given `box_type=cp`.
22. Typo-named file `etc/destory_apple.sh`; log "rotation" is `rm -rf`.
23. Mixed/overlapping DHCP ranges (`udhcpd` 192.168.18.x vs `dnsmasq`
    192.168.50.x) — confusing and conflict-prone.

## ⚫ Testability

24. Logic is welded to hardware paths (`/sys/class/gpio/90`,
    `/sys/devices/platform/...`) inside init scripts, with no abstraction,
    no mocks, and no tests anywhere in the image. The behavior worth
    testing (CarPlay session lifecycle, reconnect) lives inside the closed
    `sdDongle` binary — untestable without vendor source.

---

## Bottom line

The security posture is the common "LAN-is-trusted" embedded pattern taken
to the extreme — unsigned updates + default ADB + unauthenticated root web
admin + `12345678` — any one of which is a full compromise.

For the mid-drive CarPlay drops specifically, the two concrete firmware-side
levers worth testing (alongside the Wi-Fi channel) are **#11
(`ap_max_inactivity=10`)** and **#10 (crash → wipe → reboot watchdog)**.
