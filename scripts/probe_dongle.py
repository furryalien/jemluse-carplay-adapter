#!/usr/bin/env python3
"""Read-only probe of the CarPlay adapter. Only runs while joined to SSID.
Sends pings, TCP connects, plain GET / requests and discovery queries. Changes nothing."""
import asyncio,os,re,socket,ssl,subprocess,sys,time
SSID='SmartDongle-CFE9'; OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','data',time.strftime('probe-%Y%m%d-%H%M%S.txt'))
TEST=sys.argv[2] if sys.argv[1:2]==['--test'] else None
if TEST: OUT='/dev/null'
FIRST=[80,443,8080,8000,8888,81,82,88,8081,8088,8443,5000,7000,7100,3000,9000,21,22,23,53,554,5555,1234,5353,49152]
def sh(c):
    try: return subprocess.run(c,capture_output=True,text=True,timeout=8).stdout.strip()
    except Exception as e: return f'({e})'
def ssid():
    for l in sh(['nmcli','-t','-f','ACTIVE,SSID','dev','wifi','list','--rescan','no']).splitlines():
        if l.startswith('yes:'): return l[4:]
def myip():
    m=re.search(r'inet (\d+\.\d+\.\d+\.\d+)',sh(['ip','-4','-o','addr','show','wlp1s0'])); return m and m[1]
log=None
def say(*a):
    s=' '.join(map(str,a)); print(s,flush=True); log.write(s+'\n'); log.flush()
async def tcp(ip,p,t=1.0):
    try:
        _,w=await asyncio.wait_for(asyncio.open_connection(ip,p),t); w.close(); return 'open'
    except ConnectionRefusedError: return 'refused'
    except asyncio.TimeoutError: return 'timeout'
    except OSError: return 'error'
async def scan(ip,ports,end,n=200):
    it=iter(ports); found=[]; c={}
    async def work():
        for p in it:
            if time.time()>end: return
            r=await tcp(ip,p); c[r]=c.get(r,0)+1
            if r=='open': found.append(p); say(f'  OPEN {ip}:{p}')
    await asyncio.gather(*[work() for _ in range(n)])
    say(f'  {ip}: checked {sum(c.values())} of {len(ports)} ports {c}'); return sorted(found)
async def ping(ip):
    p=await asyncio.create_subprocess_exec('ping','-c1','-W1',ip,stdout=-3,stderr=-3); return ip if await p.wait()==0 else None
async def banner(ip,p):
    for tls in (False,True):
        ctx=None
        if tls: ctx=ssl.create_default_context(); ctx.check_hostname=False; ctx.verify_mode=ssl.CERT_NONE
        w=None
        try:
            r,w=await asyncio.wait_for(asyncio.open_connection(ip,p,ssl=ctx),3)
            w.write(f'GET / HTTP/1.0\r\nHost: {ip}\r\n\r\n'.encode()); await w.drain()
            b=b''
            try:
                while len(b)<300000:
                    x=await asyncio.wait_for(r.read(4096),2)
                    if not x: break
                    b+=x
            except asyncio.TimeoutError: pass
            if b: say(f'\n--- {ip}:{p} {"TLS" if tls else "plain"}\n'+b.decode('utf8','replace')); return
        except Exception as e: say(f'--- {ip}:{p} {"TLS" if tls else "plain"}: {type(e).__name__}')
        finally:
            if w: w.close()
def udp(name,dst,pkts,src):
    s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); s.settimeout(.5)
    if src: s.setsockopt(socket.IPPROTO_IP,socket.IP_MULTICAST_IF,socket.inet_aton(src))
    try:
        for p in pkts: s.sendto(p,dst)
    except OSError as e: say(name,e); return
    end=time.time()+3; seen=set()
    while time.time()<end:
        try: d,a=s.recvfrom(9000)
        except OSError: continue
        if a[0]!=src and (a,d) not in seen: seen.add((a,d)); say(f'{name} from {a[0]}:',re.sub(rb'[^ -~]+',b' ',d).decode()[:900])
    if not seen: say(name,'no replies')
def q(n): return b'\0\0\0\0\0\1\0\0\0\0\0\0'+b''.join(bytes([len(x)])+x.encode() for x in n.split('.'))+b'\0\0\x0c\x80\x01'
async def main():
    t=time.time(); me=None
    if TEST: ips=[TEST]
    else:
        me=myip(); net=me.rsplit('.',1)[0]
        say(time.ctime(),'SSID',ssid(),'my IP',me); say(sh(['ip','route','show','dev','wlp1s0']))
        say(sh(['nmcli','-f','IP4,DHCP4','dev','show','wlp1s0']))
        up=[x for x in await asyncio.gather(*[ping(f'{net}.{i}') for i in range(1,255)]) if x]
        nb=sh(['ip','-4','neigh','show','dev','wlp1s0']); 
        arp=[l.split()[0] for l in nb.splitlines() if 'lladdr' in l]
        say('answered ping:',up); say('neighbours:\n'+'\n'.join(l for l in nb.splitlines() if 'lladdr' in l))
        ips=sorted({x for x in up+arp if x.startswith(net+'.')}-{me},key=lambda x:int(x.split('.')[-1]))
        if not ips: ips=[net+'.1']
    ips=ips[:4]; opened=[]
    rest=[p for p in range(1,65536) if p not in FIRST]
    for i,ip in enumerate(ips):
        end=time.time()+max(5,(t+60-time.time())/(len(ips)-i))
        opened+=[(ip,p) for p in await scan(ip,FIRST+rest,end)]
    async def one(ip,p):
        try: await asyncio.wait_for(banner(ip,p),12)
        except Exception as e: say(f'--- {ip}:{p}: gave up ({type(e).__name__})')
    await asyncio.gather(*[one(ip,p) for ip,p in opened[:12]])
    if not TEST:
        udp('mDNS',('224.0.0.251',5353),[q(n) for n in ('_services._dns-sd._udp.local','_airplay._tcp.local','_carplay-ctrl._tcp.local','_http._tcp.local')],me)
        udp('SSDP',('239.255.255.250',1900),[b'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 1\r\nST: ssdp:all\r\n\r\n'],me)
    say(f'DONE in {time.time()-t:.0f}s')
if not TEST:
    print('waiting for',SSID,flush=True); stop=time.time()+1800
    while not (ssid()==SSID and myip()):
        if time.time()>stop: sys.exit('Never joined '+SSID+' within 30 minutes')
        time.sleep(2)
    time.sleep(3)
log=open(OUT,'w')
asyncio.run(main())
if not TEST: sh(['notify-send','CarPlay adapter probe finished','You can switch back to your normal Wi-Fi.'])
