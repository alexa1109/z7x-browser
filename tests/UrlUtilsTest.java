import com.lantern.tvbrowser.UrlUtils;

/** Run with a JDK; no Android SDK, network, or test library is required. */
public final class UrlUtilsTest {
    private static int assertions;

    public static void main(String[] arguments) {
        same(UrlUtils.DEFAULT_HOME, UrlUtils.normalizeInput(null));
        same(UrlUtils.DEFAULT_HOME, UrlUtils.normalizeInput("   "));
        same("https://example.com", UrlUtils.normalizeInput("example.com"));
        same("https://example.com/A?q=one#two", UrlUtils.normalizeInput("HTTPS://EXAMPLE.COM/A?q=one#two"));
        same("https://example.com/path", UrlUtils.normalizeInput("//example.com/path"));
        same("http://192.168.1.1:8080/admin", UrlUtils.normalizeInput("192.168.1.1:8080/admin"));
        same("http://localhost:3000", UrlUtils.normalizeInput("localhost:3000"));
        same("http://nas:5000", UrlUtils.normalizeInput("nas:5000"));
        same("http://media.local", UrlUtils.normalizeInput("media.local"));
        same("http://[::1]:8080/test", UrlUtils.normalizeInput("[::1]:8080/test"));
        same("https://xn--fsqu00a.xn--0zwm56d", UrlUtils.normalizeInput("例子.测试"));
        same("https://example.com/中文", UrlUtils.normalizeInput("https://example.com/中文"));
        same("https://www.baidu.com/s?wd=%E6%9E%81%E7%B1%B3+%E6%8A%95%E5%BD%B1", UrlUtils.normalizeInput("极米 投影"));
        same("https://www.google.com/search?q=hello", UrlUtils.normalizeInput("hello", "google"));
        same("https://www.bing.com/search?q=hello", UrlUtils.normalizeInput("hello", "bing"));
        same("https://duckduckgo.com/?q=hello", UrlUtils.normalizeInput("hello", "duckduckgo"));
        same("https://www.baidu.com/s?wd=hello", UrlUtils.normalizeInput("https://www.baidu.com/s?wd=hello", "google"));
        searches("hello");
        searches("javascript:alert(1)");
        searches("file:///sdcard/private.txt");
        searches("intent://example/#Intent;scheme=app;end");
        searches("data:text/html,<script>alert(1)</script>");
        searches("https://example.com@evil.example");
        searches("https://example.com\\@evil.example");
        searches("https://example.com:99999");
        searches("999.2.3.4");
        searches("example..com");
        searches("https://example.com\njavascript:alert(1)");
        truth(UrlUtils.isHttpUrl("https://example.com/path"));
        truth(!UrlUtils.isHttpUrl("javascript:alert(1)"));
        truth(!UrlUtils.isHttpUrl("https://"));
        same("example.com:8443", UrlUtils.displayHost("https://EXAMPLE.COM:8443/path"));
        same("", UrlUtils.displayHost("file:///sdcard/test"));
        String castPath = "/lantern-cast/0123456789abcdefghijklmnopqrstuv/watch";
        truth(UrlUtils.isLanCastUrl("http://192.168.1.2:9866" + castPath));
        truth(UrlUtils.isLanCastUrl("http://10.0.0.2:9866" + castPath));
        truth(UrlUtils.isLanCastUrl("http://172.16.0.2:9866" + castPath));
        truth(UrlUtils.isLanCastUrl("http://172.31.0.2:9866" + castPath));
        truth(!UrlUtils.isLanCastUrl("http://172.32.0.2:9866" + castPath));
        truth(!UrlUtils.isLanCastUrl("http://8.8.8.8:9866" + castPath));
        truth(!UrlUtils.isLanCastUrl("http://192.168.1.2.evil.example" + castPath));
        truth(!UrlUtils.isLanCastUrl("http://192.168.1.2:9866" + castPath + "?next=elsewhere"));
        truth(!UrlUtils.isLanCastUrl("http://192.168.1.2:9866" + castPath + "#fragment"));
        truth(!UrlUtils.isLanCastUrl("http://192.168.1.2:9866/lantern-cast/short/watch"));
        truth(!UrlUtils.isLanCastUrl("http://192.168.1.2:9866"));
        truth(!UrlUtils.isLanCastUrl(null));
        System.out.println("UrlUtils: " + assertions + " checks passed");
    }

    private static void searches(String input) {
        String actual = UrlUtils.normalizeInput(input);
        truth(actual.startsWith("https://www.baidu.com/s?wd="));
        truth(UrlUtils.isHttpUrl(actual));
    }

    private static void same(String expected, String actual) {
        assertions++;
        if (!expected.equals(actual)) {
            throw new AssertionError("Expected <" + expected + "> but was <" + actual + ">");
        }
    }

    private static void truth(boolean result) {
        assertions++;
        if (!result) throw new AssertionError("Check " + assertions + " failed");
    }
}
