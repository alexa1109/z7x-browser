package com.lantern.tvbrowser;

import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import java.io.ByteArrayOutputStream;
import java.io.Closeable;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.SocketException;
import java.net.URLDecoder;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.Comparator;
import java.util.Enumeration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ThreadFactory;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

/** A short-lived, LAN-only, same-origin phone remote hosted by this TV app. */
final class PhoneRemoteServer implements Closeable {
    interface Listener { boolean onAction(String action, String value); }
    enum DispatchResult { ACCEPTED, UNAVAILABLE, TIMEOUT }
    interface ActionDispatcher extends Closeable {
        DispatchResult dispatch(String action, String value, long timeoutMillis);
        @Override void close();
    }

    private static final int MAX_LINE = 2048, MAX_HEADERS = 8192, MAX_BODY = 49152;
    private static final long ACTION_WINDOW_MS = 10000L, PAIR_WINDOW_MS = 60000L, CALLBACK_TIMEOUT_MS = 2000L;
    private static final long PAIR_LIFETIME_NANOS = TimeUnit.MINUTES.toNanos(5);
    private static final String PAGE =
        "<!doctype html><html lang='zh-CN'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no'><meta name='referrer' content='no-referrer'><title>&#x6295;&#x5f71;&#x4eea;&#x9065;&#x63a7;&#x5668;</title>" +
        "<style>*{box-sizing:border-box}body{margin:0;background:#10151d;color:#f3f6fb;font:16px system-ui,sans-serif}.wrap{max-width:560px;margin:auto;padding:18px}.card{background:#1c2633;border-radius:16px;padding:16px;margin:0 0 14px}h1{font-size:22px;margin:0 0 8px}p{color:#bac7d7;margin:8px 0 14px}input,button{font:inherit;border:0;border-radius:10px;padding:13px}input{width:100%;background:#f6f8fa;color:#10151d;margin:5px 0}button{background:#34465c;color:white;min-height:52px;touch-action:manipulation}.primary{background:#1675d1;width:100%}.row{display:flex;gap:8px}.row>*{flex:1}.pad{display:grid;grid-template-columns:repeat(3,1fr);gap:8px;max-width:330px;margin:10px auto}.pad button{font-size:22px}.pad .blank{visibility:hidden}.small{min-height:44px;font-size:14px}button:disabled{opacity:.45}.status{min-height:24px;word-break:break-word}label{display:block;font-size:14px;color:#c7d3e1;margin-top:8px}</style>" +
        "<main class='wrap'><section class='card'><h1>&#x624b;&#x673a;&#x9065;&#x63a7;&#x5668;</h1><p>&#x8f93;&#x5165;&#x6295;&#x5f71;&#x4eea;&#x9875;&#x9762;&#x663e;&#x793a;&#x7684;&#x914d;&#x5bf9;&#x7801;&#x3002;&#x914d;&#x5bf9;&#x7801;&#x4e94;&#x5206;&#x949f;&#x540e;&#x5931;&#x6548;&#x3002;&#x624b;&#x673a;&#x548c;&#x6295;&#x5f71;&#x4eea;&#x9700;&#x8fde;&#x63a5;&#x540c;&#x4e00;&#x4e2a;&#x5c40;&#x57df;&#x7f51;&#x3002;</p><label for='code'>&#x516b;&#x4f4d;&#x914d;&#x5bf9;&#x7801;</label><input id='code' inputmode='numeric' autocomplete='one-time-code' maxlength='8' placeholder='&#x8f93;&#x5165;&#x914d;&#x5bf9;&#x7801;'><button id='pair' class='primary'>&#x8fde;&#x63a5;</button><div id='status' class='status' role='status'>&#x5c1a;&#x672a;&#x8fde;&#x63a5;</div></section>" +
        "<section class='card'><label for='address'>&#x7f51;&#x5740; / &#x641c;&#x7d22;</label><input id='address' autocomplete='url' placeholder='&#x8f93;&#x5165;&#x7f51;&#x5740;&#x6216;&#x641c;&#x7d22;&#x5185;&#x5bb9;'><button data-action='address' class='primary' disabled>&#x6253;&#x5f00; / &#x641c;&#x7d22;</button><label for='text'>&#x8f93;&#x5165;&#x5230;&#x5f53;&#x524d;&#x7126;&#x70b9;</label><div class='row'><input id='text' placeholder='&#x8f93;&#x5165;&#x6587;&#x5b57;'><button data-action='text' class='small' disabled>&#x53d1;&#x9001;&#x6587;&#x5b57;</button></div></section>" +
        "<section class='card'><div class='pad'><span class='blank'></span><button data-action='up' disabled>▲</button><span class='blank'></span><button data-action='left' disabled>◀</button><button data-action='ok' disabled>&#x786e;&#x8ba4;</button><button data-action='right' disabled>▶</button><span class='blank'></span><button data-action='down' disabled>▼</button><span class='blank'></span></div><div class='row'><button data-action='back' disabled>&#x8fd4;&#x56de;</button><button data-action='menu' disabled>&#x83dc;&#x5355;</button></div><div class='row' style='margin-top:8px'><button data-action='pageup' disabled>&#x4e0a;&#x4e00;&#x9875;</button><button data-action='pagedown' disabled>&#x4e0b;&#x4e00;&#x9875;</button></div></section></main>" +
        "<script>'use strict';let token='';const status=document.getElementById('status'),code=document.getElementById('code');function connected(v){document.querySelectorAll('[data-action]').forEach(b=>b.disabled=!v);document.getElementById('pair').disabled=v}document.getElementById('pair').onclick=async()=>{status.innerHTML='&#x6b63;&#x5728;&#x914d;&#x5bf9;&#x2026;';let failure='';try{const r=await fetch('/pair',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/x-www-form-urlencoded;charset=UTF-8'},body:new URLSearchParams({code:code.value}).toString()});const d=await r.json();if(!r.ok){failure=d.error||'';throw new Error()}token=d.token;code.value='';connected(true);status.innerHTML='&#x5df2;&#x8fde;&#x63a5;&#x3002;&#x9065;&#x63a7;&#x4f1a;&#x8bdd;&#x5173;&#x95ed;&#x540e;&#x8bbf;&#x95ee;&#x7acb;&#x5373;&#x5931;&#x6548;&#x3002;'}catch(e){status.innerHTML=failure==='pairing_expired'?'&#x914d;&#x5bf9;&#x7801;&#x5df2;&#x8fc7;&#x671f;&#x3002;&#x8bf7;&#x5728;&#x6295;&#x5f71;&#x4eea;&#x4e0a;&#x91cd;&#x65b0;&#x5f00;&#x542f;&#x624b;&#x673a;&#x9065;&#x63a7;&#x3002;':'&#x8fde;&#x63a5;&#x5931;&#x8d25;&#x3002;&#x8bf7;&#x6838;&#x5bf9;&#x914d;&#x5bf9;&#x7801;&#x5e76;&#x91cd;&#x8bd5;&#x3002;'}};async function act(a,v){if(!token)return;try{const r=await fetch('/action',{method:'POST',cache:'no-store',headers:{'Content-Type':'application/x-www-form-urlencoded;charset=UTF-8','Authorization':'Bearer '+token},body:new URLSearchParams({action:a,value:v||''}).toString()});const d=await r.json();if(!r.ok){status.innerHTML=d.error==='rate_limited'?'&#x64cd;&#x4f5c;&#x592a;&#x5feb;&#x3002;&#x8bf7;&#x7a0d;&#x540e;&#x518d;&#x8bd5;&#x3002;':'&#x6295;&#x5f71;&#x4eea;&#x6682;&#x65f6;&#x65e0;&#x6cd5;&#x5904;&#x7406;&#x6b64;&#x64cd;&#x4f5c;&#x3002;';if(r.status===401){token='';connected(false)}}else status.innerHTML='&#x5df2;&#x63a5;&#x6536;&#x8bf7;&#x6c42;&#x3002;&#x8bf7;&#x5728;&#x6295;&#x5f71;&#x4eea;&#x4e0a;&#x67e5;&#x770b;&#x7ed3;&#x679c;&#x3002;'}catch(e){status.innerHTML='&#x65e0;&#x6cd5;&#x8fde;&#x63a5;&#x6295;&#x5f71;&#x4eea;&#x3002;'}}document.querySelectorAll('[data-action]').forEach(b=>b.onclick=()=>{let v='';if(b.dataset.action==='address')v=document.getElementById('address').value;if(b.dataset.action==='text')v=document.getElementById('text').value;act(b.dataset.action,v)});document.getElementById('address').addEventListener('keydown',e=>{if(e.key==='Enter'&&!document.querySelector('[data-action=address]').disabled)act('address',e.currentTarget.value)});document.getElementById('text').addEventListener('keydown',e=>{if(e.key==='Enter'&&!document.querySelector('[data-action=text]').disabled){act('text',e.currentTarget.value);e.currentTarget.value=''}});</script></html>";

    private final SecureRandom random = new SecureRandom();
    private final String forcedHost;
    private final InetAddress forcedBind;
    private volatile ActionDispatcher dispatcher;
    private volatile ServerSocket serverSocket;
    private volatile ThreadPoolExecutor workers;
    private volatile boolean closed;
    private volatile String address, pairCode, sessionToken;
    private volatile boolean paired;
    private final long pairLifetimeNanos;
    private long pairExpiresAtNanos;
    private final Object stateLock = new Object();
    private final List<Socket> activeSockets = Collections.synchronizedList(new ArrayList<Socket>());
    private final WindowLimiter limiter = new WindowLimiter();

    PhoneRemoteServer(Context context, Listener listener) {
        if (context == null || listener == null) throw new IllegalArgumentException();
        forcedHost = null; forcedBind = null; pairLifetimeNanos = PAIR_LIFETIME_NANOS;
        dispatcher = new UiDispatcher(new Handler(Looper.getMainLooper()), listener);
    }

    /** Host-test seam; not used by the app entry point. */
    PhoneRemoteServer(Listener listener, ActionDispatcher dispatcher, String host, InetAddress bindAddress) {
        this(listener, dispatcher, host, bindAddress, TimeUnit.NANOSECONDS.toMillis(PAIR_LIFETIME_NANOS));
    }

    /** Expiry override for the host protocol regression only. */
    PhoneRemoteServer(Listener listener, ActionDispatcher dispatcher, String host, InetAddress bindAddress, long pairLifetimeMillis) {
        if (listener == null || dispatcher == null || host == null || bindAddress == null || pairLifetimeMillis <= 0) throw new IllegalArgumentException();
        forcedHost = host; forcedBind = bindAddress; this.dispatcher = dispatcher;
        pairLifetimeNanos = TimeUnit.MILLISECONDS.toNanos(pairLifetimeMillis);
    }

    synchronized void start() throws IOException {
        if (closed) throw new IOException("session_closed");
        if (serverSocket != null) return;
        String host = forcedHost == null ? privateIpv4() : forcedHost;
        if (host == null || host.isEmpty()) throw new IOException("private_ipv4_unavailable");
        ServerSocket server = null; IOException last = null;
        for (int i = 0; i < 128; i++) {
            try {
                ServerSocket candidate = new ServerSocket(); candidate.setReuseAddress(false);
                candidate.bind(new InetSocketAddress(forcedBind, 49152 + random.nextInt(16384)), 16);
                server = candidate; break;
            } catch (IOException error) { last = error; }
        }
        if (server == null) throw last == null ? new IOException("port_unavailable") : last;
        serverSocket = server;
        createPairingCodeLocked();
        sessionToken = hex(randomBytes(32)); paired = false;
        address = "http://" + host + ":" + server.getLocalPort() + "/";
        workers = new ThreadPoolExecutor(4, 4, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<Runnable>(16), new DaemonFactory(), new ThreadPoolExecutor.AbortPolicy());
        Thread thread = new Thread(this::acceptLoop, "phone-remote-accept"); thread.setDaemon(true); thread.start();
    }

    String getAddress() { return closed ? null : address; }
    String getCode() {
        synchronized (stateLock) {
            expirePairingLocked();
            if (closed || paired) return null;
            if (pairCode == null) createPairingCodeLocked();
            return pairCode;
        }
    }

    @Override public void close() {
        synchronized (this) {
            if (closed) return;
            closed = true; address = null;
            synchronized (stateLock) { pairCode = null; pairExpiresAtNanos = 0; sessionToken = null; paired = false; }
            ServerSocket server = serverSocket; serverSocket = null;
            if (server != null) try { server.close(); } catch (IOException ignored) { }
            synchronized (activeSockets) {
                for (Socket socket : activeSockets) try { socket.close(); } catch (IOException ignored) { }
                activeSockets.clear();
            }
            ThreadPoolExecutor pool = workers; workers = null; if (pool != null) pool.shutdownNow();
            ActionDispatcher current = dispatcher; dispatcher = null; if (current != null) current.close();
        }
    }

    private void acceptLoop() {
        while (!closed) {
            ServerSocket server = serverSocket; if (server == null) return;
            try {
                Socket socket = server.accept(); socket.setSoTimeout(4000); socket.setTcpNoDelay(true); activeSockets.add(socket);
                ThreadPoolExecutor pool = workers;
                if (pool == null) { removeClose(socket); return; }
                try { pool.execute(() -> handle(socket)); } catch (RuntimeException rejected) { removeClose(socket); }
            } catch (SocketException error) { if (!closed) close(); return; }
            catch (IOException error) { if (!closed) close(); return; }
        }
    }

    private void handle(Socket socket) {
        HttpResponse response;
        try { response = route(readRequest(socket.getInputStream()), socket.getInetAddress().getHostAddress()); }
        catch (HttpFailure failure) { response = error(failure.status, failure.code); }
        catch (Exception ignored) { response = error(500, "internal_error"); }
        try { writeResponse(socket.getOutputStream(), response); } catch (IOException ignored) { }
        removeClose(socket);
    }

    private HttpResponse route(HttpRequest req, String peer) throws HttpFailure {
        if (!constantEquals(authority(), req.headers.get("host"))) throw new HttpFailure(400, "bad_host");
        if ("GET".equals(req.method) && "/".equals(req.target)) {
            return new HttpResponse(200, "text/html; charset=utf-8", PAGE.getBytes(StandardCharsets.UTF_8));
        }
        if (!"POST".equals(req.method)) throw new HttpFailure(405, "method_not_allowed");
        if (!constantEquals(origin(), req.headers.get("origin"))) throw new HttpFailure(403, "same_origin_required");
        String type = req.headers.get("content-type");
        if (type == null || !"application/x-www-form-urlencoded".equalsIgnoreCase(type.split(";", 2)[0].trim()))
            throw new HttpFailure(415, "form_content_type_required");
        if ("/pair".equals(req.target)) {
            if (!limiter.allow("p:" + peer, 5, PAIR_WINDOW_MS)) throw new HttpFailure(429, "rate_limited");
            Map<String, String> form = parseForm(req.body, "code");
            synchronized (stateLock) {
                if (closed) throw new HttpFailure(410, "session_closed");
                if (paired) throw new HttpFailure(409, "already_paired");
                expirePairingLocked();
                if (pairCode == null) throw new HttpFailure(410, "pairing_expired");
                if (!constantEquals(pairCode, form.get("code"))) throw new HttpFailure(403, "pairing_failed");
                paired = true; pairCode = null;
                return json(200, "{\"token\":\"" + sessionToken + "\"}");
            }
        }
        if ("/action".equals(req.target)) {
            if (!authorized(req.headers.get("authorization"))) throw new HttpFailure(401, "unauthorized");
            if (!limiter.allow("a:" + peer, 40, ACTION_WINDOW_MS) || !limiter.allow("global", 160, ACTION_WINDOW_MS))
                throw new HttpFailure(429, "rate_limited");
            Map<String, String> form = parseForm(req.body, "action", "value");
            String action = form.get("action"), value = form.get("value");
            if (!validAction(action) || value.length() > 4096) throw new HttpFailure(400, "invalid_action");
            if (!"address".equals(action) && !"text".equals(action) && !value.isEmpty()) throw new HttpFailure(400, "unexpected_value");
            if ("address".equals(action) && value.trim().isEmpty()) throw new HttpFailure(400, "empty_address");
            ActionDispatcher current = dispatcher; if (closed || current == null) throw new HttpFailure(410, "session_closed");
            DispatchResult result = current.dispatch(action, value, CALLBACK_TIMEOUT_MS);
            if (result == DispatchResult.TIMEOUT) throw new HttpFailure(504, "action_timeout");
            if (result != DispatchResult.ACCEPTED) throw new HttpFailure(409, "unavailable");
            return json(200, "{\"accepted\":true}");
        }
        throw new HttpFailure(404, "not_found");
    }

    private boolean authorized(String header) {
        if (header == null || !header.startsWith("Bearer ")) return false;
        String expected; synchronized (stateLock) { expected = closed || !paired ? null : sessionToken; }
        return constantEquals(expected, header.substring(7));
    }

    private void expirePairingLocked() {
        if (!paired && pairCode != null && System.nanoTime() - pairExpiresAtNanos >= 0) {
            pairCode = null; pairExpiresAtNanos = 0;
        }
    }

    private void createPairingCodeLocked() {
        pairCode = String.format(Locale.US, "%08d", random.nextInt(100000000));
        pairExpiresAtNanos = System.nanoTime() + pairLifetimeNanos;
    }

    private static boolean validAction(String action) {
        switch (action) {
            case "up": case "down": case "left": case "right": case "ok": case "back": case "menu":
            case "pageup": case "pagedown": case "address": case "text": return true;
            default: return false;
        }
    }

    private HttpRequest readRequest(InputStream in) throws IOException, HttpFailure {
        String first = readLine(in, MAX_LINE); if (first == null) throw new HttpFailure(400, "empty_request");
        String[] parts = first.split(" ", -1);
        if (parts.length != 3 || !parts[2].matches("HTTP/1\\.[01]") || !parts[0].matches("[A-Z]{1,8}") ||
                !parts[1].startsWith("/") || parts[1].contains("#") || parts[1].contains("\\"))
            throw new HttpFailure(400, "bad_request_line");
        Map<String, String> headers = new LinkedHashMap<>(); int total = 0;
        while (true) {
            String line = readLine(in, MAX_LINE); if (line == null) throw new HttpFailure(400, "incomplete_headers");
            total += line.length() + 2; if (total > MAX_HEADERS) throw new HttpFailure(431, "headers_too_large");
            if (line.isEmpty()) break;
            int colon = line.indexOf(':');
            if (colon < 1 || !line.substring(0, colon).matches("[-A-Za-z0-9!#$%&'*+.^_|~]+")) throw new HttpFailure(400, "bad_header");
            String key = line.substring(0, colon).toLowerCase(Locale.US), value = line.substring(colon + 1).trim();
            if (value.indexOf('\r') >= 0 || value.indexOf('\n') >= 0 || headers.containsKey(key)) throw new HttpFailure(400, "duplicate_or_bad_header");
            headers.put(key, value);
        }
        if (!headers.containsKey("host") || headers.containsKey("transfer-encoding")) throw new HttpFailure(400, "bad_framing");
        byte[] body = new byte[0];
        if ("POST".equals(parts[0])) {
            String value = headers.get("content-length");
            if (value == null || !value.matches("[0-9]{1,8}")) throw new HttpFailure(400, "content_length_required");
            long length; try { length = Long.parseLong(value); } catch (NumberFormatException ex) { throw new HttpFailure(400, "bad_content_length"); }
            if (length > MAX_BODY) throw new HttpFailure(413, "request_too_large");
            body = readExactly(in, (int) length);
        } else if (headers.containsKey("content-length") && !"0".equals(headers.get("content-length")))
            throw new HttpFailure(400, "unexpected_body");
        return new HttpRequest(parts[0], parts[1], headers, body);
    }

    private static String readLine(InputStream in, int maximum) throws IOException, HttpFailure {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        while (bytes.size() <= maximum) {
            int b = in.read();
            if (b < 0) { if (bytes.size() == 0) return null; throw new HttpFailure(400, "incomplete_line"); }
            if (b == '\n') {
                byte[] data = bytes.toByteArray();
                if (data.length == 0 || data[data.length - 1] != '\r') throw new HttpFailure(400, "line_ending_required");
                return new String(data, 0, data.length - 1, StandardCharsets.US_ASCII);
            }
            if ((b < 32 && b != '\r' && b != '\t') || b > 126) throw new HttpFailure(400, "non_ascii_header");
            bytes.write(b);
        }
        throw new HttpFailure(431, "line_too_large");
    }

    private static byte[] readExactly(InputStream in, int length) throws IOException, HttpFailure {
        byte[] body = new byte[length]; int offset = 0;
        while (offset < length) { int count = in.read(body, offset, length - offset); if (count < 0) throw new HttpFailure(400, "incomplete_body"); offset += count; }
        return body;
    }

    private static Map<String, String> parseForm(byte[] body, String... expected) throws HttpFailure {
        String raw;
        try { raw = StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(body)).toString(); }
        catch (CharacterCodingException ex) { throw new HttpFailure(400, "invalid_utf8"); }
        if (raw.isEmpty()) throw new HttpFailure(400, "empty_form");
        Map<String, String> values = new LinkedHashMap<>();
        try {
            for (String pair : raw.split("&", -1)) {
                int eq = pair.indexOf('='); if (eq < 0) throw new IllegalArgumentException();
                String key = URLDecoder.decode(pair.substring(0, eq), "UTF-8"), value = URLDecoder.decode(pair.substring(eq + 1), "UTF-8");
                if (values.put(key, value) != null) throw new IllegalArgumentException();
            }
        } catch (Exception ex) { throw new HttpFailure(400, "invalid_form"); }
        if (values.size() != expected.length) throw new HttpFailure(400, "invalid_form_fields");
        for (String key : expected) if (!values.containsKey(key)) throw new HttpFailure(400, "invalid_form_fields");
        return values;
    }

    private static void writeResponse(OutputStream out, HttpResponse response) throws IOException {
        String headers = "HTTP/1.1 " + response.status + " " + reason(response.status) + "\r\n" +
                "Content-Type: " + response.contentType + "\r\nContent-Length: " + response.body.length + "\r\n" +
                "Connection: close\r\nCache-Control: no-store\r\nPragma: no-cache\r\nX-Content-Type-Options: nosniff\r\n" +
                "X-Frame-Options: DENY\r\nReferrer-Policy: no-referrer\r\n" +
                "Content-Security-Policy: default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'\r\n\r\n";
        out.write(headers.getBytes(StandardCharsets.US_ASCII)); out.write(response.body); out.flush();
    }

    private static HttpResponse json(int status, String body) { return new HttpResponse(status, "application/json; charset=utf-8", body.getBytes(StandardCharsets.UTF_8)); }
    private static HttpResponse error(int status, String code) { return json(status, "{\"error\":\"" + code + "\"}"); }
    private static String reason(int status) {
        switch (status) {
            case 200: return "OK"; case 400: return "Bad Request"; case 401: return "Unauthorized"; case 403: return "Forbidden";
            case 404: return "Not Found"; case 405: return "Method Not Allowed"; case 409: return "Conflict"; case 410: return "Gone";
            case 413: return "Payload Too Large"; case 415: return "Unsupported Media Type"; case 431: return "Request Header Fields Too Large";
            case 429: return "Too Many Requests"; case 500: return "Internal Server Error"; case 504: return "Gateway Timeout"; default: return "Error";
        }
    }

    private String origin() { return "http://" + authority(); }
    private String authority() { return address.substring("http://".length(), address.length() - 1); }

    private static String privateIpv4() {
        List<InterfaceAddress> candidates = new ArrayList<>();
        try {
            Enumeration<NetworkInterface> all = NetworkInterface.getNetworkInterfaces();
            while (all != null && all.hasMoreElements()) {
                NetworkInterface network = all.nextElement(); String name = network.getName().toLowerCase(Locale.US);
                if (!network.isUp() || network.isLoopback() || name.startsWith("tun") || name.startsWith("ppp") || name.contains("vpn")) continue;
                int score = name.contains("wlan") || name.contains("wifi") ? 0 : (name.startsWith("eth") || name.startsWith("en") ? 1 : 2);
                Enumeration<InetAddress> addresses = network.getInetAddresses();
                while (addresses.hasMoreElements()) {
                    InetAddress address = addresses.nextElement();
                    if (address instanceof Inet4Address && address.isSiteLocalAddress() && !address.isLinkLocalAddress()) candidates.add(new InterfaceAddress(score, address));
                }
            }
        } catch (Exception ignored) { return null; }
        if (candidates.isEmpty()) return null;
        Collections.sort(candidates, new Comparator<InterfaceAddress>() {
            @Override public int compare(InterfaceAddress left, InterfaceAddress right) {
                return left.score < right.score ? -1 : (left.score == right.score ? 0 : 1);
            }
        });
        return candidates.get(0).address.getHostAddress();
    }

    private byte[] randomBytes(int count) { byte[] bytes = new byte[count]; random.nextBytes(bytes); return bytes; }
    private static String hex(byte[] bytes) {
        char[] digits = "0123456789abcdef".toCharArray(), out = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) { int b = bytes[i] & 255; out[i * 2] = digits[b >>> 4]; out[i * 2 + 1] = digits[b & 15]; }
        Arrays.fill(bytes, (byte) 0); return new String(out);
    }
    private static boolean constantEquals(String a, String b) {
        return a != null && b != null && MessageDigest.isEqual(a.getBytes(StandardCharsets.UTF_8), b.getBytes(StandardCharsets.UTF_8));
    }
    private void removeClose(Socket socket) { activeSockets.remove(socket); try { socket.close(); } catch (IOException ignored) { } }

    private final class UiDispatcher implements ActionDispatcher {
        private final Handler handler; private volatile Listener listener;
        UiDispatcher(Handler handler, Listener listener) { this.handler = handler; this.listener = listener; }
        @Override public DispatchResult dispatch(String action, String value, long timeout) {
            Listener target = listener; if (target == null) return DispatchResult.UNAVAILABLE;
            CountDownLatch done = new CountDownLatch(1); AtomicBoolean canceled = new AtomicBoolean(false); AtomicReference<Boolean> result = new AtomicReference<>(false);
            if (!handler.post(() -> {
                if (canceled.get() || listener != target) { done.countDown(); return; }
                try { result.set(target.onAction(action, value)); } catch (RuntimeException ignored) { result.set(false); }
                finally { done.countDown(); }
            })) return DispatchResult.UNAVAILABLE;
            try { if (!done.await(timeout, TimeUnit.MILLISECONDS)) { canceled.set(true); return DispatchResult.TIMEOUT; } }
            catch (InterruptedException interrupted) { Thread.currentThread().interrupt(); canceled.set(true); return DispatchResult.TIMEOUT; }
            return result.get() ? DispatchResult.ACCEPTED : DispatchResult.UNAVAILABLE;
        }
        @Override public void close() { listener = null; }
    }

    private static final class DaemonFactory implements ThreadFactory {
        private int index;
        @Override public synchronized Thread newThread(Runnable task) { Thread thread = new Thread(task, "phone-remote-http-" + (++index)); thread.setDaemon(true); return thread; }
    }
    private static final class InterfaceAddress { final int score; final InetAddress address; InterfaceAddress(int s, InetAddress a) { score=s; address=a; } }
    private static final class HttpRequest { final String method, target; final Map<String,String> headers; final byte[] body; HttpRequest(String m,String t,Map<String,String>h,byte[]b){method=m;target=t;headers=h;body=b;} }
    private static final class HttpResponse { final int status; final String contentType; final byte[] body; HttpResponse(int s,String t,byte[]b){status=s;contentType=t;body=b;} }
    private static final class HttpFailure extends Exception { final int status; final String code; HttpFailure(int s,String c){status=s;code=c;} }

    private static final class WindowLimiter {
        private final LinkedHashMap<String, ArrayDeque<Long>> buckets = new LinkedHashMap<>(32, .75f, true);
        synchronized boolean allow(String key, int maximum, long window) {
            long now = System.nanoTime() / 1000000L; ArrayDeque<Long> events = buckets.get(key);
            if (events == null) { if (buckets.size() >= 64) buckets.remove(buckets.keySet().iterator().next()); events = new ArrayDeque<>(); buckets.put(key, events); }
            while (!events.isEmpty() && now - events.peekFirst() >= window) events.removeFirst();
            if (events.size() >= maximum) return false; events.addLast(now); return true;
        }
    }
}
