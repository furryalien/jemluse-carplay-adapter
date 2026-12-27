#!/bin/bash
# Dump the adapter's full 16 MB SPI NOR flash over USB, WITHOUT opening the case
# and WITHOUT writing to flash. Proven working on this suding / AX1800M unit on
# 2026-12-26 (see docs/usb-boot-dump.md).
#
# How it works:
#   1. A command injection in the stock web server's submition.cgi writes the
#      Ingenic boot-select magic and triggers a watchdog reset into USB boot mode.
#   2. The CatPlay toolchain loads a recovery kernel entirely into RAM (no flash
#      writes) and exposes root SSH over a USB-ethernet gadget at 192.168.51.2.
#   3. carlinkit_otalib backup reads the 16 MB NOR; we download it over SFTP.
# The flash command is never run, so this cannot brick the device. Power-cycle
# (unplug/replug USB) afterwards to return the unit to normal operation.
#
# Prerequisites:
#   - The CatPlay X1600 bundle extracted somewhere (BUNDLE below):
#       https://github.com/catplay-labs/catplay/releases/latest/download/x1600-aic8800d80.7z
#     It provides tools/ (reboot2recovery.py, recovery_fit.py, recov.py,
#     uploader.py, errors.py) and the recovery images. Treat it as untrusted;
#     read the tools before running.
#   - Python 3.12+ with pyusb>=1.2, paramiko>=3.0, cryptography>=41 (set PY).
#   - Run as root (raw USB BootROM access + bringing up the USB-ethernet link).
#   - The adapter plugged in over USB and broadcasting its Wi-Fi AP.
#
# Usage:  sudo BUNDLE=/path/to/x1600-aic8800d80 PY=/path/to/python \
#              scripts/dump_firmware_usbboot.sh
set -u

# ---- configuration -------------------------------------------------------
BUNDLE="${BUNDLE:?set BUNDLE to the extracted x1600-aic8800d80 directory}"
PY="${PY:-python3}"                              # must have pyusb/paramiko/cryptography
T="$BUNDLE/tools"
DONGLE_SSID="${DONGLE_SSID:-SmartDongle-CFE9}"    # adapter Wi-Fi AP
DONGLE_PW="${DONGLE_PW:-12345678}"                # factory default
HOME_SSID="${HOME_SSID:-}"                        # your normal Wi-Fi, to restore
DEV_IP="${DEV_IP:-192.168.18.9}"                  # adapter web server on its AP
REC_HOST="${REC_HOST:-192.168.51.2}"             # recovery SSH over USB-ethernet
OUT="${OUT:-$(cd "$(dirname "$0")/.." && pwd)/dumps}"
mkdir -p "$OUT"
log(){ echo "[$(date +%H:%M:%S)] $*"; }

# ---- phase 1: enter USB boot mode via the submition.cgi injection --------
restore_wifi(){ [ -n "$HOME_SSID" ] && { log "restoring Wi-Fi -> $HOME_SSID";
  nmcli con up id "$HOME_SSID" >/dev/null 2>&1 || nmcli dev wifi connect "$HOME_SSID" >/dev/null 2>&1 || true; }; }

if ! lsusb | grep -qi 'a108:eaef'; then
  log "joining $DONGLE_SSID (you will briefly lose internet)"
  nmcli con up id "$DONGLE_SSID" >/dev/null 2>&1 || \
    nmcli dev wifi connect "$DONGLE_SSID" password "$DONGLE_PW" >/dev/null 2>&1
  for i in $(seq 1 30); do
    [ "$(curl -s -m3 -o /dev/null -w '%{http_code}' "http://$DEV_IP/" 2>/dev/null)" != 000 ] && break
    sleep 1
  done
  log "firing submition.cgi boot-mode exploit at $DEV_IP (no flash writes)"
  ( cd "$T" && "$PY" reboot2recovery.py --mode ultra_exploit --early-host "$DEV_IP" --no-verify )
  restore_wifi
  log "waiting for Ingenic recovery device a108:eaef"
  for i in $(seq 1 25); do lsusb | grep -qi 'a108:eaef' && break; sleep 1; done
fi
lsusb | grep -qi 'a108:eaef' || { log "GATE FAILED: no a108:eaef (exploit did not take). Device unharmed. Abort."; exit 2; }
log "a108:eaef present -- in USB boot mode"

# ---- phase 2: load recovery into RAM, then read the flash ----------------
before=$(ls /sys/class/net | sort)
(                                                 # bring up the USB-ethernet link to recovery
  for i in $(seq 1 90); do
    newif=$(comm -13 <(echo "$before") <(ls /sys/class/net | sort) | grep -vE '^(lo|wlp|virbr|docker|veth)' | head -1)
    if [ -n "$newif" ]; then
      nmcli dev set "$newif" managed no >/dev/null 2>&1 || true
      ip link set "$newif" up 2>/dev/null
      ping -c1 -W1 "$REC_HOST" >/dev/null 2>&1 || ip addr add 192.168.51.1/24 dev "$newif" 2>/dev/null
      ping -c1 -W1 "$REC_HOST" >/dev/null 2>&1 && break
    fi
    sleep 1
  done
) &

log "loading recovery kernel into RAM (no flash writes)"
( cd "$T" && "$PY" recovery_fit.py \
    --tpl    "$BUNDLE/x1600-aic8800d80-u-boot-tpl.bin" \
    --kernel "$BUNDLE/x1600-aic8800d80-recov.fitImage" \
    --proper "$BUNDLE/x1600-aic8800d80-u-boot-proper.bin" \
    --host "$REC_HOST" --timeout 120 ) || { log "recovery did not come up. Power-cycle the dongle. Abort."; exit 1; }
log "recovery SSH up at $REC_HOST"

# DUMP ONLY -- never 'carlinkit_otalib flash', never upload firmware.
log "carlinkit_otalib backup (reading 16 MB NOR)"
( cd "$T" && "$PY" uploader.py --host "$REC_HOST" --exec-cmd "carlinkit_otalib backup /tmp/backup.bin" )
DUMP="$OUT/flash-backup-$(date +%Y%m%d-%H%M%S).bin"
log "downloading -> $DUMP"
( cd "$T" && "$PY" uploader.py --host "$REC_HOST" --download "$DUMP" /tmp/backup.bin )
( cd "$T" && "$PY" uploader.py --host "$REC_HOST" --exec-cmd "rm -f /tmp/backup.bin" )

SZ=$(stat -c%s "$DUMP" 2>/dev/null || echo 0)
log "size: $SZ bytes $( [ "$SZ" = 16777216 ] && echo 'OK (16 MiB)' || echo 'MISMATCH!' )"
log "sha256: $(sha256sum "$DUMP" | awk '{print $1}')"
[ -n "${SUDO_USER:-}" ] && chown "$SUDO_USER":"$SUDO_USER" "$DUMP" 2>/dev/null || true
log "DONE. Power-cycle the dongle (unplug/replug USB) to return it to normal."
