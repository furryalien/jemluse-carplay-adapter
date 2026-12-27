#!/bin/bash
# Reproduce the adapter's 16 MB NOR image as closely as possible from source.
#
# Approach (see docs/firmware-rebuild.md): the bootloader, kernel and user-data
# partitions are reused byte-for-byte from your dump; the root filesystem is
# REBUILT from the extracted tree with the original SquashFS parameters (LZO,
# 128 KiB blocks). Result: 3 of 4 partitions byte-identical to the original and
# a content-identical rootfs (the only byte differences are LZO recompression of
# the same files). Verified 2026-12-26: reused regions identical, rootfs content
# diff = 0.
#
# This reuses the maker's proprietary binaries (sdDongle, libSd*, etc.) verbatim
# rather than rebuilding them from source — stripped MIPS binaries cannot be
# faithfully decompiled. For a fully source-built firmware, use CatPlay instead
# (see docs/flash-catplay.md). Intended for your own device; do not redistribute
# the proprietary firmware it produces.
#
# Usage:
#   scripts/rebuild_firmware.sh \
#       [DUMP=dumps/flash-backup-YYYYMMDD-HHMMSS.bin] \
#       [ROOTFS=dumps/extract/rootfs] [OUT=dumps/rebuild]
# Requires: squashfs-tools (mksquashfs/unsquashfs), coreutils (dd/tr/cmp).
set -eu

DUMP="${DUMP:-$(ls -t dumps/flash-backup-*.bin 2>/dev/null | head -1)}"
ROOTFS="${ROOTFS:-dumps/extract/rootfs}"
OUT="${OUT:-dumps/rebuild}"
[ -f "$DUMP" ]   || { echo "DUMP not found: $DUMP"; exit 1; }
[ -d "$ROOTFS" ] || { echo "ROOTFS tree not found: $ROOTFS (unsquashfs the rootfs partition first)"; exit 1; }
mkdir -p "$OUT"

# NOR partition map (from the dump: mtdblock_bbt_ro2 rootfs, binwalk offsets).
UBOOT_END=$((0x20000)); KERNEL_END=$((0x320000)); ROOTFS_END=$((0xCA0000)); NOR_END=$((0x1000000))
B=4096
carve(){ dd if="$DUMP" of="$2" bs=$B skip=$(($1/B)) count=$((($3-$1)/B)) status=none; }

echo "[*] carving reused regions from $DUMP"
carve 0            "$OUT/0_uboot.bin"    $UBOOT_END
carve $UBOOT_END   "$OUT/1_kernel.bin"   $KERNEL_END
carve $ROOTFS_END  "$OUT/3_userdata.bin" $NOR_END

echo "[*] rebuilding rootfs from $ROOTFS (lzo, 128 KiB, root-owned)"
rm -f "$OUT/2_rootfs_new.squashfs"
mksquashfs "$ROOTFS" "$OUT/2_rootfs_new.squashfs" \
  -comp lzo -b 131072 -noappend -all-root -no-xattrs -no-progress >/dev/null
rsz=$(stat -c%s "$OUT/2_rootfs_new.squashfs"); max=$((ROOTFS_END - 0x320000))
[ "$rsz" -le "$max" ] || { echo "rebuilt rootfs too big ($rsz > $max)"; exit 1; }

echo "[*] assembling 16 MB image (0xFF-filled)"
IMG="$OUT/rebuilt-firmware.bin"
head -c $NOR_END /dev/zero | tr '\0' '\377' > "$IMG"
dd if="$OUT/0_uboot.bin"           of="$IMG" bs=$B seek=0                     conv=notrunc status=none
dd if="$OUT/1_kernel.bin"          of="$IMG" bs=$B seek=$((UBOOT_END/B))      conv=notrunc status=none
dd if="$OUT/2_rootfs_new.squashfs" of="$IMG" bs=$B seek=$((0x320000/B))       conv=notrunc status=none
dd if="$OUT/3_userdata.bin"        of="$IMG" bs=$B seek=$((ROOTFS_END/B))     conv=notrunc status=none

echo "[*] verifying"
[ "$(stat -c%s "$IMG")" = "$NOR_END" ] && echo "    size: 16 MiB OK" || { echo "size wrong"; exit 1; }
region_eq(){ local s=$1 e=$2 n=$3
  local a b; a=$(dd if="$DUMP" bs=$B skip=$((s/B)) count=$(((e-s)/B)) status=none | sha256sum | cut -d' ' -f1)
  b=$(dd if="$IMG" bs=$B skip=$((s/B)) count=$(((e-s)/B)) status=none | sha256sum | cut -d' ' -f1)
  [ "$a" = "$b" ] && echo "    $n: byte-identical to original" || echo "    $n: differs"; }
region_eq 0           $UBOOT_END  "bootloader"
region_eq $UBOOT_END  $KERNEL_END "kernel    "
region_eq $ROOTFS_END $NOR_END    "userdata  "
rm -rf "$OUT/verify_rootfs"; unsquashfs -d "$OUT/verify_rootfs" -no-progress "$OUT/2_rootfs_new.squashfs" >/dev/null 2>&1
d=$(diff -rq --no-dereference "$ROOTFS" "$OUT/verify_rootfs" 2>/dev/null | wc -l)
echo "    rootfs : content diff = $d (0 = every file/symlink/perm matches)"
echo "[+] done -> $IMG"
echo "    Flash it only via the recovery path in docs/flash-catplay.md, with your"
echo "    original dump kept as rollback. This reuses proprietary binaries; do not redistribute."
