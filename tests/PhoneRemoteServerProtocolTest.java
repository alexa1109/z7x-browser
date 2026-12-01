package com.lantern.tvbrowser;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetAddress;
import java.net.Socket;
import java.net.URI;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

public final class PhoneRemoteServerProtocolTest {
    private static final class Dispatch implements PhoneRemoteServer.ActionDispatcher {
        final AtomicReference<String> last = new AtomicReference<>();
        volatile PhoneRemoteServer.DispatchResult next = PhoneRemoteServer.DispatchResult.ACCEPTED;
        @Override public PhoneRemoteServer.DispatchResult dispatch(String action, String value, long timeout) {
            last.set(action + "\n" + value);
            return next;
        }
        @Override public void close() { }
    }

    public static void main(String[] args) throws Exception {
        pairingRateLimit();
        pairingExpiry();
        Dispatch dispatch = new Dispatch();
        PhoneRemoteServer server = server(dispatch);
        server.start();
        URI uri = URI.create(server.getAddress());
        String authority = uri.getRawAuthority();
        int port = uri.getPort();

        String page = request(port, "GET", "/", authority, null, null, null);
        check(page.startsWith("HTTP/1.1 200 "), "page status");
        check(page.contains("data-action='pagedown'") && page.contains("id='code'") && page.contains("&#x624b;&#x673a;&#x9065;&#x63a7;&#x5668;"), "static remote page");
        check(!page.toLowerCase().contains("access-control-allow-origin"), "no permissive cors");
        check(request(port, "GET", "/", "example.invalid", null, null, null).startsWith("HTTP/1.1 400 "), "host check");
        check(post(port, "/pair", authority, "http://example.invalid", "application/x-www-form-urlencoded", "code=00000000", null).startsWith("HTTP/1.1 403 "), "cross origin rejected");
        String code = server.getCode();
        check(code != null && code.matches("[0-9]{8}"), "temporary pairing code");
        String paired = post(port, "/pair", authority, "http://" + authority, "application/x-www-form-urlencoded;charset=UTF-8", "code=" + code, null);
        check(paired.startsWith("HTTP/1.1 200 "), "pair accepted");
        String token = paired.replaceAll("(?s).*\\\"token\\\":\\\"([0-9a-f]{64})\\\".*", "$1");
        check(token.matches("[0-9a-f]{64}") && server.getCode() == null, "pair code consumed and session token returned");
        check(post(port, "/pair", authority, "http://" + authority, "application/x-www-form-urlencoded", "code=" + code, null).startsWith("HTTP/1.1 409 "), "single pairing");
        check(post(port, "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=up&value=", "Bearer wrong").startsWith("HTTP/1.1 401 "), "bad token rejected");
        check(post(port, "/action", authority, "http://example.invalid", "application/x-www-form-urlencoded", "action=up&value=", "Bearer " + token).startsWith("HTTP/1.1 403 "), "action cross origin rejected");
        check(request(port, "OPTIONS", "/action", authority, null, null, null).startsWith("HTTP/1.1 405 "), "preflight refused");
        check(post(port, "/action", authority, "http://" + authority, "text/plain", "action=up&value=", "Bearer " + token).startsWith("HTTP/1.1 415 "), "content type check");
        String value = "a+b & q=%2F";
        String body = "action=" + enc("text") + "&value=" + enc(value);
        String accepted = post(port, "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", body, "Bearer " + token);
        check(accepted.startsWith("HTTP/1.1 200 ") && accepted.contains("\"accepted\":true"), "action accepted");
        check("text\n".concat(value).equals(dispatch.last.get()), "form input round trip");
        check(post(port, "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=system&value=", "Bearer " + token).startsWith("HTTP/1.1 400 "), "unknown action rejected");
        dispatch.next = PhoneRemoteServer.DispatchResult.UNAVAILABLE;
        check(post(port, "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=down&value=", "Bearer " + token).startsWith("HTTP/1.1 409 "), "unavailable callback reported");
        dispatch.next = PhoneRemoteServer.DispatchResult.TIMEOUT;
        check(post(port, "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=ok&value=", "Bearer " + token).startsWith("HTTP/1.1 504 "), "callback timeout reported");
        String oversized = raw(port, "POST /pair HTTP/1.1\r\nHost: " + authority + "\r\nOrigin: http://" + authority + "\r\nContent-Type: application/x-www-form-urlencoded\r\nContent-Length: 49153\r\n\r\n");
        check(oversized.startsWith("HTTP/1.1 413 "), "oversized body rejected");
        String duplicate = raw(port, "POST /action HTTP/1.1\r\nHost: " + authority + "\r\nHost: " + authority + "\r\nOrigin: http://" + authority + "\r\nContent-Length: 0\r\n\r\n");
        check(duplicate.startsWith("HTTP/1.1 400 "), "duplicate header rejected");

        server.close();
        check(server.getAddress() == null && server.getCode() == null, "close clears session");
        boolean refused = false;
        try (Socket ignored = new Socket(InetAddress.getLoopbackAddress(), port)) { }
        catch (IOException expected) { refused = true; }
        check(refused, "closed listener refuses requests");
        actionRateLimit();
        System.out.println("PhoneRemoteServerProtocolTest PASS: HTTP, pairing, auth, origin, bounds, callback, rate limit, close");
    }

    private static void pairingRateLimit() throws Exception {
        PhoneRemoteServer server = server(new Dispatch()); server.start();
        URI uri = URI.create(server.getAddress()); String authority = uri.getRawAuthority();
        String wrong = "00000000".equals(server.getCode()) ? "00000001" : "00000000";
        for (int i = 0; i < 5; i++) check(post(uri.getPort(), "/pair", authority, "http://" + authority, "application/x-www-form-urlencoded", "code=" + wrong, null).startsWith("HTTP/1.1 403 "), "bad pairing code");
        check(post(uri.getPort(), "/pair", authority, "http://" + authority, "application/x-www-form-urlencoded", "code=" + wrong, null).startsWith("HTTP/1.1 429 "), "pair attempt rate limit");
        server.close();
    }

    private static void pairingExpiry() throws Exception {
        Dispatch dispatch = new Dispatch();
        PhoneRemoteServer server = new PhoneRemoteServer((action, value) -> true, dispatch, "127.0.0.1", InetAddress.getByName("127.0.0.1"), 60);
        server.start(); URI uri = URI.create(server.getAddress()); String code = server.getCode();
        Thread.sleep(100);
        String answer = post(uri.getPort(), "/pair", uri.getRawAuthority(), "http://" + uri.getRawAuthority(),
                "application/x-www-form-urlencoded", "code=" + code, null);
        check(answer.startsWith("HTTP/1.1 410 ") && answer.contains("pairing_expired"), "expired code rejected");
        String replacement = server.getCode();
        check(replacement != null && !replacement.equals(code), "expired code replaced");
        server.close();
    }

    private static void actionRateLimit() throws Exception {
        PhoneRemoteServer server = server(new Dispatch()); server.start();
        URI uri = URI.create(server.getAddress()); String authority = uri.getRawAuthority();
        String paired = post(uri.getPort(), "/pair", authority, "http://" + authority, "application/x-www-form-urlencoded", "code=" + server.getCode(), null);
        String token = paired.replaceAll("(?s).*\\\"token\\\":\\\"([0-9a-f]{64})\\\".*", "$1");
        for (int i = 0; i < 40; i++) {
            String answer = post(uri.getPort(), "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=up&value=", "Bearer " + token);
            check(answer.startsWith("HTTP/1.1 200 "), "action rate quota " + i);
        }
        String limited = post(uri.getPort(), "/action", authority, "http://" + authority, "application/x-www-form-urlencoded", "action=up&value=", "Bearer " + token);
        check(limited.startsWith("HTTP/1.1 429 "), "action rate limit");
        server.close();
    }

    private static PhoneRemoteServer server(Dispatch dispatch) throws Exception {
        PhoneRemoteServer.Listener listener = (action, value) -> true;
        return new PhoneRemoteServer(listener, dispatch, "127.0.0.1", InetAddress.getByName("127.0.0.1"));
    }
    private static String enc(String value) throws Exception { return URLEncoder.encode(value, "UTF-8"); }
    private static String post(int port, String path, String host, String origin, String contentType, String body, String auth) throws Exception {
        String headers = "POST " + path + " HTTP/1.1\r\nHost: " + host + "\r\nOrigin: " + origin + "\r\nContent-Type: " + contentType + "\r\nContent-Length: " + body.getBytes(StandardCharsets.UTF_8).length + "\r\n";
        if (auth != null) headers += "Authorization: " + auth + "\r\n";
        return raw(port, headers + "\r\n" + body);
    }
    private static String request(int port, String method, String path, String host, String origin, String body, String auth) throws Exception {
        String headers = method + " " + path + " HTTP/1.1\r\nHost: " + host + "\r\n";
        if (origin != null) headers += "Origin: " + origin + "\r\n";
        if (auth != null) headers += "Authorization: " + auth + "\r\n";
        headers += "\r\n" + (body == null ? "" : body);
        return raw(port, headers);
    }
    private static String raw(int port, String text) throws Exception {
        try (Socket socket = new Socket(InetAddress.getLoopbackAddress(), port)) {
            socket.setSoTimeout(5000); OutputStream out = socket.getOutputStream();
            out.write(text.getBytes(StandardCharsets.UTF_8)); out.flush();
            ByteArrayOutputStream response = new ByteArrayOutputStream(); byte[] buffer = new byte[4096]; int count;
            while ((count = socket.getInputStream().read(buffer)) >= 0) response.write(buffer, 0, count);
            return new String(response.toByteArray(), StandardCharsets.UTF_8);
        }
    }
    private static void check(boolean condition, String name) { if (!condition) throw new AssertionError(name); }
}
