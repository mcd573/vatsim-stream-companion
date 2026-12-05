import sys, shutil, os, ctypes, ssl, re, gzip, json, time, threading, urllib.request, math, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
BASE = Path(sys.executable if getattr(sys, 'frozen', False) else __file__).resolve().parent
ROOT = BASE / 'web'
DATA = Path(os.environ.get('LOCALAPPDATA', str(Path.home() / '.local' / 'share'))) / 'VATSIM Stream Companion'
DATA.mkdir(parents=True, exist_ok=True)
for filename in ('settings.json', 'appearance.json'):
    if not (DATA / filename).exists() and (BASE / filename).is_file():
        shutil.copy2(BASE / filename, DATA / filename)
if not all((ROOT / name).is_file() for name in ('dashboard.html','header.html','vertical.html','traffic.html','overlay.html','control.html','appearance.js','appearance-ui.js')):
    
    if os.name=='nt':ctypes.windll.user32.MessageBoxW(None,'Missing web files. Keep the web folder beside the executable.','VATSIM Stream Companion',0x10)
    raise SystemExit(1)
full_feed={}; raw_db=b""
settings={"cid":"","airport":"","ptt_enabled":True,"ptt_key":"F20"}
try: settings.update(json.loads((DATA/"settings.json").read_text()))
except (OSError,ValueError): pass
APPEARANCE_DEFAULTS = {'primary': '#ff65c3', 'secondary': '#55ddf5', 'purple': '#a879ff', 'background': '#120d2b', 'font': 'Original', 'opacity': 100, 'glow': 100, 'tx': '#ff65c3', 'transition': 150, 'rotation': 8, 'eta': True, 'fade': 350, 'scroll': 12, 'atis': 5, 'atisGlow': 100, 'border': 6, 'headerSize': 100, 'mobileSize': 100, 'showAtis': True, 'showTimer': True}
appearance_store={'appearance':dict(APPEARANCE_DEFAULTS),'profiles':{}}
def validate_appearance(v):
    if not isinstance(v,dict):raise ValueError('Invalid appearance')
    out=dict(APPEARANCE_DEFAULTS)
    for k,d in out.items():
        x=v.get(k,d)
        if isinstance(d,bool):assert type(x) is bool
        elif isinstance(d,int):
            lo,hi={'opacity':(0,100),'glow':(0,100),'transition':(0,1000),'rotation':(2,60),'fade':(0,2000),'scroll':(3,60),'atis':(1,20),'atisGlow':(0,100),'border':(1,12),'headerSize':(80,110),'mobileSize':(80,110)}[k]
            assert type(x) is int and lo<=x<=hi
        elif k=='font':assert x in ('Original','Rajdhani','Orbitron','Barlow Condensed','Share Tech Mono','Segoe UI','Consolas','Arial')
        else:assert isinstance(x,str) and re.fullmatch(r'#[0-9a-fA-F]{6}',x)
        out[k]=x
    return out
def validate_store(v):
    profiles=v.get('profiles',{});assert isinstance(profiles,dict) and len(profiles)<=50
    assert all(isinstance(k,str) and 0<len(k)<=60 for k in profiles)
    return {'appearance':validate_appearance(v['appearance']),'profiles':{k:validate_appearance(a) for k,a in profiles.items()}}
try:appearance_store=validate_store(json.loads((DATA/'appearance.json').read_text()))
except Exception:pass
state={'callsign':'','mode':'flight','visible':False,'demo':False}
lock=threading.Lock(); pilots=[]; airports={}; feed_ok=False; feed_error="Waiting for first feed response"; last_feed=0

ptt = {'active':False,'available':False,'error':'Starting input listener'}
def ptt_worker():
    if os.name != 'nt':
        ptt.update(active=False,available=False,error='PTT requires Windows');return
    try:
        get_key=ctypes.windll.user32.GetAsyncKeyState
        get_key.argtypes=[ctypes.c_int];get_key.restype=ctypes.c_short
        while True:
            key=settings.get('ptt_key','F20')
            vk=0x70+int(key[1:])-1
            active=bool(get_key(vk)&0x8000) and settings.get('ptt_enabled',True)
            with lock:ptt.update(active=active,available=True,error='')
            time.sleep(.015)
    except Exception as e:
        with lock:ptt.update(active=False,available=False,error=str(e))

def fetch(url):
    try:return fetch_with_context(url,ssl.create_default_context())
    except urllib.error.URLError:
        try:import certifi
        except ImportError:raise
        return fetch_with_context(url,ssl.create_default_context(cafile=certifi.where()))
def fetch_with_context(url,context):
    with urllib.request.urlopen(urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0 AircraftSpotlight/2.0','Accept':'*/*','Accept-Encoding':'identity'}),timeout=12,context=context) as r:
        data=r.read();return gzip.decompress(data) if data.startswith(b'\x1f\x8b') else data
def worker():
    global pilots,feed_ok,feed_error,last_feed,full_feed
    while True:
        try:
            data=json.loads(fetch('https://data.vatsim.net/v3/vatsim-data.json'))
            if not isinstance(data.get('pilots'),list):raise ValueError('Missing pilots list')
            with lock:full_feed=data;pilots=data['pilots'];feed_ok=True;feed_error='';last_feed=time.time()
        except Exception as e:
            with lock:feed_ok=False;feed_error=str(e)
            print('VATSIM feed:',repr(e),flush=True)
        time.sleep(15)
def airport_worker():
    global airports,raw_db
    while True:
        if not airports:
            try:
                section=''; db={}
                raw_db=fetch('https://raw.githubusercontent.com/vatsimnetwork/vatspy-data-project/master/VATSpy.dat')
                for line in raw_db.decode('utf-8-sig').splitlines():
                    if line.startswith('['):section=line.strip()
                    if section!='[Airports]' or line.startswith(';'):continue
                    p=line.split('|')
                    if len(p)>=7 and p[6].strip()=='0':
                        try:db[p[0].strip().upper()]=(float(p[2]),float(p[3]))
                        except ValueError:pass
                airports=db
            except Exception as e:print("Airport database:",e,flush=True)
        time.sleep(60)
def dist(a,b):
    if not a or not b:return None
    try:
        x,y=map(math.radians,a);u,v=map(math.radians,b)
        return 3440.065*2*math.asin(min(1,math.sqrt(math.sin((u-x)/2)**2+math.cos(x)*math.cos(u)*math.sin((v-y)/2)**2)))
    except (TypeError,ValueError):return None
def snapshot():
    with lock:s=state.copy()
    s.update(feed_ok=feed_ok,feed_error=feed_error,airport_count=len(airports))
    if not s['visible']:return s
    if s['demo']:
        s.update(pilot={'callsign':'DAL1248','altitude':18000,'groundspeed':310,'flight_plan':{'departure':'KATL','arrival':'KDTW','altitude':'35000','cruise_tas':'450','route':'POUNC J43 VXV J91'}},remaining=82 if s['mode']=='flight' else 515,progress=.84 if s['mode']=='flight' else 0);return s
    if not last_feed or time.time()-last_feed>90:return dict(s,error='VATSIM DATA UNAVAILABLE')
    p=next((p for p in pilots if p.get('callsign')==s['callsign']),None)
    if not p:return dict(s,error='AIRCRAFT NOT ONLINE')
    f=p.get('flight_plan') or {}; a=airports.get(str(f.get('departure','')).upper());b=airports.get(str(f.get('arrival','')).upper());total=dist(a,b);remaining=total if s['mode']=='ground' else dist((p.get('latitude'),p.get('longitude')),b)
    return dict(s,pilot=p,remaining=remaining,progress=0 if s['mode']=='ground' else max(0,min(1,1-remaining/total)) if remaining is not None and total else None)

_atis_db_cache=(None,[],[])
def atis_status():
    global _atis_db_cache
    with lock:
        c=next((c for c in full_feed.get('controllers',[]) if str(c.get('cid'))==settings['cid'] and c.get('facility',0)>0),{})
        call=c.get('callsign','')
        config=settings.get('atis_profiles',{}).get(call,{'mode':'auto','airport':'','favorites':[],'interval':15})
        ok=bool(feed_ok and time.time()-last_feed<90)
        parts=call.split('_');prefix=parts[0];kind=parts[-1]
        ids={prefix,'K'+prefix};rows=[];section=''
        if _atis_db_cache[0] is not raw_db:
            firs=[]
            for line in raw_db.decode('utf-8-sig',errors='replace').splitlines():
                if line.startswith('['):section=line.strip()
                p=[x.strip() for x in line.split('|')]
                if section=='[FIRs]' and len(p)>=3:firs.append(p)
                if section=='[Airports]' and len(p)>=7 and p[6]=='0':rows.append(p)
            _atis_db_cache=(raw_db,rows,firs)
        _,rows,firs=_atis_db_cache
        ids.update(p[0] for p in firs if p[2]==prefix)
        names={p[0]:p[1] for p in rows}
        aliases={p[4]:p[0] for p in rows if p[4]}
        if kind in ('CTR','FSS'):codes={p[0] for p in rows if p[5] in ids};scope='Entire FIR / ARTCC'
        elif kind in ('APP','DEP') and prefix in ('DTW','D21'):
            codes=set('KDTW KYIP KDET KPTK KARB KTTF KONZ K1D2 K44G K45G K3DA K57D K7D2 K9G2'.split());scope='Estimated Detroit terminal coverage'
        else:
            codes={aliases.get(prefix,'K'+prefix if len(prefix)==3 else prefix)} if call else set();scope='Primary airport only'
        codes.update(config.get('favorites',[]))
        codes.update(a.get('airport','') for a in layout.get('items',[]) if a.get('type')=='ATIS' and a.get('airport'))
        if config.get('airport'):codes.add(config['airport'])
        if settings.get('airport'):codes.add(settings['airport'])
        result={a:dict(code=a,name=names.get(a,a),dep='',arr='',atis='',text=[],inbound=0) for a in codes}
        if ok and call:
            for a in sorted(full_feed.get('atis',[]),key=lambda a:str(a.get('last_updated',''))):
                p=str(a.get('callsign','')).upper().split('_');code=aliases.get(p[0],p[0])
                if code not in result or p[-1]!='ATIS':continue
                letter=str(a.get('atis_code','')).upper()
                if not re.fullmatch(r'[A-Z]',letter):continue
                k='dep' if 'D' in p or 'DEP' in p else 'arr' if 'A' in p or 'ARR' in p else 'atis'
                result[code][k]=letter
                result[code]['text'].append(' '.join(str(x) for x in (a.get('text_atis') or [])))
            for p in pilots:
                dest=str((p.get('flight_plan') or {}).get('arrival','')).upper()
                dest=aliases.get(dest,dest)
                if dest in result:result[dest]['inbound']+=1
        return dict(callsign=call,feed_ok=ok,scope=scope,config=config,airports=sorted(result.values(),key=lambda a:a['code']))

def mobile_status():
    with lock:
        c=next((c for c in full_feed.get('controllers',[]) if str(c.get('cid'))==settings['cid'] and c.get('facility',0)>0),{})
        call=c.get('callsign','').split('_')
        codes=set()
        if len(call)>1:
            prefix,kind=call[0],call[-1]
            if kind in ('CTR','FSS'):
                section=''; ids={prefix,'K'+prefix}; rows=[]
                for line in raw_db.decode('utf-8-sig',errors='replace').splitlines():
                    if line.startswith('['):section=line.strip()
                    p=line.split('|')
                    if section=='[FIRs]' and len(p)>=3 and p[2].strip()==prefix:ids.add(p[0].strip())
                    if section=='[Airports]' and len(p)>=7 and p[6].strip()=='0':rows.append(p)
                for p in rows:
                    if p[5].strip() in ids:codes.update((p[0].strip(),p[4].strip()))
            elif kind in ('APP','DEP') and prefix in ('DTW','D21'):
                codes.update('KDTW KYIP KDET KPTK KARB KTTF KONZ K1D2 K44G K45G K3DA K57D K7D2 K9G2'.split())
                codes.update(x[1:] for x in list(codes))
            elif kind in ('APP','DEP','TWR','GND','DEL'):
                codes={prefix,'K'+prefix} if len(prefix)==3 else {prefix}
        codes.discard('')
        counts=[sum(str((p.get('flight_plan') or {}).get(k,'')).strip().upper() in codes for p in pilots) for k in ('departure','arrival')] if codes else [None,None]
        return dict(controller=dict({k:c.get(k) for k in ('callsign','frequency','logon_time')},name=({'TWR':'Metro Tower','GND':'Metro Ground','DEL':'Metro Delivery','APP':'Detroit Approach','DEP':'Detroit Departure'}.get(call[-1],'') if call[0]=='DTW' else '')),feed_ok=bool(feed_ok and time.time()-last_feed<90),counts=counts,state=state.copy(),profiles=sorted(appearance_store['profiles']),appearance=appearance_store['appearance'].copy())

def mobile_action(v):
    if v.get('action')=='atis':
        airport=v['airport'];call=v['callsign']
        if not isinstance(airport,str) or not re.fullmatch(r'[A-Z0-9]{3,4}',airport):raise ValueError()
        status=atis_status()
        if not status['feed_ok'] or not call or call!=status['callsign'] or airport not in {a['code'] for a in status['airports']}:raise ValueError()
        with lock:
            profiles=dict(settings.get('atis_profiles',{}))
            if call not in profiles and len(profiles)>=200:raise ValueError()
            profiles[call]=dict(status['config'],mode='manual',airport=airport)
            updated=dict(settings,atis_profiles=profiles)
            tmp=DATA/'settings.tmp';tmp.write_text(json.dumps(updated));tmp.replace(DATA/'settings.json');settings.update(updated)
        return
    with lock:
        action=v['action']
        if action=='spotlight':
            c=v['callsign'];mode=v['mode']
            if not isinstance(c,str) or not re.fullmatch(r'[A-Z0-9]{1,16}',c) or mode not in ('ground','flight'):raise ValueError()
            state.update(callsign=c,mode=mode,visible=True,demo=False)
        elif action=='clear':state.update(visible=False,demo=False)
        elif action in ('profile','toggle'):
            a=appearance_store['appearance'].copy()
            if action=='profile':a=appearance_store['profiles'][v['name']].copy()
            else:
                if v['name'] not in ('showAtis','showTimer','eta') or type(v['value']) is not bool:raise ValueError()
                a[v['name']]=v['value']
            updated=dict(appearance_store,appearance=validate_appearance(a))
            tmp=DATA/'appearance.tmp';tmp.write_text(json.dumps(updated,indent=2));tmp.replace(DATA/'appearance.json');appearance_store.update(updated)
        else:raise ValueError()

def mobile_search(v):
    q=v['query'].upper()
    if not re.fullmatch(r'[A-Z0-9]{1,16}',q):raise ValueError()
    with lock:return sorted(p['callsign'] for p in pilots if q in p.get('callsign',''))[:30]

from mobile import Mobile
mobile=Mobile(mobile_status,mobile_action,mobile_search,atis_status)

from studio import validate as validate_layout, DEFAULT as DEFAULT_LAYOUT
from updater import VERSION
layout=DEFAULT_LAYOUT.copy()
try:layout=validate_layout(json.loads((DATA/'header-layout.json').read_text()))
except (OSError,ValueError,KeyError,TypeError):pass

class Handler(BaseHTTPRequestHandler):
    def send(self,data,kind='application/json',status=200):
        self.send_response(status);self.send_header('Content-Type',kind);self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
    def do_GET(self):
        if self.path=='/atis-management':self.send(json.dumps(atis_status()).encode());return
        if self.path=='/app-version':self.send(json.dumps({'version':VERSION}).encode());return
        if self.path=='/header-layout':
            with lock:data=json.dumps(layout).encode()
            self.send(data);return
        if self.path=='/header-data':
            s=mobile_status()
            with lock:s.update(ptt=ptt.copy())
            self.send(json.dumps(s).encode());return
        if self.path.split('?',1)[0]=='/mobile-qr':
            if self.headers.get('Host')!='127.0.0.1:8766':self.send(b'{}',status=403);return
            info=mobile.info()
            if not info['enabled']:self.send(b'{}',status=404);return
            import io, qrcode
            image=qrcode.make('http://'+info['address']+':8767/mobile#'+info['key'])
            buf=io.BytesIO();image.save(buf,format='PNG');self.send(buf.getvalue(),'image/png');return
        if self.path=='/mobile-config':
            if self.headers.get('Host')!='127.0.0.1:8766':self.send(b'{}',status=403);return
            self.send(json.dumps(mobile.info()).encode());return
        if self.path=='/appearance':
            with lock:data=json.dumps(appearance_store).encode()
            self.send(data);return
        if self.path=='/appearance.js':self.send((ROOT/'appearance.js').read_bytes(),'application/javascript');return
        if self.path=='/appearance-ui.js':self.send((ROOT/'appearance-ui.js').read_bytes(),'application/javascript');return
        if self.path=='/ptt':
            with lock: value=dict(ptt)
            self.send(json.dumps(value).encode());return
        if self.path=='/settings':self.send(json.dumps(settings).encode());return
        if self.path=='/feed':self.send(json.dumps(full_feed).encode(),status=200 if last_feed and time.time()-last_feed<90 else 503);return
        if self.path=='/airports':self.send(raw_db,'text/plain',200 if raw_db else 503);return
        if self.path=='/dashboard-status':
            c=next((c for c in full_feed.get('controllers',[]) if str(c.get('cid'))==settings['cid'] and c.get('facility',0)>0),{})
            self.send(json.dumps(dict(controller=c,feed_ok=feed_ok,feed_error=feed_error,airport_count=len(airports))).encode());return
        if self.path=='/state':self.send(json.dumps(snapshot()).encode());return
        name={'/':'dashboard.html','/control':'dashboard.html','/overlay':'overlay.html','/header':'header.html','/vertical':'vertical.html','/traffic':'traffic.html','/spotlight-control':'control.html'}.get(self.path)
        if name:self.send((ROOT/name).read_bytes(),'text/html; charset=utf-8')
        else:self.send(b'Not found','text/plain',404)
    def do_POST(self):
        if self.path=='/atis-management':
            if self.headers.get('Host')!='127.0.0.1:8766' or self.headers.get('Origin')!='http://127.0.0.1:8766':self.send(b'{}',status=403);return
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<16000
                v=json.loads(self.rfile.read(n));call=v['callsign'];assert re.fullmatch(r'[A-Z0-9_]{1,40}',call)
                assert v['mode'] in ('auto','manual','rotate','traffic')
                assert re.fullmatch(r'[A-Z0-9]{0,4}',v['airport'])
                assert type(v['interval']) is int and 5<=v['interval']<=120
                assert isinstance(v['favorites'],list) and len(v['favorites'])<=100 and all(re.fullmatch(r'[A-Z0-9]{3,4}',a) for a in v['favorites'])
                with lock:
                    profiles=dict(settings.get('atis_profiles',{}));assert call in profiles or len(profiles)<200
                    profiles[call]={k:v[k] for k in ('mode','airport','interval','favorites')}
                    updated=dict(settings,atis_profiles=profiles)
                    tmp=DATA/'settings.tmp';tmp.write_text(json.dumps(updated));tmp.replace(DATA/'settings.json');settings.update(updated)
                self.send(b'{}')
            except Exception:self.send(b'{}',status=400)
            return
        if self.path=='/header-layout':
            if self.headers.get('Host')!='127.0.0.1:8766' or self.headers.get('Origin')!='http://127.0.0.1:8766':self.send(b'{}',status=403);return
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<100000
                v=validate_layout(json.loads(self.rfile.read(n)))
                with lock:
                    tmp=DATA/'header-layout.tmp';tmp.write_text(json.dumps(v,indent=2));tmp.replace(DATA/'header-layout.json');layout.update(v)
                self.send(b'{}')
            except (OSError,ValueError,KeyError,TypeError,AssertionError):self.send(b'{}',status=400)
            return
        if self.path=='/mobile-config':
            if self.headers.get('Host')!='127.0.0.1:8766' or self.headers.get('Origin')!='http://127.0.0.1:8766':self.send(b'{}',status=403);return
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<4096
                v=json.loads(self.rfile.read(n));assert type(v['enabled']) is bool
                self.send(json.dumps(mobile.configure(v['enabled'],v.get('address',''))).encode())
            except (OSError,ValueError,AssertionError,KeyError,TypeError) as e:self.send(json.dumps({'error':str(e)}).encode(),status=400)
            return
        if self.path not in ('/state','/browser-feed','/settings','/ptt-settings','/appearance') or self.headers.get('Origin')!='http://127.0.0.1:8766':self.send(b'{}',status=403);return
        if self.path=='/appearance':
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<100000
                v=validate_store(json.loads(self.rfile.read(n)))
                with lock:
                    tmp=DATA/'appearance.tmp';tmp.write_text(json.dumps(v,indent=2));tmp.replace(DATA/'appearance.json');appearance_store.update(v)
                self.send(b'{}')
            except Exception:self.send(b'{}',status=400)
            return
        if self.path=='/ptt-settings':
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<4096
                v=json.loads(self.rfile.read(n));assert type(v['ptt_enabled']) is bool;assert re.fullmatch(r'F(?:[1-9]|1[0-9]|2[0-4])',v['ptt_key'])
                with lock:
                    updated=dict(settings,ptt_enabled=v['ptt_enabled'],ptt_key=v['ptt_key']);(DATA/'settings.json').write_text(json.dumps(updated));settings.update(updated)
                self.send(b'{}')
            except Exception:self.send(b'{}',status=400)
            return
        if self.path=='/settings':
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<4096
                v=json.loads(self.rfile.read(n));assert re.fullmatch(r'\d{1,10}',v['cid']);assert re.fullmatch(r'(?:[A-Z]{3,4})?',v['airport'])
                with lock:
                    v=dict(settings,cid=v['cid'],airport=v['airport']);(DATA/'settings.json').write_text(json.dumps(v));settings.update(v)
                self.send(b'{}')
            except Exception:self.send(b'{}',status=400)
            return
        if self.path=='/browser-feed':
            global pilots,last_feed,feed_ok,feed_error,full_feed
            try:
                n=int(self.headers.get('Content-Length',0));assert 0<n<20000000
                data=json.loads(self.rfile.read(n));assert all(isinstance(data.get(k),list) for k in ('pilots','controllers','atis'))
                with lock:full_feed=data;pilots=data['pilots'];last_feed=time.time();feed_ok=True;feed_error=''
                self.send(b'{}')
            except Exception:self.send(b'{}',status=400)
            return
        try:
            n=int(self.headers.get('Content-Length',0));assert 0<n<4096
            s=json.loads(self.rfile.read(n));c=str(s.get('callsign','')).strip().upper();assert len(c)<=16 and (not c or c.isalnum());assert s['mode'] in ('ground','flight')
            with lock:state.update(callsign=c,mode=s['mode'],visible=bool(s['visible']),demo=bool(s.get('demo')))
            self.send(b'{}')
        except Exception:self.send(b'{}',status=400)
    def log_message(self,*args):pass
def desktop_main():
    import logging
    import pystray
    import webview
    from updater import Updater, VERSION
    from PIL import Image
    logging.basicConfig(filename=str(DATA/'companion.log'), level=logging.INFO, format='%(asctime)s %(levelname)s %(message)s')
    server=ThreadingHTTPServer(('127.0.0.1',8766),Handler)
    server.daemon_threads=True
    base_url='http://127.0.0.1:8766'
    exiting=threading.Event()
    ready=threading.Event()
    window_file=DATA/'window.json'
    try:
        geometry=json.loads(window_file.read_text())
        width=max(720,min(1600,int(geometry['width'])))
        height=max(480,min(1000,int(geometry['height'])))
    except (OSError,ValueError,KeyError,TypeError):
        width,height=1100,800
    webview.settings['ALLOW_DOWNLOADS']=True
    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER']=True
    dashboard=webview.create_window('VATSIM Stream Companion',base_url+'/control',
        width=width,height=height,min_size=(720,480),hidden='--minimized' in sys.argv,
        background_color='#120d2b')
    spotlight=webview.create_window('Aircraft Spotlight',base_url+'/spotlight-control',
        width=560,height=520,min_size=(420,360),hidden=True,background_color='#120d2b')
    def save_size(w,h):
        try:
            if w>=720 and h>=480:
                window_file.write_text(json.dumps({'width':w,'height':h}))
        except OSError:
            logging.exception('Could not save window size')
    dashboard.events.resized += save_size
    def hide_on_close(window):
        def closing():
            if exiting.is_set():return True
            window.hide()
            return False
        return closing
    dashboard.events.closing += hide_on_close(dashboard)
    spotlight.events.closing += hide_on_close(spotlight)
    def open_window(window):
        def show(icon,item):
            if ready.wait(10) and not exiting.is_set():
                window.show()
                window.restore()
        return show
    def quit_app(icon,item):
        exiting.set()
        icon.stop()
        for window in (spotlight,dashboard):
            try:window.destroy()
            except Exception:logging.exception('Window shutdown')
    updater=Updater(BASE,lambda:quit_app(icon,None))
    resource=Path(getattr(sys,'_MEIPASS',BASE))/'companion.png'
    icon=pystray.Icon('VATSIM Stream Companion',Image.open(resource).copy(),'VATSIM Stream Companion',menu=pystray.Menu(
        pystray.MenuItem('Open dashboard',open_window(dashboard),default=True),
        pystray.MenuItem('Aircraft Spotlight',open_window(spotlight)),
        pystray.MenuItem('Open settings folder',lambda icon,item: os.startfile(str(DATA))),
        pystray.MenuItem('Check for updates',lambda icon,item: threading.Thread(target=updater.check,args=(True,),daemon=True).start()),
        pystray.MenuItem('Version '+VERSION,None,enabled=False),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Exit companion',quit_app)))
    def start_tray():
        ready.set()
        threading.Thread(target=updater.loop,args=(exiting,),daemon=True).start()
        threading.Thread(target=icon.run,daemon=True).start()
    try:
        for target in (server.serve_forever,ptt_worker,worker,airport_worker):
            threading.Thread(target=target,daemon=True).start()
        webview.start(start_tray,gui='edgechromium',debug=False,private_mode=False,storage_path=str(DATA/'webview'))
    finally:
        exiting.set()
        icon.stop()
        mobile.configure(False)
        server.shutdown();server.server_close()

if __name__=='__main__':
    try:
        desktop_main()
    except Exception as exc:
        import traceback
        with (DATA/'companion.log').open('a',encoding='utf-8') as log:log.write(traceback.format_exc())
        if os.name=='nt':ctypes.windll.user32.MessageBoxW(None,str(exc)+'\nSee companion.log in your settings folder. If already running, exit the existing companion first.','VATSIM Stream Companion',0x10)
        else:raise
