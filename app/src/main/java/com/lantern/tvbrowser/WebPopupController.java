package com.lantern.tvbrowser;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Message;
import android.view.View;
import android.webkit.CookieManager;
import android.webkit.PermissionRequest;
import android.webkit.SslErrorHandler;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.TextView;
import java.util.HashMap;
import java.util.ArrayList;

/** A live popup stack that preserves window.opener in the originating WebView. */
final class WebPopupController {
    interface Host {
        boolean networkReady();
        boolean blockNavigation(String url);
        void dialog(AlertDialog dialog);
        void toast(String message);
        Bitmap poster();
        boolean upload(ValueCallback<Uri[]> callback, WebChromeClient.FileChooserParams params);
        void download(String url, String ua, String disposition, String mime, long length);
        void showVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback);
        void hideVideo();
        void hideVideo(RemoteWebView owner);
        void onActive();
        void onEmpty();
    }
    private final Activity activity;
    private final FrameLayout area;
    private final SharedPreferences prefs;
    private final Host host;
    private final ArrayList<RemoteWebView> children = new ArrayList<>();
    private final HashMap<RemoteWebView, FrameLayout> frames = new HashMap<>();
    private final HashMap<RemoteWebView, TextView> captions = new HashMap<>();
    private boolean closing, handlingRendererFailure;
    WebPopupController(Activity activity, FrameLayout area, SharedPreferences prefs, Host host) {
        this.activity = activity; this.area = area; this.prefs = prefs; this.host = host;
    }
    boolean active() { return !children.isEmpty(); }
    private RemoteWebView current() { return active() ? children.get(children.size()-1) : null; }
    boolean isCurrent(RemoteWebView page) { return page != null && !closing && current() == page; }
    void requestFocus() { RemoteWebView page = current(); if (page != null) page.requestFocus(); }

    boolean create(boolean userGesture, Message result) {
        if (closing) return false;
        if (!userGesture) { host.toast("已阻止网页自动弹窗"); return false; }
        if (!host.networkReady()) { host.toast("网络配置未就绪，已阻止弹窗"); return false; }
        if (children.size() >= 3) { host.toast("父页和弹窗合计最多四个，请先关闭弹窗"); return false; }
        RemoteWebView page = null;
        try {
            page = new RemoteWebView(activity); configure(page);
            RemoteWebView previous = current(); if (previous != null) { previous.stopInput(); frames.get(previous).setVisibility(View.GONE); }
            FrameLayout frame = new FrameLayout(activity); frame.setBackgroundColor(android.graphics.Color.rgb(20, 30, 40));
            TextView caption = new TextView(activity); caption.setTextColor(android.graphics.Color.WHITE); caption.setTextSize(15); caption.setSingleLine(true);
            caption.setText("网页弹窗 · 加载中 · 菜单键打开工具"); caption.setFocusable(true); caption.setOnClickListener(v -> tools());
            int height = Math.round(36 * activity.getResources().getDisplayMetrics().density);
            frame.addView(caption, new FrameLayout.LayoutParams(-1, height));
            FrameLayout.LayoutParams content = new FrameLayout.LayoutParams(-1, -1); content.topMargin = height; frame.addView(page, content);
            children.add(page); frames.put(page, frame); captions.put(page, caption);
            area.addView(frame, new FrameLayout.LayoutParams(-1, -1)); host.onActive(); page.requestFocus();
            ((WebView.WebViewTransport) result.obj).setWebView(page); result.sendToTarget();
            host.toast("已打开网页弹窗；返回可后退 / 关闭，菜单键打开弹窗工具"); return true;
        } catch (RuntimeException | LinkageError error) {
            if (page != null) { if (children.contains(page)) close(page); else page.destroy(); }
            host.toast("系统内核无法打开弹窗"); return false;
        }
    }
    @SuppressWarnings("deprecation")
    private void configure(final RemoteWebView page) {
        page.setBackgroundColor(android.graphics.Color.WHITE);
        WebSettings s = page.getSettings(); s.setBlockNetworkLoads(true);
        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true); s.setUseWideViewPort(true); s.setLoadWithOverviewMode(true);
        s.setSupportZoom(true); s.setBuiltInZoomControls(true); s.setDisplayZoomControls(false);
        s.setAllowFileAccess(false); s.setAllowContentAccess(false);
        s.setAllowFileAccessFromFileURLs(false); s.setAllowUniversalAccessFromFileURLs(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setJavaScriptCanOpenWindowsAutomatically(false); s.setSupportMultipleWindows(true);
        s.setMediaPlaybackRequiresUserGesture(true); s.setTextZoom(prefs.getInt("text_zoom", 110));
        if (Build.VERSION.SDK_INT >= 26) s.setSafeBrowsingEnabled(true);
        if (prefs.getBoolean("desktop", false)) s.setUserAgentString(s.getUserAgentString()
                .replaceAll("\\(Linux; Android[^)]*\\)", "(X11; Linux x86_64)").replace("; wv", "").replace(" Mobile", ""));
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(page, prefs.getBoolean("third_party_cookies", false));
        page.setNavigationMode(prefs.getString("navigation_mode", RemoteWebView.MODE_CURSOR));
        page.setListener(new RemoteWebView.Listener() {
            public void onShowControls() { tools(); }
            public void onCursorActivity() { }
        });
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) { return host.blockNavigation(url); }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return request.isForMainFrame() && host.blockNavigation(request.getUrl().toString());
            }
            @Override public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                if (!host.networkReady()) return new WebResourceResponse("text/plain", "UTF-8", 503, "Proxy not ready", null,
                        new java.io.ByteArrayInputStream(new byte[0]));
                return null;
            }
            @Override public void onPageStarted(WebView view, String url, Bitmap icon) { page.onPageLoading(); caption(page); }
            @Override public void onPageFinished(WebView view, String url) { if (children.contains(page)) { page.refreshTvNavigation(); caption(page); } }
            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                String failed = error == null ? null : error.getUrl();
                String current = view == null ? null : view.getUrl();
                if (failed == null || current == null || failed.equals(current))
                    host.toast("弹窗证书校验失败：" + SslDiagnostics.message(error, current, false).replace('\n', ' '));
            }
            @Override public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {
                if (children.contains(page) && !handlingRendererFailure) {
                    handlingRendererFailure = true;
                    try { closeAll(); } catch (RuntimeException | LinkageError ignored) { }
                    finally { handlingRendererFailure = false; }
                    host.toast("弹窗内核退出，已释放全部弹窗");
                }
                return true;
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override public Bitmap getDefaultVideoPoster() { return host.poster(); }
            @Override public void onReceivedTitle(WebView view, String title) { caption(page); }
            @Override public boolean onCreateWindow(WebView view, boolean dialog, boolean gesture, Message result) { return create(gesture, result); }
            @Override public void onCloseWindow(WebView view) { close(page); }
            @Override public void onPermissionRequest(PermissionRequest request) { request.deny(); }
            @Override public void onGeolocationPermissionsShowPrompt(String origin, android.webkit.GeolocationPermissions.Callback callback) {
                callback.invoke(origin, false, false);
            }
            @Override public boolean onShowFileChooser(WebView view, ValueCallback<Uri[]> callback, FileChooserParams params) { return host.upload(callback, params); }
            @Override public void onShowCustomView(View view, CustomViewCallback callback) { host.showVideo(page, view, callback); }
            @Override public void onHideCustomView() { host.hideVideo(page); }
        });
        page.setDownloadListener((url, ua, disposition, mime, length) -> host.download(url, ua, disposition, mime, length));
        s.setBlockNetworkLoads(!host.networkReady());
    }
    private void caption(RemoteWebView page) {
        TextView caption = captions.get(page);
        if (caption != null) caption.setText("网页弹窗 · " + UrlUtils.displayHost(page.getUrl()) + " · "
                + (page.getTitle() == null ? "加载中" : page.getTitle()) + " · 菜单键：工具");
    }
    void tools() {
        final RemoteWebView page = current(); if (page == null) return;
        page.stopInput(); host.hideVideo();
        String title = page.getTitle();
        String[] options = {"返回网页", "网址 / 搜索", "后退", "前进", "重新加载", "TV 控件模式", "光标模式", "翻页模式", "向下翻页", "向上翻页", "关闭弹窗，返回上层网页", "关闭全部弹窗，返回父页"};
        host.dialog(new AlertDialog.Builder(activity).setTitle("网页弹窗 " + children.size() + " / 3 · " + (title == null ? "加载中" : title))
                .setItems(options, (d, which) -> {
                    if (!children.contains(page)) return;
                    switch (which) {
                        case 1: address(page); return;
                        case 2: if (page.canGoBack() && host.networkReady()) page.goBack(); break;
                        case 3: if (page.canGoForward() && host.networkReady()) page.goForward(); break;
                        case 4: if (host.networkReady()) page.reload(); break;
                        case 5: page.setNavigationMode(RemoteWebView.MODE_TV); break;
                        case 6: page.setNavigationMode(RemoteWebView.MODE_CURSOR); break;
                        case 7: page.setNavigationMode(RemoteWebView.MODE_SCROLL); break;
                        case 8: case 9:
                            d.dismiss();
                            scrollAfterTools(page, which == 8 ? 1 : -1);
                            return;
                        case 10: close(page); return;
                        case 11: closeAll(); return;
                    }
                    page.requestFocus();
                }).setNegativeButton("取消", null).create());
    }
    private void scrollAfterTools(final RemoteWebView page, final int direction) {
        final int generation = page.pageGeneration();
        // Let the native menu dismiss and Chromium restore focus before paging.
        page.postDelayed(() -> {
            if (current() == page && page.pageGeneration() == generation
                    && page.isAttachedToWindow() && page.isShown()
                    && page.hasWindowFocus()) {
                page.requestFocus();
                if (page.isFocused()) page.scrollPage(direction);
            }
        }, 120L);
    }
    private void address(RemoteWebView page) {
        EditText input = new EditText(activity); input.setSingleLine(true); input.setTextSize(20);
        input.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI);
        input.setText(UrlUtils.isHttpUrl(page.getUrl()) ? page.getUrl() : ""); input.selectAll();
        host.dialog(new AlertDialog.Builder(activity).setTitle("弹窗网址 / 搜索").setView(input)
                .setPositiveButton("前往", (d, n) -> {
                    if (children.contains(page) && host.networkReady()) {
                        page.loadUrl(UrlUtils.normalizeInput(input.getText().toString(), prefs.getString("search_engine", "baidu"))); page.requestFocus();
                    }
                }).setNegativeButton("取消", null).create()); input.requestFocus();
    }
    boolean back() {
        RemoteWebView page = current(); if (page == null) return false;
        if (page.canGoBack() && host.networkReady()) page.goBack(); else close(page);
        return true;
    }
    void scrollPage(int direction) { RemoteWebView page = current(); if (page != null) { page.requestFocus(); page.scrollPage(direction); } }
    void pause() { for (RemoteWebView page : children) { page.stopInput(); page.onPause(); } }
    void resume() { for (RemoteWebView page : children) page.onResume(); }
    private void close(RemoteWebView page) {
        if (!children.remove(page)) return;
        FrameLayout frame = frames.remove(page); captions.remove(page);
        try {
            try { host.hideVideo(page); } catch (RuntimeException | LinkageError ignored) { }
            try { page.stopInput(); } catch (RuntimeException | LinkageError ignored) { }
            try { page.stopLoading(); } catch (RuntimeException | LinkageError ignored) { }
            try { page.onPause(); } catch (RuntimeException | LinkageError ignored) { }
            try { if (frame != null) frame.removeView(page); } catch (RuntimeException | LinkageError ignored) { }
            try { if (frame != null) area.removeView(frame); } catch (RuntimeException | LinkageError ignored) { }
            try { page.setWebChromeClient(null); } catch (RuntimeException | LinkageError ignored) { }
            try { page.setWebViewClient(null); } catch (RuntimeException | LinkageError ignored) { }
        } finally {
            try { page.destroy(); } catch (RuntimeException | LinkageError ignored) { }
        }
        RemoteWebView next = current();
        if (!closing && next != null) { frames.get(next).setVisibility(View.VISIBLE); next.requestFocus(); }
        if (!closing && next == null) host.onEmpty();
    }
    void closeAll() {
        if (closing) return;
        closing = true;
        try { for (RemoteWebView page : new ArrayList<>(children)) {
            try { close(page); } catch (RuntimeException | LinkageError ignored) { }
        } }
        finally { closing = false; }
        host.onEmpty();
    }
}
