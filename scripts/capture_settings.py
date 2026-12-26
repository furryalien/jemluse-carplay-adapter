#!/usr/bin/env python3
"""Save the adapter's settings page, translations and current values. Read-only.

Requests only what the page itself loads when opened; never calls the CGI
scripts that change settings, reset, reboot or flash firmware.
Join the adapter's Wi-Fi within 30 minutes of starting this."""
import os, subprocess, sys, time, urllib.request

SSID = 'SmartDongle-CFE9'
PATHS = {'/': 'index.html', '/language.json': 'language.json',
         '/cgi-bin/getversion.cgi': 'getversion.txt'}
test = sys.argv[2] if sys.argv[1:2] == ['--test'] else None   # --test HOST:PORT OUTDIR
base = 'http://' + (test or '192.168.18.9')
root = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
out = sys.argv[3] if test else os.path.join(root, time.strftime('capture-%Y%m%d-%H%M%S'))

def ssid():
    r = subprocess.run(['nmcli', '-t', '-f', 'ACTIVE,SSID', 'dev', 'wifi', 'list', '--rescan', 'no'],
                       capture_output=True, text=True).stdout
    return next((l[4:] for l in r.splitlines() if l.startswith('yes:')), None)

if not test:
    print('waiting for', SSID, flush=True)
    stop = time.time() + 1800
    while ssid() != SSID:
        if time.time() > stop:
            sys.exit('Never joined ' + SSID)
        time.sleep(2)
    time.sleep(4)
os.makedirs(out, exist_ok=True)
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
failed = 0
for path, name in PATHS.items():
    for attempt in range(3):
        try:
            data = opener.open(base + path, timeout=8).read()
            with open(os.path.join(out, name), 'wb') as f:
                f.write(data)
            print('saved', name, len(data), 'bytes')
            break
        except OSError as e:
            err = e
            time.sleep(1)
    else:
        failed += 1
        print('FAILED', path, err)
if not test:
    try:
        subprocess.run(['notify-send', 'Adapter capture finished', 'You can switch back to your normal Wi-Fi.'])
    except OSError:
        pass
print('output in', os.path.normpath(out))
sys.exit(bool(failed))
