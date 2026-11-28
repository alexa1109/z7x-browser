package com.lantern.net;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.util.Collections;
import java.util.Map;
import java.util.zip.GZIPInputStream;

/** Bounded requests; never includes request URLs, tokens or response bodies in errors. */
public final class SafeHttp {
    public static final class Response {
        public final int status;
        public final byte[] body;
        public final String contentType;
        Response(int status, byte[] body, String type) { this.status = status; this.body = body; contentType = type; }
        public String text() { return new String(body, StandardCharsets.UTF_8); }
        public void requireSuccess() throws Exception { if (status < 200 || status >= 300) throw new Exception("HTTP " + status); }
    }
    public static Response get(String url, String ua, int limit) throws Exception {
        return request(url, "GET", null, Collections.singletonMap("User-Agent", ua), limit);
    }
    public static Response request(String value, String method, byte[] body, Map<String,String> headers, int limit) throws Exception {
        if (value == null || method == null || limit < 0) throw new Exception("请求参数无效");
        if (headers == null) headers = Collections.emptyMap();
        method = method.toUpperCase(java.util.Locale.US);
        URL target = new URL(value);
        for (int hop = 0; hop < 6; hop++) {
            if (!"https".equals(target.getProtocol()) && !"http".equals(target.getProtocol())) throw new Exception("不支持的地址协议");
            if (target.getUserInfo() != null) throw new Exception("地址不能包含用户名或密码");
            HttpURLConnection conn = (HttpURLConnection) target.openConnection();
            try {
                conn.setConnectTimeout(15000); conn.setReadTimeout(20000); conn.setInstanceFollowRedirects(false);
                // Older Android HttpURLConnection implementations reject PATCH.
                // Google APIs accept the standard method-override form, which
                // keeps Drive media replacement compatible with API 21+.
                if ("PATCH".equals(method)) {
                    conn.setRequestMethod("POST");
                    conn.setRequestProperty("X-HTTP-Method-Override", "PATCH");
                } else {
                    conn.setRequestMethod(method);
                }
                conn.setRequestProperty("Accept-Encoding", "gzip");
                for (Map.Entry<String,String> h : headers.entrySet()) conn.setRequestProperty(h.getKey(), h.getValue());
                if (body != null) { conn.setDoOutput(true); try (java.io.OutputStream out = conn.getOutputStream()) { out.write(body); } }
                int status = conn.getResponseCode();
                if (status == 301 || status == 302 || status == 303 || status == 307 || status == 308) {
                    if (!"GET".equals(method)) throw new Exception("已阻止授权请求重定向");
                    String location = conn.getHeaderField("Location");
                    if (location == null) throw new Exception("重定向缺少地址");
                    URL next = new URL(target, location);
                    if ("https".equals(target.getProtocol()) && !"https".equals(next.getProtocol())) throw new Exception("已阻止降级为不安全连接");
                    if (headers.containsKey("Authorization") && !sameOrigin(target, next)) throw new Exception("已阻止跨站转发授权");
                    target = next; continue;
                }
                InputStream stream = status >= 400 ? conn.getErrorStream() : conn.getInputStream();
                if (stream == null) return new Response(status, new byte[0], conn.getContentType());
                if ("gzip".equalsIgnoreCase(conn.getContentEncoding())) stream = new GZIPInputStream(stream);
                try (InputStream in = stream) { return new Response(status, read(in, limit), conn.getContentType()); }
            } finally { conn.disconnect(); }
        }
        throw new Exception("重定向次数过多");
    }
    public static byte[] read(InputStream in, int limit) throws Exception {
        ByteArrayOutputStream out = new ByteArrayOutputStream(); byte[] block = new byte[8192]; int count;
        while ((count = in.read(block)) != -1) {
            if (Thread.currentThread().isInterrupted()) throw new Exception("操作已取消");
            if (out.size() + count > limit) throw new Exception("文件超过大小限制");
            out.write(block, 0, count);
        }
        return out.toByteArray();
    }
    private static boolean sameOrigin(URL a, URL b) {
        return a.getProtocol().equals(b.getProtocol()) && a.getHost().equalsIgnoreCase(b.getHost())
            && (a.getPort() == -1 ? a.getDefaultPort() : a.getPort()) == (b.getPort() == -1 ? b.getDefaultPort() : b.getPort());
    }
    private SafeHttp() { }
}
