package com.lantern.tvbrowser;

import android.net.Uri;
import android.net.http.SslError;
import java.text.DateFormat;
import java.util.Date;

/** Human-readable diagnostics for a rejected TLS certificate. Never relaxes validation. */
final class SslDiagnostics {
    private SslDiagnostics() { }

    static String message(SslError error, String fallbackUrl, boolean proxyEnabled) {
        String url = error == null ? fallbackUrl : error.getUrl();
        String host = "未知主机";
        try {
            String value = Uri.parse(url == null ? "" : url).getHost();
            if (value != null && !value.isEmpty()) host = value;
        } catch (RuntimeException ignored) { }
        int code = error == null ? SslError.SSL_INVALID : error.getPrimaryError();
        String reason;
        switch (code) {
            case SslError.SSL_DATE_INVALID: reason = "设备时间不在证书有效期内"; break;
            case SslError.SSL_EXPIRED: reason = "网站证书已过期"; break;
            case SslError.SSL_IDMISMATCH: reason = "证书主机名与网站不匹配"; break;
            case SslError.SSL_NOTYETVALID: reason = "网站证书尚未生效"; break;
            case SslError.SSL_UNTRUSTED: reason = "系统不信任该证书颁发机构"; break;
            default: reason = "TLS 证书链无效"; break;
        }
        String now;
        try { now = DateFormat.getDateTimeInstance().format(new Date()); }
        catch (RuntimeException ignored) { now = "无法读取"; }
        String advice = proxyEnabled
                ? "请确认投影仪日期时间正确，并检查代理是否启用了 HTTPS 解密/自签名证书；关闭该功能或在代理中使用透明转发。"
                : "请确认投影仪已开启自动日期和时间，并检查系统 WebView 与网站证书链。";
        return "主机：" + host + "\n原因：" + reason + "\n设备时间：" + now + "\n" + advice
                + "\n连接已停止，浏览器不会绕过证书错误。";
    }
}
