#!/usr/bin/env python3
"""Build the TV profile manager companion APK from local Android tools."""
import argparse, hashlib, os, shutil, subprocess, sys, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]; T=ROOT/'.toolchain'; SDK=T/'sdk'; BT=SDK/'build-tools'/'35.0.0'
J=Path(os.environ.get('Z7X_JAVA_HOME',str(T/'jdk'))); JAVA=J/'bin'/'java.exe'; JAVAC=J/'bin'/'javac.exe'; ANDROID=SDK/'platforms'/'android-35'/'android.jar'
B=ROOT/'build'/'proxy'; D=ROOT/'dist'
def run(a):
 e=dict(os.environ,JAVA_HOME=str(J),JAVA_TOOL_OPTIONS='-Dfile.encoding=UTF-8 -Duser.language=en -Duser.country=US'); p=subprocess.run([str(x) for x in a],cwd=ROOT,env=e,text=True,encoding='utf-8',errors='replace',stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 if p.stdout: print(p.stdout,end='')
 if p.returncode: raise RuntimeError(f'{Path(str(a[0])).name} failed ({p.returncode})')
def zdir(out,folder):
 with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
  for f in sorted(folder.rglob('*')):
   if f.is_file(): z.write(f,f.relative_to(folder).as_posix())
def main():
 p=argparse.ArgumentParser(); p.add_argument('--version',default='1.3.1'); p.add_argument('--version-code',type=int,default=12); args=p.parse_args()
 if B.exists(): shutil.rmtree(B)
 for p in (B,B/'gen',B/'classes',B/'dex',D): p.mkdir(parents=True,exist_ok=True)
 rz=B/'res.zip'; run([BT/'aapt2.exe','compile','--dir',ROOT/'proxy/src/main/res','-o',rz]); ra=B/'res.apk'
 run([BT/'aapt2.exe','link','-o',ra,'--manifest',ROOT/'proxy/src/main/AndroidManifest.xml','-I',ANDROID,'--java',B/'gen','--min-sdk-version','21','--target-sdk-version','35','--version-code',str(args.version_code),'--version-name',args.version,rz])
 src=sorted((ROOT/'proxy/src/main/java').rglob('*.java'))+sorted((ROOT/'shared/src').rglob('*.java'))+sorted((B/'gen').rglob('*.java')); listing=B/'sources.txt'; listing.write_text('\n'.join('"'+x.as_posix()+'"' for x in src),encoding='utf-8')
 run([JAVAC,'-encoding','UTF-8','-source','8','-target','8','-Xlint:-options','-bootclasspath',str(ANDROID)+os.pathsep+str(BT/'core-lambda-stubs.jar'),'-d',B/'classes','@'+str(listing)])
 jar=B/'classes.jar'; zdir(jar,B/'classes'); rules=B/'rules.pro'; rules.write_text('-dontobfuscate\n-keep public class com.lantern.tvproxy.** { *; }\n-keep public class com.lantern.net.** { *; }\n',encoding='utf-8')
 run([JAVA,'-cp',BT/'lib'/'d8.jar','com.android.tools.r8.R8','--release','--min-api','21','--lib',ANDROID,'--pg-conf',rules,'--output',B/'dex',jar]); apk=B/'unsigned.apk'; shutil.copy2(ra,apk)
 with zipfile.ZipFile(apk,'a',zipfile.ZIP_DEFLATED) as z:
  for f in sorted((B/'dex').glob('classes*.dex')): z.write(f,f.name)
 aligned=B/'aligned.apk'; run([BT/'zipalign.exe','-f','-p','4',apk,aligned]); key=ROOT/'signing/z7x-release.jks'; pw=ROOT/'signing/password.txt'
 if not key.exists() or not pw.exists(): raise RuntimeError('Existing browser signing identity is required; build browser first')
 out=D/f'Lantern-Proxy-TV-v{args.version}.apk'; signer=[JAVA,'-jar',BT/'lib'/'apksigner.jar']; run(signer+['sign','--ks',key,'--ks-key-alias','z7x-release','--ks-pass','file:'+str(pw),'--v1-signing-enabled','true','--v2-signing-enabled','true','--v3-signing-enabled','true','--out',out,aligned]); run(signer+['verify','--verbose',out]); run([BT/'zipalign.exe','-c','-p','4',out]); digest=hashlib.sha256(out.read_bytes()).hexdigest(); (D/(out.name+'.sha256')).write_text(digest+'  '+out.name+'\n',encoding='ascii'); print(f'Built {out}\nSHA-256 {digest}')
if __name__=='__main__':
 try: main()
 except Exception as e: print('BUILD FAILED:',e,file=sys.stderr); sys.exit(1)
