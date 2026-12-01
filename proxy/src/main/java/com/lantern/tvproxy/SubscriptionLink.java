package com.lantern.tvproxy;

import java.net.URI;
import java.net.URLDecoder;
import java.net.URLEncoder;
import java.util.Locale;

/** Subscription identity preserves the raw query: tokens are never logged or displayed. */
public final class SubscriptionLink {
    public static final String[] PACKAGES = {
        "com.follow.clash", "com.github.metacubex.clash.meta",
        "com.github.metacubex.clash.foss", "com.github.kr328.clash"
    };
    public static final String[] SCHEMES = {"clash", "clashmeta", "flclash"};

    private SubscriptionLink() {}

    public static String normalize(String input) throws Exception {
        String value = input == null ? "" : input.trim();
        URI uri;
        try {
            uri = new URI(value);
            String scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.ROOT);
            if (scheme.equals("clash") || scheme.equals("clashmeta") || scheme.equals("flclash")) {
                if (!"install-config".equals(uri.getHost())) throw new Exception();
                String subscription = null;
                if (uri.getRawQuery() != null) for (String parameter : uri.getRawQuery().split("&")) {
                    String[] pair = parameter.split("=", 2);
                    if ("url".equals(URLDecoder.decode(pair[0], "UTF-8"))) {
                        if (subscription != null || pair.length != 2) throw new Exception();
                        subscription = URLDecoder.decode(pair[1], "UTF-8");
                    }
                }
                if (subscription == null) throw new Exception();
                uri = new URI(subscription.trim());
                scheme = uri.getScheme() == null ? "" : uri.getScheme().toLowerCase(Locale.ROOT);
            }
            if (!(scheme.equals("http") || scheme.equals("https")) || uri.getHost() == null
                    || uri.getRawUserInfo() != null || uri.getPort() > 65535) throw new Exception();
            String host = uri.getHost().toLowerCase(Locale.ROOT);
            int port = uri.getPort();
            String authority = host + (port < 0 || (port == 80 && scheme.equals("http"))
                    || (port == 443 && scheme.equals("https")) ? "" : ":" + port);
            String path = uri.getRawPath();
            return scheme + "://" + authority + (path == null || path.isEmpty() ? "/" : path)
                    + (uri.getRawQuery() == null ? "" : "?" + uri.getRawQuery());
        } catch (Exception invalid) {
            // Do not include the input or parser message: it may contain a token.
            throw new Exception("地址格式不受支持，请输入 HTTP(S) 订阅或 Clash 导入链接");
        }
    }

    public static String installUri(String scheme, String source) throws Exception {
        return scheme + "://install-config?url=" + URLEncoder.encode(normalize(source), "UTF-8");
    }
}
