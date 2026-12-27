#!/usr/bin/env python3
"""Read a SPI NOR flash chip several times with flashrom and check the copies match.

READ ONLY: this script never passes flashrom an erase or write option.
Read docs/hardware-dump.md first. Check the chip's voltage before connecting.

  python3 scripts/dump_flash.py --dry-run --chip NAME   show the commands only
  python3 scripts/dump_flash.py                         detect the chip, then dump it
  python3 scripts/dump_flash.py --chip W25Q128.V        name it if detection is ambiguous

sudo should not be needed: flashrom's udev rule covers the CH341A. If you do get a
permission error, replug the programmer first.

Each dump folder holds the reads, SHA256SUMS, flashrom.log and a binwalk listing.
binwalk is only used to list contents, never to extract them.
"""
import argparse, hashlib, os, re, shutil, subprocess, sys, time

DUMPS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'dumps')

LOG = []

def run(cmd):
    """Run a command, showing its output live and keeping a copy for the log."""
    LOG.append('$ ' + ' '.join(cmd) + '\n')
    print(LOG[-1], end='', flush=True)
    out = []
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as p:
        while chunk := p.stdout.read1(4096):
            text = chunk.decode('utf-8', 'replace')
            print(text, end='', flush=True)
            out.append(text)
    LOG.append(''.join(out) + '\n')
    print()
    return p.returncode, ''.join(out)

def found(text):
    """Chips flashrom reported, as {name: size in bytes}."""
    return {n: int(k) * 1024 for n, k in re.findall(r'Found .*? flash chip "([^"]+)" \((\d+) kB', text)}

def binwalk_listing(dump, out):
    if not shutil.which('binwalk'):
        print('binwalk is not installed; skipped the contents listing.')
        return
    r = subprocess.run(['binwalk', dump], capture_output=True, text=True, errors='replace', cwd=out)
    path = os.path.join(out, 'binwalk.txt')
    with open(path, 'w') as h:
        h.write(r.stdout + r.stderr)
    lines = [l for l in r.stdout.splitlines() if re.match(r'\d+\s+0x', l)]
    if r.returncode:
        print('binwalk failed; see', path)
    elif lines:
        print(f'binwalk recognised {len(lines)} item(s); full list in {path}')
        for l in lines[:15]:
            print('  ' + l[:150])
    else:
        print('binwalk recognised nothing. The contents may be encrypted or in an unusual format.')

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--programmer', default='ch341a_spi', help='flashrom programmer (default: %(default)s)')
    ap.add_argument('--chip', help='exact flashrom chip name')
    ap.add_argument('--reads', type=int, default=3, help='number of reads, at least 2 (default: 3)')
    ap.add_argument('--out', default=DUMPS)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args()
    if a.reads < 2:
        ap.error('--reads must be at least 2')
    base = ['flashrom', '-p', a.programmer]
    out = os.path.normpath(os.path.join(a.out, time.strftime('flash-%Y%m%d-%H%M%S')))
    files = [os.path.join(out, f'read{n}.bin') for n in range(1, a.reads + 1)]
    if a.dry_run:
        print('Would run:\n ', ' '.join(base), '  (detect)')
        for f in files:
            print(' ', ' '.join(base + ['-c', a.chip or 'DETECTED_CHIP', '-r', f]))
        return 0
    if not shutil.which('flashrom'):
        print('flashrom is not installed.')
        return 1
    if input('Is the adapter unplugged from USB, and have you checked that the programmer '
             'matches the chip voltage? Type yes: ').strip().lower() != 'yes':
        print('Stopped. Nothing was read.')
        return 1
    chip = a.chip
    if not chip:
        _, text = run(base)
        if 'Programmer initialization failed' in text:
            print('flashrom could not open the programmer. Check that it is plugged in (lsusb should show '
                  '1a86:5512 for a CH341A) and that its jumper is set to SPI mode.')
            return 1
        names = sorted(found(text))
        if len(names) != 1:
            print('Several possible chips; pass the one printed on the package with --chip: ' + ', '.join(names)
                  if names else 'No chip found. Check the clip, pin 1 and power. SPI NAND and eMMC need other tools.')
            return 1
        chip = names[0]
    os.makedirs(out, mode=0o700)
    sums = []
    for n, f in enumerate(files, 1):
        print(f'Read {n} of {a.reads}. This can take several minutes; do not touch the clip.')
        code, text = run(base + ['-c', chip, '-r', f])
        with open(os.path.join(out, 'flashrom.log'), 'w') as h:
            h.writelines(LOG)
        if code or not os.path.exists(f):
            print('Read failed. Do not trust any files in', out)
            return 1
        os.chmod(f, 0o600)
        with open(f, 'rb') as h:
            data = h.read()
        sums.append(hashlib.sha256(data).hexdigest())
        print(f'{sums[-1]}  {os.path.basename(f)}  {len(data)} bytes')
        size = found(text).get(chip)
        if size and len(data) != size:
            print(f'Wrong size: flashrom says the chip holds {size} bytes. Do not trust this dump.')
            return 1
        if len(set(data)) <= 1:
            print('The dump is blank (all one value). The chip was not read properly.')
            return 1
    with open(os.path.join(out, 'SHA256SUMS'), 'w') as h:
        h.writelines(f'{s}  {os.path.basename(f)}\n' for s, f in zip(sums, files))
    if len(set(sums)) != 1:
        print('MISMATCH: the reads differ, so none can be trusted. Reseat the clip and try again.')
        return 1
    print(f'OK: {a.reads} identical reads of {chip} in {out}')
    binwalk_listing(files[0], out)
    return 0

if __name__ == '__main__':
    sys.exit(main())
