# Reproducing the stock firmware from source

This reconstructs the adapter's 16 MB NOR image **as closely as possible** from the dump plus upstream sources, using [`scripts/rebuild_firmware.sh`](../scripts/rebuild_firmware.sh). Verified 2026-12-26.

**What "as closely as possible" means here.** The image is three kinds of thing (see also the extraction in [usb-boot-dump.md](usb-boot-dump.md)): plain-text sources (scripts/configs), open-source components with real upstream source, and stripped proprietary MIPS binaries that cannot be faithfully decompiled. So the faithful reconstruction **rebuilds the root filesystem from its extracted tree** and **reuses the bootloader, kernel and user-data partitions byte-for-byte**. The proprietary binaries inside the rootfs (`sdDongle`, `sdsdk`, `libSd*`, the CGI binaries, …) are kept verbatim — they are not rebuilt from source. For a fully source-built firmware, that is a different thing: [CatPlay](flash-catplay.md).

## Result / fidelity

| Measure | Result |
|---|---|
| Image size | 16,777,216 bytes (exact) |
| Bootloader / kernel / user-data | **byte-identical** to the original |
| Root filesystem **content** | `diff -r` vs source tree = **0** (every file, symlink, permission matches) |
| Overall byte-identity | **99.77 %** — 38,504 of 16,777,216 bytes differ, all inside the recompressed rootfs (same files, different LZO packing) |

The rootfs is not bit-identical only because LZO recompression with a newer `mksquashfs` packs the same data slightly differently (9,478,144 vs 9,474,935 bytes). Reproducing those bytes exactly would require the maker's exact `mksquashfs` build.

## NOR partition map

From the dump (`root=/dev/mtdblock_bbt_ro2 rootfstype=squashfs`, binwalk offsets):

| # | Region | Offset | Size | In rebuild |
|---|---|---|---|---|
| 0 | U-Boot / SPL | `0x000000` | 128 KiB | reused verbatim |
| 1 | Kernel (Linux 4.4.94 uImage + DTB) | `0x020000` | 3 MiB | reused verbatim |
| 2 | Root filesystem (SquashFS, ro) | `0x320000` | 9.5 MiB | **rebuilt** from `dumps/extract/rootfs` |
| 3 | User-data (JFFS2, rw) | `0xCA0000` | 3.375 MiB | reused verbatim (holds pairing/settings) |

SquashFS parameters (from the original superblock): **version 4.0, LZO, 128 KiB blocks, root-owned, no xattrs**, 544 inodes / 35 fragments — matched exactly by the rebuild.

## Component provenance (the rootfs)

Already source (plain text in the tree): 45 POSIX shell scripts (the `S*` init system and `module_driver/*.sh`), configs, `etc/lighttpd.conf`, web assets.

Open-source binaries — real source available upstream, not decompiled:

| Component | Version | License |
|---|---|---|
| Linux kernel | 4.4.94 (Ingenic BSP, GCC `r3.2.1-gcc520`) | GPL-2.0 |
| glibc | 2.22 | LGPL-2.1 |
| libstdc++ | GCC 5.2 | GPL-3.0 + exception |
| BusyBox | (in `bin/busybox`) | GPL-2.0 |
| wpa_supplicant / hostapd | — | BSD |
| ALSA (`libasound`) | 1.x | LGPL-2.1 |
| libfdk-aac | 2.0.1 | FDK AAC license |
| libnl | 3.x | LGPL-2.1 |
| AIC8800 Wi-Fi/BT drivers | `aic8800_{bsp,fdrv,btlpm}.ko` | GPL-2.0 |

Proprietary, reused verbatim (stripped MIPS, not rebuildable from source): `usr/bin/sdDongle`, `usr/bin/sdsdk`, `usr/bin/autoExtApp`, `usr/bin/lvgl_app`, `usr/lib/libsd*`, and the `etc/shttpd/cgi-bin/*.cgi` binaries. These embed the maker's code and Apple's MFi/CarPlay protocol.

## Build

Prerequisites: `squashfs-tools` (`mksquashfs`/`unsquashfs`), coreutils. Inputs (both gitignored under `dumps/`): your 16 MB dump and the extracted rootfs tree.

```
# extract the rootfs once (if not already):
dd if=dumps/flash-backup-*.bin bs=4096 skip=$((0x320000/4096)) count=$(((0xCA0000-0x320000)/4096)) of=/tmp/rootfs.sqfs
unsquashfs -d dumps/extract/rootfs /tmp/rootfs.sqfs

# then rebuild + self-verify:
scripts/rebuild_firmware.sh
```

Output: `dumps/rebuild/rebuilt-firmware.bin` (gitignored). The script re-verifies the fidelity table above on every run.

## Using it / limits

- **Modify, then rebuild**: edit files in `dumps/extract/rootfs` (scripts, configs, or swap an open library) and re-run the script to get an updated image. This is the practical way to customize while keeping the proprietary stack intact.
- **Flashing**: only via the recovery path in [flash-catplay.md](flash-catplay.md), keeping the original dump as rollback. A full flash rewrites the bootloader (brick window).
- **Legal**: this reuses the maker's proprietary binaries and Apple's CarPlay IP. Fine for your own device; **do not redistribute** the produced image.
- **Not covered**: rebuilding the kernel or bootloader from source (reused verbatim), and rebuilding the proprietary binaries (impossible to do faithfully from a stripped binary).
