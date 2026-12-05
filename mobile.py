"""Opt-in LAN controller; separate listener, no desktop endpoints."""
import secrets, socket, ipaddress, threading, json, hmac, time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

PAGE = r'''<!doctype html><html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Mobile Companion</title><style>
*{box-sizing:border-box}body{background:#120d2b;color:#f4efff;font:16px system-ui;margin:0;padding:16px}main{max-width:520px;margin:auto}section{background:#211447;border:1px solid #49356b;border-radius:12px;padding:16px;margin:12px 0}h1,h2{color:#ff65c3}h1{font-size:22px}h2{font-size:16px}input,button,select{font:inherit;color:#f4efff;background:#120d2b;border:1px solid #a879ff;border-radius:8px;padding:12px;min-height:48px;width:100%;margin:5px 0}button{cursor:pointer}label{display:block;padding:8px 0}input[type=checkbox]{width:24px;min-height:24px;vertical-align:middle}#position{color:#55ddf5;font-size:25px}small{color:#c3a7ff} [hidden]{display:none!important}</style><main><h1>VATSIM · MOBILE CONTROL</h1><section id="pair"><h2>Connect</h2><input id="key" placeholder="Pairing code" autocomplete="off" autocapitalize="none"><button id="connect">Connect</button></section><div id="controls" hidden><section><div id="position">Connecting…</div><p id="facility"></p><p id="session"></p><small id="traffic"></small></section><section><h2>Aircraft spotlight</h2><input id="search" placeholder="Search callsign" maxlength="16" autocapitalize="characters"><select id="results"><option value="">Search results</option></select><select id="mode"><option value="flight">In flight</option><option value="ground">On ground</option></select><button id="show">Show aircraft</button><button id="clear">Clear spotlight</button><small id="active"></small></section><section><h2>ATIS airport</h2><select id="atisAirport"></select><button id="atisSelect">Display airport</button><small id="atisInfo"></small></section><section><h2>Appearance</h2><select id="profiles"></select><button id="load">Load profile</button><label><input type="checkbox" id="showAtis"> Show ATIS</label><label><input type="checkbox" id="showTimer"> Show session timer</label><label><input type="checkbox" id="eta"> Show arrival ETA</label></section><button id="disconnect">Disconnect</button></div><p id="message" role="status"></p></main><script>
const $=id=>document.getElementById(id);let key='',busy=false,searchSeq=0,atisCall='';
async function api(path,body){const r=await fetch(path,{method:body===undefined?'GET':'POST',headers:{'X-Pairing-Key':key,'Content-Type':'application/json'},body:body===undefined?undefined:JSON.stringify(body),cache:'no-store'});if(r.status===403){key='';$('controls').hidden=true;$('pair').hidden=false;throw Error('Pairing expired or incorrect')}if(!r.ok)throw Error('Request failed: '+r.status);return r.json()}
async function refresh(){if(!key||busy)return;busy=true;try{const s=await api('/status');$('pair').hidden=true;$('controls').hidden=false;$('position').textContent=s.controller.callsign?s.controller.callsign+' · '+s.controller.frequency:'Not controlling';$('facility').textContent=s.controller.name||'';const t=Math.max(0,Math.floor((Date.now()-Date.parse(s.controller.logon_time))/1000));$('session').textContent=Number.isFinite(t)?'Session · '+[Math.floor(t/3600),Math.floor(t/60)%60,t%60].map(x=>String(x).padStart(2,'0')).join(':'):'Session · —';$('traffic').textContent=s.feed_ok?'Filed traffic · '+s.counts.map(x=>x===null?'—':x).join(' departures / ')+' arrivals':'Feed unavailable';$('active').textContent=s.state.visible?'Showing '+s.state.callsign:'Spotlight hidden';const old=$('profiles').value;$('profiles').replaceChildren(new Option('Select profile',''),...s.profiles.map(x=>new Option(x,x)));$('profiles').value=old;for(const k of ['showAtis','showTimer','eta'])$(k).checked=s.appearance[k];const a=await api('/atis');const oldAirport=$('atisAirport').value;atisCall=a.callsign;$('atisAirport').replaceChildren(new Option('Select airport',''),...a.airports.filter(x=>x.dep||x.arr||x.atis).map(x=>new Option(x.code+' · '+[x.dep,x.arr,x.atis].filter(Boolean).join(' / '),x.code)));$('atisAirport').value=oldAirport||a.config.airport;$('atisSelect').disabled=!a.feed_ok||!atisCall;$('atisInfo').textContent=a.config.mode+' · '+(a.config.airport||'Automatic');$('message').textContent='Connected'}catch(e){$('message').textContent=e.message}finally{busy=false}}
$('connect').onclick=()=>{key=$('key').value.trim();$('key').value='';refresh()};$('disconnect').onclick=()=>{key='';$('controls').hidden=true;$('pair').hidden=false;$('message').textContent='Disconnected'};
async function action(body){try{await api('/action',body);await refresh()}catch(e){$('message').textContent=e.message}}
$('atisSelect').onclick=()=>action({action:'atis',callsign:atisCall,airport:$('atisAirport').value});$('show').onclick=()=>action({action:'spotlight',callsign:$('search').value.trim().toUpperCase(),mode:$('mode').value});$('clear').onclick=()=>action({action:'clear'});$('load').onclick=()=>action({action:'profile',name:$('profiles').value});for(const k of ['showAtis','showTimer','eta'])$(k).onchange=()=>action({action:'toggle',name:k,value:$(k).checked});
$('search').oninput=async()=>{const seq=++searchSeq,q=$('search').value.trim();if(!q){$('results').replaceChildren(new Option('Search results',''));return}try{const s=await api('/search',{query:q});if(seq===searchSeq)$('results').replaceChildren(new Option('Search results',''),...s.map(x=>new Option(x,x)))}catch(e){$('message').textContent=e.message}};$('results').onchange=()=>{if($('results').value)$('search').value=$('results').value};const pairing=location.hash.slice(1);if(/^[0-9a-f]{16}$/.test(pairing)){history.replaceState(null,'',location.pathname);key=pairing;refresh()}setInterval(refresh,2000);
</script></html>'''

def addresses():
    found=set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(),None,socket.AF_INET):
            ip=ipaddress.ip_address(info[4][0])
            if any(ip in ipaddress.ip_network(n) for n in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):found.add(str(ip))
    except OSError:pass
    return sorted(found)

class Mobile:
    def __init__(self, status, action, search, atis):
        self.status,self.action,self.search,self.atis=status,action,search,atis
        self.server=None
        self.key=''
        self.guard=threading.Lock()
    def info(self):
        with self.guard:
            return self._info()
    def _info(self):
        return dict(enabled=self.server is not None,addresses=addresses(),address=self.server.server_address[0] if self.server else '',key=self.key)
    def configure(self, enabled, address=''):
        with self.guard:
            if self.server:
                self.key=''
                self.server.shutdown()
                self.server.server_close()
                self.server=None
            if enabled:
                if address not in addresses():raise ValueError('Select a private LAN address')
                owner=self
                class Handler(BaseHTTPRequestHandler):
                    def setup(self):
                        super().setup()
                        self.connection.settimeout(5)
                    def reply(self,value,status=200,html=False):
                        data=value.encode() if html else json.dumps(value).encode()
                        self.send_response(status)
                        self.send_header('Content-Type','text/html; charset=utf-8' if html else 'application/json')
                        self.send_header('Content-Length',str(len(data)))
                        self.send_header('Cache-Control','no-store')
                        self.send_header('X-Content-Type-Options','nosniff')
                        self.send_header('Referrer-Policy','no-referrer')
                        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
                        self.end_headers()
                        self.wfile.write(data)
                    def valid(self):
                        host=address+':8767'
                        return self.headers.get('Host')==host and (self.headers.get('Origin') in (None,'http://'+host))
                    def auth(self):
                        key=owner.key
                        return self.valid() and bool(key) and hmac.compare_digest(self.headers.get('X-Pairing-Key','').encode(),key.encode())
                    def do_GET(self):
                        if not self.valid():return self.reply({},403)
                        if self.path in ('/','/mobile'):return self.reply(PAGE,html=True)
                        if not self.auth():return self.reply({},403)
                        if self.path=='/status':return self.reply(owner.status())
                        if self.path=='/atis':return self.reply(owner.atis())
                        self.reply({},404)
                    def do_POST(self):
                        if not self.auth() or self.headers.get('Origin')!='http://'+address+':8767':return self.reply({},403)
                        try:
                            n=int(self.headers.get('Content-Length',0))
                            if not 0<n<=4096:raise ValueError()
                            v=json.loads(self.rfile.read(n))
                            if self.path=='/action':owner.action(v);return self.reply({})
                            if self.path=='/search':return self.reply(owner.search(v))
                            self.reply({},404)
                        except (ValueError,KeyError,TypeError,AssertionError,OSError):self.reply({},400)
                    def log_message(self,*args):pass
                self.server=ThreadingHTTPServer((address,8767),Handler)
                self.server.daemon_threads=True
                self.key=secrets.token_hex(8)
                threading.Thread(target=self.server.serve_forever,daemon=True).start()
            return self._info()
