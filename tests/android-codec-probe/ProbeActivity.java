package com.lantern.codecprobe;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.Process;
import android.os.SystemClock;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.LinearLayout;
import java.io.ByteArrayInputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Collections;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.json.JSONArray;
import org.json.JSONObject;

/** Independent framework WebViews. No injected JS, bridge or production classes. */
public final class ProbeActivity extends Activity {
    private final ArrayList<WebView> views = new ArrayList<>();
    private final AtomicInteger postFailures = new AtomicInteger();
    private final ThreadPoolExecutor io = new ThreadPoolExecutor(1, 1, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<Runnable>(16), new ThreadPoolExecutor.DiscardPolicy());
    private LinearLayout area;
    private String origin, basePath, mode;
    private int generation, sequence;
    private boolean resumed, focused, destroyed, rendererGone;
    private Bitmap poster;

    private boolean valid(Intent intent) {
        if (intent == null || !Intent.ACTION_VIEW.equals(intent.getAction())) return false;
        Uri u = intent.getData();
        if (u == null || !"http".equals(u.getScheme()) || !"127.0.0.1".equals(u.getHost())
                || u.getPort() < 1 || u.getPort() > 65535 || u.getUserInfo() != null
                || u.getQuery() != null || u.getFragment() != null
                || u.getPath() == null || !u.getPath().matches("/codecqa-[0-9a-f]{12}/")) return false;
        mode = intent.getStringExtra("mode");
        if (mode == null) mode = "multi";
        if (!"multi".equals(mode) && !"single".equals(mode)) return false;
        origin = "http://127.0.0.1:" + u.getPort(); basePath = u.getPath();
        return true;
    }

    private boolean owned(String raw) {
        if (raw == null) return false;
        Uri u = Uri.parse(raw);
        if (!"http".equals(u.getScheme()) || !"127.0.0.1".equals(u.getHost())
                || u.getPort() != Uri.parse(origin).getPort() || u.getUserInfo() != null) return false;
        String p = u.getPath();
        return p != null && (p.equals(basePath + "single") || p.equals(basePath + "media.mp4")
                || p.equals(basePath + "metrics") || p.matches(basePath + "pane/[0-3]"));
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        if (!valid(getIntent())) { finish(); return; }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        LinearLayout controls = new LinearLayout(this);
        button(controls, "QA sample", () -> sample("sample"));
        button(controls, "QA destroy views", () -> { releaseViews(); sample("destroy_views"); });
        button(controls, "QA rebuild single", () -> { releaseViews(); buildViews(true); sample("rebuild_single"); });
        root.addView(controls, new LinearLayout.LayoutParams(-1, -2));
        area = new LinearLayout(this); area.setOrientation(LinearLayout.VERTICAL);
        root.addView(area, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root); WebView.setWebContentsDebuggingEnabled(false);
        buildViews(false); sample("create");
    }

    private void button(LinearLayout row, String text, Runnable action) {
        Button button = new Button(this); button.setAllCaps(false); button.setText(text); button.setTextSize(12);
        button.setOnClickListener(v -> action.run());
        row.addView(button, new LinearLayout.LayoutParams(0, -2, 1));
    }

    private void buildViews(boolean oneFreshPane) {
        generation++; rendererGone = false;
        if (oneFreshPane || "single".equals(mode)) {
            WebView page = createView(); views.add(page);
            area.addView(page, new LinearLayout.LayoutParams(-1, -1));
            page.loadUrl(origin + basePath + (oneFreshPane ? "pane/0" : "single") + "?view=" + generation);
        } else {
            for (int r = 0; r < 2; r++) {
                LinearLayout row = new LinearLayout(this);
                area.addView(row, new LinearLayout.LayoutParams(-1, 0, 1));
                for (int c = 0; c < 2; c++) {
                    int pane = r * 2 + c;
                    WebView page = createView(); views.add(page);
                    row.addView(page, new LinearLayout.LayoutParams(0, -1, 1));
                    page.loadUrl(origin + basePath + "pane/" + pane + "?view=" + generation);
                }
            }
        }
    }

    private WebView createView() {
        final WebView page = new WebView(this);
        WebSettings s = page.getSettings(); s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(true); s.setAllowFileAccess(false); s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false); s.setAllowUniversalAccessFromFileURLs(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false); s.setSupportMultipleWindows(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        page.setWebChromeClient(new WebChromeClient() {
            @Override public Bitmap getDefaultVideoPoster() {
                if (poster == null) poster = Bitmap.createBitmap(320, 180, Bitmap.Config.ARGB_8888);
                return poster;
            }
        });
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView v, String url) { return !owned(url); }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) { return !owned(r.getUrl().toString()); }
            private WebResourceResponse response(String url) {
                return owned(url) ? null : new WebResourceResponse("text/plain", "UTF-8", 403, "Blocked",
                        Collections.<String,String>emptyMap(), new ByteArrayInputStream(new byte[0]));
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, String url) { return response(url); }
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) { return response(r.getUrl().toString()); }
            @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail detail) {
                if (destroyed || v != page || !views.contains(page)) return true;
                rendererGone = true; releaseViews(); sample("renderer_gone"); return true;
            }
        });
        return page;
    }

    private void releaseViews() {
        ArrayList<WebView> oldViews = new ArrayList<>(views);
        views.clear();
        if (area != null) area.removeAllViews();
        for (WebView page : oldViews) {
            page.stopLoading(); page.onPause();
            if (page.getParent() instanceof ViewGroup) ((ViewGroup)page.getParent()).removeView(page);
            page.setWebChromeClient(null); page.setWebViewClient(null); page.destroy();
        }
    }

    private void sample(String event) {
        if (origin == null) return;
        try {
            JSONObject p = new JSONObject(); p.put("event", event); p.put("sequence", ++sequence);
            p.put("elapsedMs", SystemClock.elapsedRealtime()); p.put("pid", Process.myPid());
            p.put("generation", generation); p.put("mode", mode); p.put("resumed", resumed);
            p.put("focused", focused); p.put("destroyed", destroyed); p.put("rendererGone", rendererGone);
            p.put("webViewCount", views.size()); p.put("postFailures", postFailures.get());
            JSONArray visibility = new JSONArray(), attached = new JSONArray();
            for (WebView page : views) { visibility.put(page.getWindowVisibility()); attached.put(page.isAttachedToWindow()); }
            p.put("visibility", visibility); p.put("attached", attached);
            final byte[] bytes = p.toString().getBytes("UTF-8");
            io.execute(() -> {
                HttpURLConnection connection = null;
                try {
                    connection = (HttpURLConnection)new URL(origin + basePath + "native").openConnection();
                    connection.setConnectTimeout(3000); connection.setReadTimeout(3000); connection.setInstanceFollowRedirects(false);
                    connection.setRequestMethod("POST"); connection.setDoOutput(true);
                    connection.setFixedLengthStreamingMode(bytes.length); connection.setRequestProperty("Content-Type", "application/json");
                    try (OutputStream out = connection.getOutputStream()) { out.write(bytes); }
                    if (connection.getResponseCode() != 204) postFailures.incrementAndGet();
                } catch (Exception ignored) { postFailures.incrementAndGet(); }
                finally { if (connection != null) connection.disconnect(); }
            });
        } catch (Exception ignored) { postFailures.incrementAndGet(); }
    }

    @Override protected void onResume() {
        super.onResume(); resumed = true; for (WebView page : views) page.onResume(); sample("resume");
    }
    @Override protected void onPause() {
        resumed = false; for (WebView page : views) page.onPause(); sample("pause"); super.onPause();
    }
    @Override public void onWindowFocusChanged(boolean value) {
        super.onWindowFocusChanged(value); focused = value; sample("window_focus");
    }
    @Override protected void onDestroy() {
        destroyed = true; releaseViews(); sample("destroy"); io.shutdown(); super.onDestroy();
    }
}
