#!/usr/bin/env python3
"""Compile actual OAuth HTTP methods against offline, synthetic host doubles.

No Android, network, account files, credentials, or device access.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/GoogleSyncActivity.java'
JDK = ROOT / '.toolchain/jdk/bin'
JSON_JAR = ROOT / '.toolchain/libraries/json-test.jar'

HARNESS = r'''
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.net.URLEncoder;
import org.json.JSONObject;

public final class GoogleAuthHostHarness {
    static int assertions, cases;
    static void check(boolean ok, String label) {
        assertions++; if (!ok) throw new AssertionError(label);
    }
    static final class Request {
        final String url, method; final byte[] body; final Map<String,String> headers;
        Request(String u,String m,byte[] b,Map<String,String> h) {
            url=u;method=m;body=b==null?null:b.clone();headers=new HashMap<>(h);
        }
    }
    static final class SafeHttp {
        static final List<Request> requests=new ArrayList<>();
        static final Deque<Object> replies=new ArrayDeque<>();
        static final class Response {
            final int status; final String value;
            Response(int s,String v) { status=s;value=v; }
            String text() { return value; }
            void requireSuccess() throws Exception { if(status<200||status>=300)throw new Exception("HTTP "+status); }
        }
        static Response request(String u,String m,byte[] b,Map<String,String> h,int limit) throws Exception {
            requests.add(new Request(u,m,b,h));
            check(!replies.isEmpty(),"unexpected extra HTTP request");
            Object next=replies.remove(); if(next instanceof Exception)throw (Exception)next;
            return (Response)next;
        }
    }
    static final class Store {
        String refresh="synthetic-stored-refresh"; int reads,clears;
        String get(String key) { check(key.equals("refresh"),"only stored refresh requested");reads++;return refresh; }
        void clearAccount() { clears++;refresh=""; }
    }
    static final class Subject {
        final Store secrets=new Store();
        String access="synthetic-old-access";long accessExpiry=System.currentTimeMillis()+3600000;
        static final String TOKEN="https://offline.invalid/token";
        Map<String,String> client() { Map<String,String> c=new HashMap<>();c.put("client_id","synthetic-client");return c; }
__METHODS__
        SafeHttp.Response pendingLogin() throws Exception {
            try {
                java.lang.reflect.Method m=Subject.class.getDeclaredMethod("authorized",String.class,String.class,byte[].class,String.class,Map.class,boolean.class);
                return (SafeHttp.Response)m.invoke(this,"https://offline.invalid/userinfo","GET",null,null,null,false);
            } catch(java.lang.reflect.InvocationTargetException e) { throw (Exception)e.getCause(); }
        }
    }
    interface Work { void run() throws Exception; }
    static void failure(Work action,String expected) throws Exception {
        try { action.run();throw new AssertionError("expected bounded failure"); }
        catch(Exception e) {
            check(e.getMessage()!=null&&e.getMessage().contains(expected),"expected safe error category");
            check(!e.getMessage().contains("synthetic-"),"errors must not expose synthetic credentials");
        }
    }
    static Subject begin() {
        cases++;SafeHttp.requests.clear();SafeHttp.replies.clear();return new Subject();
    }
    static void reply(int status,String value) { SafeHttp.replies.add(new SafeHttp.Response(status,value)); }
    static void fresh() { reply(200,"{\"access_token\":\"synthetic-new-access\",\"expires_in\":3600}"); }
    static long tokenCalls() { return SafeHttp.requests.stream().filter(r->r.url.equals(Subject.TOKEN)).count(); }
    static void consumed() { check(SafeHttp.replies.isEmpty(),"all planned HTTP replies consumed"); }
    static SafeHttp.Response get(Subject s) throws Exception { return s.authorized("https://offline.invalid/resource","GET",null,null); }
    static void cached401Recovery() throws Exception {
        Subject s=begin();reply(401,"");fresh();reply(200,"ok");
        try { check(get(s).status==200,"cached 401 must recover"); }
        catch(Exception e) {
            System.out.println("Cached401 failed: refresh calls="+tokenCalls()+", resource calls="+(SafeHttp.requests.size()-tokenCalls()));
            throw e;
        }
        check(tokenCalls()==1&&SafeHttp.requests.size()==3,"one refresh and one replay");
        check(SafeHttp.requests.get(0).headers.get("Authorization").equals("Bearer synthetic-old-access"),"first request uses cached access");
        check(SafeHttp.requests.get(2).headers.get("Authorization").equals("Bearer synthetic-new-access"),"replay uses refreshed access");
        check(s.secrets.clears==0,"successful refresh preserves account");consumed();
    }
    static void successAndOtherStatuses() throws Exception {
        Subject s=begin();reply(200,"ok");check(get(s).status==200,"cached success");
        check(tokenCalls()==0&&s.secrets.reads==0,"cached success needs no stored refresh");consumed();
        for(int code:new int[]{400,403,429,500,503}) {
            Subject f=begin();reply(code,"");failure(()->get(f),"HTTP "+code);
            check(SafeHttp.requests.size()==1&&tokenCalls()==0&&f.secrets.reads==0,"non401 must not refresh/replay");
            check(!f.access.isEmpty(),"non401 must preserve cached access");consumed();
        }
    }
    static void boundedFailures() throws Exception {
        Subject s=begin();reply(401,"");fresh();reply(401,"");failure(()->get(s),"HTTP 401");
        check(tokenCalls()==1&&SafeHttp.requests.size()==3,"repeated401 stops after one replay");
        check(s.access.isEmpty()&&s.accessExpiry==0,"second rejected access invalidated");consumed();
        Subject missing=begin();missing.secrets.refresh="";reply(401,"");failure(()->get(missing),"请先登录");
        check(tokenCalls()==0&&SafeHttp.requests.size()==1&&missing.access.isEmpty(),"missing stored refresh stops safely");consumed();
        Subject server=begin();reply(401,"");reply(500,"not-json");failure(()->get(server),"HTTP 500");
        check(tokenCalls()==1&&SafeHttp.requests.size()==2&&server.secrets.clears==0,"refresh server error never replays/clears account");consumed();
        Subject revoked=begin();reply(401,"");reply(400,"{\"error\":\"invalid_grant\"}");failure(()->get(revoked),"授权已过期或撤销");
        check(revoked.secrets.clears==1&&revoked.access.isEmpty()&&revoked.accessExpiry==0,"invalid_grant retains clear-account behavior");
        check(SafeHttp.requests.size()==2,"invalid_grant never replays resource");consumed();
        Subject network=begin();SafeHttp.replies.add(new Exception("offline transport failure"));failure(()->get(network),"offline transport");
        check(SafeHttp.requests.size()==1&&tokenCalls()==0,"transport failure never blindly replays");consumed();
    }
    static void expiredInitially() throws Exception {
        Subject s=begin();s.accessExpiry=0;fresh();reply(200,"ok");check(get(s).status==200,"initial expired refresh works");
        check(tokenCalls()==1&&SafeHttp.requests.size()==2,"initial refresh precedes first resource");
        check(SafeHttp.requests.get(0).url.equals(Subject.TOKEN),"expired access not sent");consumed();
        Subject f=begin();f.accessExpiry=0;reply(400,"{\"error\":\"invalid_grant\"}");failure(()->get(f),"授权已过期或撤销");
        check(SafeHttp.requests.size()==1&&f.secrets.clears==1,"failed initial refresh never sends resource");consumed();
    }
    static void requestPreserved() throws Exception {
        Subject s=begin();byte[] body={1,2,3,4};Map<String,String> extra=new HashMap<>();extra.put("X-Test","preserved");
        reply(401,"");fresh();reply(200,"ok");s.authorized("https://offline.invalid/upload","PATCH",body,"application/json",extra);
        Request first=SafeHttp.requests.get(0),last=SafeHttp.requests.get(2);
        check(first.url.equals(last.url)&&first.method.equals(last.method)&&last.method.equals("PATCH"),"URL and method preserved");
        check(Arrays.equals(first.body,last.body)&&Arrays.equals(body,last.body),"body preserved byte for byte");
        check(last.headers.get("Content-Type").equals("application/json")&&last.headers.get("X-Test").equals("preserved"),"content type and extra headers preserved");
        check(extra.size()==1&&!extra.containsKey("Authorization"),"caller headers not mutated");consumed();
    }
    static void pendingAccountIsolation() throws Exception {
        Subject empty=begin();empty.access="";failure(()->empty.pendingLogin(),"请先登录");
        check(empty.secrets.reads==0&&empty.secrets.clears==0&&SafeHttp.requests.isEmpty(),"empty pending access fails closed before old account or HTTP");
        consumed();
        for(boolean expired:new boolean[]{false,true}) {
            Subject s=begin();s.access="synthetic-pending-access";s.accessExpiry=expired?0:System.currentTimeMillis()+3600000;
            reply(401,"");failure(()->s.pendingLogin(),"HTTP 401");
            check(s.secrets.reads==0&&s.secrets.clears==0&&tokenCalls()==0,"pending login must never touch older account");
            check(SafeHttp.requests.size()==1&&s.access.isEmpty()&&s.accessExpiry==0,"pending401 invalidates access without replay");
            check(SafeHttp.requests.get(0).headers.get("Authorization").equals("Bearer synthetic-pending-access"),"pending own access used even with short expiry");consumed();
            Subject ok=begin();ok.access="synthetic-pending-access";ok.accessExpiry=expired?0:System.currentTimeMillis()+3600000;
            reply(200,"{}");check(ok.pendingLogin().status==200,"pending userinfo success");
            check(ok.secrets.reads==0&&tokenCalls()==0&&SafeHttp.requests.size()==1,"pending success never refreshes older account");consumed();
        }
    }
    public static void main(String[] args) throws Exception {
        cached401Recovery();successAndOtherStatuses();boundedFailures();expiredInitially();requestPreserved();pendingAccountIsolation();
        System.out.println("Google auth host: PASS ("+cases+" cases, "+assertions+" assertions; synthetic offline HTTP only)");
    }
}
'''


def main():
    source = SOURCE.read_text(encoding='utf-8')
    form = source[source.index('    private JSONObject form('):source.index('    private Map<String,String> client(')]
    auth = source[source.index('    private void requireOAuth('):source.index('    private void sync(')]
    java = HARNESS.replace('__METHODS__', form + auth)
    with tempfile.TemporaryDirectory(prefix='google-auth-host-') as directory:
        target = Path(directory) / 'GoogleAuthHostHarness.java'
        target.write_text(java, encoding='utf-8')
        subprocess.run([str(JDK / 'javac.exe'), '-encoding', 'UTF-8', '-cp', str(JSON_JAR), str(target)], check=True)
        subprocess.run([str(JDK / 'java.exe'), '-cp', str(directory) + ';' + str(JSON_JAR), 'GoogleAuthHostHarness'], check=True)
    call = 'authorized("https://openidconnect.googleapis.com/v1/userinfo", "GET", null, null, null, false)'
    if call not in source:
        raise AssertionError('actual pending-login userinfo must explicitly disable stored-account refresh')
    print('Actual pending-login userinfo call-site isolation: PASS')


if __name__ == '__main__':
    main()
