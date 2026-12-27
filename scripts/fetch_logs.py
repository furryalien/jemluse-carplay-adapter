#!/usr/bin/env python3
"""Fetch the adapter's own log archive over its Wi-Fi and save it locally.

Makes ONE request, to the endpoint the settings page uses for problem reports.
Nothing is sent to the maker. The adapter writes a zip (about 100 KB) to its own
storage each time, so don't run this often. Run it only while parked.

  python3 scripts/fetch_logs.py --dry-run   show the request, send nothing
  python3 scripts/fetch_logs.py             wait for the adapter's Wi-Fi, then fetch
"""
import argparse, io, os, re, subprocess, sys, time, urllib.request, zipfile

SSID = 'SmartDongle-CFE9'
LIMIT = 100_000_000
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')

def ssid():
    r = subprocess.run(['nmcli', '-t', '-f', 'ACTIVE,SSID', 'dev', 'wifi', 'list', '--rescan', 'no'],
                       capture_output=True, text=True).stdout
    return next((l[4:] for l in r.splitlines() if l.startswith('yes:')), None)

def notify(text):
    try:
        subprocess.run(['notify-send', 'Adapter log fetch', text])
    except OSError:
        pass

def clean(s):
    return re.sub(r'[^\x20-\x7e]', '?', str(s))[:200]

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--test', metavar='HOST:PORT', help='use a test server and skip the Wi-Fi check')
    ap.add_argument('--out', default=DATA)
    a = ap.parse_args()
    stamp = time.strftime('%Y%m%d-%H%M%S')
    url = f"http://{a.test or '192.168.18.9'}/cgi-bin/minizip.cgi?logID={stamp.replace('-', '')}&"
    print('GET', url)
    if a.dry_run:
        print('Dry run: nothing sent.')
        return 0
    if not a.test:
        print('waiting up to 30 minutes for', SSID, flush=True)
        stop = time.time() + 1800
        while ssid() != SSID:
            if time.time() > stop:
                print('Never joined', SSID)
                return 1
            time.sleep(2)
        time.sleep(4)
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=60) as r:
            raw = r.read(LIMIT + 1)
    except OSError as e:
        print('Request failed (not retried):', clean(e))
        notify('Failed. You can switch back to your normal Wi-Fi.')
        return 1
    out = os.path.normpath(os.path.join(a.out, 'logs-' + stamp))
    os.makedirs(out, mode=0o700, exist_ok=True)
    path = os.path.join(out, 'logs.zip')
    with open(path, 'wb') as f:
        f.write(raw)
    os.chmod(path, 0o600)
    if not a.test:
        notify('Finished. You can switch back to your normal Wi-Fi.')
    print('saved', len(raw), 'bytes to', path)
    if len(raw) > LIMIT:
        print('Warning: reply was cut off at the size limit.')
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            print('Contents (not extracted):')
            for i in z.infolist():
                print(f'{i.file_size:>12}  {clean(i.filename)}')
    except zipfile.BadZipFile:
        print('Not a readable zip. First bytes:', raw[:80])
        return 1
    return 0

if __name__ == '__main__':
    sys.exit(main())
