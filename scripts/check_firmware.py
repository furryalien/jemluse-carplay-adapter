#!/usr/bin/env python3
"""List the firmware versions the maker's update server offers for this adapter.

Sends the same query the adapter's settings page sends, and nothing else: it
never downloads firmware and never contacts the adapter. Run it on normal Wi-Fi.
The connection is unencrypted, and the server sees your public IP address.

  python3 scripts/check_firmware.py --dry-run   show the request, send nothing
  python3 scripts/check_firmware.py             send it and list the versions
"""
import argparse, json, os, re, sys, time, urllib.request

INSTALLED = '20251204172451'     # protocol version; the settings page compares this one
BODY = {'version': '', 'platform': 'AX1800M', 'custom': 'suding'}
PATH = '/device-web/upgrade/queryDeviceVersion'
DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None

def clean(value):
    return re.sub(r'[^\x20-\x7e\u4e00-\u9fff]', '?', str(value))[:200]

def compare(version):
    """Same rule as the page: the 8-digit date after the first underscore."""
    m = re.match(r'[^_]*_(\d{8})', version)
    if not m:
        return 'unknown (no date in version)'
    ours, theirs = INSTALLED[:8], m[1]
    return 'NEWER' if theirs > ours else 'older' if theirs < ours else 'same date as installed'

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--dry-run', action='store_true', help='show the request without sending it')
    ap.add_argument('--server', default='120.79.59.57:8080', help='HOST:PORT (for testing)')
    ap.add_argument('--out', default=DATA, help='folder for the raw reply')
    a = ap.parse_args()
    url = f'http://{a.server}{PATH}'
    print('POST', url)
    print('    ', json.dumps(BODY))
    if a.dry_run:
        print('Dry run: nothing sent.')
        return 0
    req = urllib.request.Request(url, json.dumps(BODY).encode(),
                                 {'Content-Type': 'application/json', 'User-Agent': 'Mozilla/5.0'})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=20) as r:
            raw = r.read(2_000_000)
    except OSError as e:
        print('Request failed:', clean(e))
        return 1
    os.makedirs(a.out, exist_ok=True)
    path = os.path.normpath(os.path.join(a.out, time.strftime('firmware-query-%Y%m%d-%H%M%S.json')))
    with open(path, 'wb') as f:
        f.write(raw)
    print('Raw reply saved to', path)
    try:
        reply = json.loads(raw)
        if reply.get('success') is not True:
            print('Server reported no success:', clean(reply))
            return 1
        items = [i for i in reply.get('data') or [] if isinstance(i, dict)]
    except (ValueError, AttributeError, TypeError):
        print('Reply was not in the expected format; see the saved file.')
        return 1
    print(f'\nInstalled protocol version: {INSTALLED}\n{len(items)} version(s) offered:')
    for i in items:
        v = str(i.get('version', ''))
        print(f"- {clean(v)}  [{compare(v)}]\n    file: {clean(i.get('fileName'))}\n    md5:  {clean(i.get('md5Encryption'))}")
    if not items:
        print('None. The server may not recognise these codes, so this does not prove you are up to date.')
    return 0

if __name__ == '__main__':
    sys.exit(main())
