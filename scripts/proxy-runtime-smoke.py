#!/usr/bin/env python3
"""Deterministic HTTP/SOCKS and fail-closed checks on a disposable emulator."""
import argparse, http.client, http.server, json, pathlib, select, socket, socketserver, struct, subprocess, sys, threading, time, urllib.parse, xml.etree.ElementTree as ET
sys.stdout.reconfigure(encoding='utf-8',errors='replace')
ROOT=pathlib.Path(__file__).resolve().parents[1]
ADB=ROOT/'.toolchain/sdk/platform-tools/adb.exe'
QA=ROOT/'.toolchain/qa'; QA.mkdir(exist_ok=True)
SHOTS=ROOT/'docs/screenshots';SHOTS.mkdir(exist_ok=True)
parser=argparse.ArgumentParser();parser.add_argument('--serial',default='emulator-5582');args=parser.parse_args();SERIAL=args.serial
if not SERIAL.startswith('emulator-'):raise RuntimeError('Disposable emulator required')
ORIGIN=[];PROXY=[];SOCKS=[];CHECKS=[]
PREF='/data/user/0/com.lantern.tvbrowser/shared_prefs/lantern_browser_v1.xml'
def adb(*args):return subprocess.check_output([str(ADB),'-s',SERIAL,*args],stderr=subprocess.STDOUT).decode('utf-8',errors='replace').strip()
def check(ok,detail):
 if not ok:raise AssertionError(detail)
 CHECKS.append(detail);print('PASS:',detail,flush=True)
def shot(name):(SHOTS/name).write_bytes(subprocess.check_output([str(ADB),'-s',SERIAL,'exec-out','screencap','-p']))
def ui():
 for i in range(8):
  p='/sdcard/proxy-ui-'+str(time.time_ns())+'.xml'
  result=adb('shell','uiautomator','dump',p)
  if 'dumped' in result:return '\n'.join(n.get('text','') for n in ET.fromstring(adb('shell','cat',p)).iter('node'))
  time.sleep(.4)
 return ''
class Origin(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  ORIGIN.append({'path':self.path,'via_http_proxy':self.headers.get('X-QA-Proxy',''),'time':time.time()})
  b=b'''<!doctype html><html><head><title>Proxy Runtime Fixture</title><meta name="viewport" content="width=device-width,initial-scale=1"></head><body style="font:30px sans-serif"><button id="target" style="position:fixed;inset:0;width:100%;height:100%;font-size:30px" onclick="document.title='CENTER_CLICKED';this.textContent='CENTER_CLICKED'">Proxy Runtime Fixture - JavaScript ready</button></body></html>'''
  self.send_response(200);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(b)));self.end_headers();self.wfile.write(b)
 def log_message(self,*a):pass
class HttpProxy(http.server.BaseHTTPRequestHandler):
 def do_GET(self):
  PROXY.append({'absolute_url':self.path,'time':time.time()})
  url=urllib.parse.urlsplit(self.path);c=http.client.HTTPConnection('127.0.0.1',8765,timeout=4)
  c.request('GET',urllib.parse.urlunsplit(('','',url.path,url.query,'')),headers={'X-QA-Proxy':'yes'})
  r=c.getresponse();data=r.read();self.send_response(r.status);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(data)));self.end_headers();self.wfile.write(data);c.close()
 def log_message(self,*a):pass
def receive(sock,count):
 data=b''
 while len(data)<count:
  more=sock.recv(count-len(data))
  if not more:raise EOFError()
  data+=more
 return data
class Socks(socketserver.BaseRequestHandler):
 def handle(self):
  try:
   s=self.request;ver,n=receive(s,2);receive(s,n);s.sendall(b'\x05\x00');ver,cmd,res,typ=receive(s,4)
   if typ==1:host=socket.inet_ntoa(receive(s,4))
   elif typ==3:host=receive(s,receive(s,1)[0]).decode()
   elif typ==4:host=socket.inet_ntop(socket.AF_INET6,receive(s,16))
   else:return
   port=struct.unpack('!H',receive(s,2))[0];SOCKS.append({'host':host,'port':port,'time':time.time()})
   with socket.create_connection(('127.0.0.1' if host=='10.0.2.2' else host,port),timeout=4) as remote:
    s.sendall(b'\x05\x00\x00\x01\x7f\x00\x00\x01\x00\x00');s.settimeout(None);remote.settimeout(None)
    while True:
     ready,_,_=select.select([s,remote],[],[],8)
     if not ready:return
     for source in ready:
      data=source.recv(65536)
      if not data:return
      (remote if source is s else s).sendall(data)
  except (OSError,EOFError):pass
class TCP(socketserver.ThreadingTCPServer):allow_reuse_address=True;daemon_threads=True
servers=[http.server.ThreadingHTTPServer(('0.0.0.0',8765),Origin),http.server.ThreadingHTTPServer(('127.0.0.1',8899),HttpProxy),TCP(('127.0.0.1',8900),Socks)]
for server in servers:threading.Thread(target=server.serve_forever,daemon=True).start()
print(adb('root'),flush=True);adb('wait-for-device');time.sleep(.5)
adb('shell','am','force-stop','com.lantern.tvbrowser');original=adb('shell','cat',PREF);uid=adb('shell','stat','-c','%u',PREF)
(QA/('prefs-backup-'+SERIAL+'.xml')).write_text(original,encoding='utf-8')
for port in [8765,8899,8900]:adb('reverse','tcp:'+str(port),'tcp:'+str(port))
def prefs(enabled,scheme='http',port=8899,schema=1):
 adb('shell','am','force-stop','com.lantern.tvbrowser')
 root=ET.fromstring(original)
 values={'proxy_enabled':('boolean','true' if enabled else 'false'),'proxy_host':('string','127.0.0.1'),'proxy_port':('string',str(port)),'proxy_scheme':('string',scheme),'schema':('int',str(schema))}
 for child in list(root):
  if child.get('name') in values:root.remove(child)
 for name,(tag,value) in values.items():
  child=ET.SubElement(root,tag,{'name':name})
  if tag=='string':child.text=value
  else:child.set('value',value)
 file=QA/('prefs-'+SERIAL+'.xml');file.write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True));adb('push',str(file),PREF);adb('shell','chown',uid+':'+uid,PREF);adb('shell','chmod','660',PREF)
def navigate(path):
 print(adb('shell','am','start','-W','-a','android.intent.action.VIEW','-d','http://10.0.2.2:8765/'+path,'-n','com.lantern.tvbrowser/.MainActivity'),flush=True)
def wait_path(path,seconds=8):
 end=time.time()+seconds
 while time.time()<end:
  if any(r['path']=='/'+path for r in ORIGIN):return True
  time.sleep(.15)
 return False
try:
 adb('logcat','-c');prefs(True);navigate('http-proxy')
 check(wait_path('http-proxy'),'HTTP proxy page reached origin')
 check(any('http://10.0.2.2:8765/http-proxy'==r['absolute_url'] for r in PROXY),'HTTP proxy logged the absolute nonloopback target URL')
 check(any(r['path']=='/http-proxy' and r['via_http_proxy']=='yes' for r in ORIGIN),'Origin confirms proxied request marker')
 time.sleep(1.2)
 shot('api30-http-proxy.png')
 adb('shell','input','keyevent','22');adb('shell','input','keyevent','23');time.sleep(.5)
 check('CENTER_CLICKED' in ui(),'D-pad right and short center clicked the JavaScript fixture')
 adb('shell','input','keyevent','--longpress','23');time.sleep(1)
 check('浏览工具' in ui(),'Long center opens browser tools')
 shot('api30-remote-menu.png');prefs(True,'http',8901);navigate('wrong-http-port');time.sleep(4)
 check(not any(r['path']=='/wrong-http-port' for r in ORIGIN),'Closed HTTP proxy port produces no direct origin request')
 shot('api30-http-fail-closed.png');prefs(True,'socks',8900);navigate('socks-proxy')
 check(wait_path('socks-proxy'),'SOCKS5 proxy page reached origin')
 check(any(r['host']=='10.0.2.2' and r['port']==8765 for r in SOCKS),'SOCKS5 handshake recorded correct destination')
 prefs(True,'socks',8901);navigate('wrong-socks-port');time.sleep(4)
 check(not any(r['path']=='/wrong-socks-port' for r in ORIGIN),'Closed SOCKS proxy port produces no direct origin request')
 prefs(False,schema=2);adb('shell','am','start','-W','-n','com.lantern.tvbrowser/.MainActivity');time.sleep(.6);adb('shell','input','keyevent','82');time.sleep(.6)
 text=ui();check('数据版本保护已启用' in text and '浏览工具' not in text,'Future schema startup blocks hardware-menu editing')
 shot('api30-schema-protection.png')
 check('FATAL EXCEPTION' not in adb('logcat','-d','-s','AndroidRuntime:E'),'No fatal Android runtime exception')
 report={'serial':SERIAL,'checks':CHECKS,'webview':adb('shell','dumpsys','webviewupdate'),'origin_requests':ORIGIN,'http_proxy_requests':PROXY,'socks_connects':SOCKS}
 (ROOT/'docs/runtime-api30-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
 print('All proxy smoke tests passed.',flush=True)
finally:
 adb('shell','am','force-stop','com.lantern.tvbrowser');file=QA/('restore-'+SERIAL+'.xml');file.write_text(original,encoding='utf-8');adb('push',str(file),PREF);adb('shell','chown',uid+':'+uid,PREF);adb('shell','chmod','660',PREF)
 for server in servers:server.shutdown()
