package com.lantern.tvbrowser;



import android.app.Activity;

import android.app.AlertDialog;

import android.content.ActivityNotFoundException;

import android.content.Intent;

import android.content.SharedPreferences;

import android.content.pm.PackageInfo;

import android.graphics.Bitmap;

import android.graphics.Color;

import android.graphics.Typeface;

import android.graphics.drawable.GradientDrawable;

import android.graphics.drawable.StateListDrawable;

import android.net.Uri;

import android.net.ConnectivityManager;

import android.net.NetworkCapabilities;

import android.net.http.SslError;

import android.os.Build;

import android.os.Bundle;

import android.os.Message;

import android.text.Editable;

import android.text.TextWatcher;

import android.provider.Settings;

import android.text.InputType;

import android.text.TextUtils;

import android.view.Gravity;

import android.view.KeyEvent;

import android.view.View;

import android.view.ViewGroup;

import android.view.WindowManager;

import android.view.inputmethod.EditorInfo;

import android.view.inputmethod.InputMethodManager;

import android.webkit.CookieManager;

import android.webkit.GeolocationPermissions;

import android.webkit.PermissionRequest;

import android.webkit.SslErrorHandler;

import android.webkit.ValueCallback;

import android.webkit.WebChromeClient;

import android.webkit.WebResourceError;

import android.webkit.WebResourceRequest;

import android.webkit.WebResourceResponse;

import android.webkit.WebSettings;

import android.webkit.WebView;

import android.webkit.WebViewClient;

import android.widget.Button;

import android.widget.CheckBox;

import android.widget.EditText;

import android.widget.FrameLayout;

import android.widget.LinearLayout;

import android.widget.ProgressBar;

import android.widget.ScrollView;

import android.widget.TextView;

import android.widget.Toast;

import androidx.webkit.ProxyConfig;

import androidx.webkit.ProxyController;

import androidx.webkit.WebViewFeature;

import java.io.ByteArrayOutputStream;

import java.io.InputStream;

import java.io.OutputStream;

import java.net.InetSocketAddress;

import java.net.Proxy;

import java.net.URL;

import java.net.HttpURLConnection;

import java.util.List;

import java.util.Locale;

import java.util.concurrent.Executor;

import java.util.concurrent.Executors;

import org.json.JSONObject;

import org.json.JSONArray;



/** A dependency-light, D-pad-first Chromium WebView shell for television screens. */

public final class MainActivity extends Activity {

    private static final int BG = 0xff10171d, PANEL = 0xff1b2831, MUTED = 0xffa7b6c1;

    private static final int ACCENT = 0xff5ee0bc, WHITE = 0xfff2f7fa;

    private static final int IMPORT = 31, EXPORT = 32, UPLOAD = 33, DOWNLOAD = 34;

    private BrowserStore store;

    private BrowserTabs tabs;

    private HomeShortcuts shortcuts;

    private Button tabButton;

    private Button backButton, forwardButton;

    private LinearLayout navigationButtons;

    private boolean switchingTab;
    private boolean multiWindowStashed, multiWindowTransition;

    private volatile boolean downloadCancelled;

    private volatile String activeDownloadId;

    private SharedPreferences prefs;

    private FrameLayout root, pageArea;

    private LinearLayout column, toolbar;

    private View home;

    private RemoteWebView web;

    private RemoteWebView explicitNavigationResetPage;

    private int explicitNavigationResetGeneration = -1;

    private RemoteWebView tabScrollRestorePage;
    private BrowserTabs.Tab tabScrollRestoreTab;
    private int tabScrollRestoreX, tabScrollRestoreY, tabScrollRestoreGeneration = -1, tabScrollRestoreTicket;

    private TextView address, status;

    private TextView proxyStatus;

    private boolean leavingVideoWithPageKey;

    private ProgressBar progress;

    private boolean homeVisible = true, desktop, proxyBusy, fullScreenPage;

    private volatile boolean destroyed, proxyReady;

    private boolean pageHadError;

    private boolean castMode, pendingCastMode;

    private volatile int proxyGeneration;

    private int pendingDownloadGeneration;

    private volatile HttpURLConnection activeDownload;

    private String pendingUrl, currentTitle = "", defaultUa = "", versionName = "unknown";

    private String downloadUrl, downloadName;

    private ValueCallback<Uri[]> uploadCallback;

    private View customVideo;
    private RemoteWebView videoOwner;
    private boolean hidingVideo;

    private WebPopupController popups;

    private PhoneRemoteServer phoneRemoteServer;

    private AlertDialog phoneRemoteDialog;

    private WebChromeClient.CustomViewCallback videoCallback;

    private Bitmap defaultVideoPoster;

    private final java.util.concurrent.ExecutorService io = Executors.newSingleThreadExecutor();



    @Override public void onCreate(Bundle state) {

        super.onCreate(state);

        try { versionName = getPackageManager().getPackageInfo(getPackageName(), 0).versionName; }

        catch (android.content.pm.PackageManager.NameNotFoundException ignored) { }

        store = new BrowserStore(this); prefs = store.preferences();

        desktop = prefs.getBoolean("desktop", false);

        fullScreenPage = prefs.getBoolean("fullscreen_page", false);

        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        immersive();

        root = new FrameLayout(this); root.setBackgroundColor(BG);

        column = new LinearLayout(this); column.setOrientation(LinearLayout.VERTICAL);

        root.addView(column, new FrameLayout.LayoutParams(-1, -1));

        setContentView(root);

        createToolbar();

        progress = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);

        progress.setMax(100); progress.setVisibility(View.INVISIBLE);

        column.addView(progress, new LinearLayout.LayoutParams(-1, dp(3)));

        pageArea = new FrameLayout(this);

        column.addView(pageArea, new LinearLayout.LayoutParams(-1, 0, 1));

        status = label("正在检查内核与网络配置…", 12, MUTED);

        status.setPadding(dp(24), dp(6), dp(24), dp(6));

        column.addView(status, new LinearLayout.LayoutParams(-1, dp(32)));

        if (store.isReadOnly()) {

            toolbar.setVisibility(View.GONE);

            TextView text = label("配置来自更新版本的浏览器\n\n为保留现有数据，此版本不会继续写入。\n请安装同签名的新版本后重试。", 20, WHITE);

            text.setPadding(dp(40), dp(40), dp(40), dp(40)); pageArea.addView(text);

            status.setText("数据版本保护已启用"); return;

        }

        tabs = new BrowserTabs(prefs);

        shortcuts = new HomeShortcuts(prefs);

        try { createWebView(); }

        catch (RuntimeException | LinkageError e) {

            showNoWebView(e); return;

        }

        boolean restoreTab = !tabs.current().home && UrlUtils.isHttpUrl(tabs.current().url);

        String restoreUrl = tabs.current().url;

        switchingTab = true; showHome(); switchingTab = false;

        if (restoreTab) pendingUrl = restoreUrl;

        if (getIntent() != null && getIntent().getData() != null) {

            String incoming = getIntent().getDataString();

            if (UrlUtils.isHttpUrl(incoming)) {

                pendingUrl = incoming;

                pendingCastMode = getIntent().getBooleanExtra("lantern.cast", false) && UrlUtils.isLanCastUrl(incoming);

            }

        }

        applyProxy();

    }



    private void createToolbar() {

        toolbar = new LinearLayout(this); toolbar.setGravity(Gravity.CENTER_VERTICAL);

        toolbar.setPadding(dp(18), dp(8), dp(18), dp(8)); toolbar.setBackgroundColor(BG);

        TextView brand = label("◈  灯塔", 20, ACCENT); brand.setTypeface(null, Typeface.BOLD);

        toolbar.addView(brand, new LinearLayout.LayoutParams(dp(90), -2));

        navigationButtons = new LinearLayout(this); navigationButtons.setGravity(Gravity.CENTER_VERTICAL);

        backButton = button("‹", v -> { if (web != null && web.canGoBack()) revealPageAndRun(() -> web.goBack()); else showHome(); });

        backButton.setContentDescription("后退"); backButton.setTextSize(25);

        forwardButton = button("›", v -> { if (web != null && web.canGoForward()) revealPageAndRun(() -> web.goForward()); });

        forwardButton.setContentDescription("前进"); forwardButton.setTextSize(25);

        Button reloadButton = button("↻", v -> { if (web != null && proxyReady && !homeVisible) revealPageAndRun(() -> web.reload()); });

        reloadButton.setContentDescription("重新加载"); reloadButton.setTextSize(21);

        for (Button b : new Button[]{backButton, forwardButton, reloadButton}) {

            LinearLayout.LayoutParams np = new LinearLayout.LayoutParams(dp(42), dp(44));

            np.setMargins(0, 0, dp(5), 0); navigationButtons.addView(b, np);

        }

        toolbar.addView(navigationButtons, new LinearLayout.LayoutParams(-2, -2));

        address = label("输入网址或搜索", 15, WHITE);

        address.setSingleLine(true); address.setEllipsize(TextUtils.TruncateAt.MIDDLE);

        address.setGravity(Gravity.CENTER_VERTICAL); address.setPadding(dp(18), 0, dp(18), 0);

        address.setBackground(focusBackground()); address.setFocusable(true); address.setClickable(true);

        address.setOnClickListener(v -> addressDialog());

        LinearLayout.LayoutParams field = new LinearLayout.LayoutParams(0, dp(44), 1);

        field.setMargins(0, 0, dp(12), 0); toolbar.addView(address, field);

        Button homeButton = button("主页", v -> showHome());

        toolbar.addView(homeButton, new LinearLayout.LayoutParams(dp(80), dp(44)));

        tabButton = button("标签 1", v -> tabsDialog());

        LinearLayout.LayoutParams tp = new LinearLayout.LayoutParams(dp(88), dp(44));

        tp.setMargins(dp(8), 0, 0, 0); toolbar.addView(tabButton, tp);

        Button menu = button("菜单", v -> controls());

        LinearLayout.LayoutParams mp = new LinearLayout.LayoutParams(dp(80), dp(44));

        mp.setMargins(dp(8), 0, 0, 0); toolbar.addView(menu, mp);

        column.addView(toolbar, new LinearLayout.LayoutParams(-1, dp(64)));

        applyToolbarLayout();

    }



    private void applyToolbarLayout() {

        if (toolbar == null) return;

        boolean compact = prefs.getBoolean("toolbar_compact", false);

        toolbar.setPadding(dp(compact ? 12 : 18), dp(compact ? 4 : 8), dp(compact ? 12 : 18), dp(compact ? 4 : 8));

        ViewGroup.LayoutParams size = toolbar.getLayoutParams(); size.height = dp(compact ? 54 : 64); toolbar.setLayoutParams(size);

        navigationButtons.setVisibility(prefs.getBoolean("toolbar_navigation", true) ? View.VISIBLE : View.GONE);

    }



    private void appearanceDialog() {

        String[] options = {"首页快捷入口列数", prefs.getBoolean("toolbar_compact", false) ? "切换舒展工具栏" : "切换紧凑工具栏",

                prefs.getBoolean("toolbar_navigation", true) ? "隐藏顶部导航按钮" : "显示顶部导航按钮", "恢复默认布局"};

        new TvDialogBuilder().setTitle("外观与布局").setItems(options, (d, which) -> {

            if (which == 0) { homeLayoutDialog(); return; }

            if (which == 1) prefs.edit().putBoolean("toolbar_compact", !prefs.getBoolean("toolbar_compact", false)).apply();

            if (which == 2) prefs.edit().putBoolean("toolbar_navigation", !prefs.getBoolean("toolbar_navigation", true)).apply();

            if (which == 3) prefs.edit().remove("toolbar_compact").remove("toolbar_navigation").remove("home_shortcut_columns").apply();

            applyToolbarLayout(); if (homeVisible) showHome();

        }).setNegativeButton("返回", null).show();

    }



    @SuppressWarnings("deprecation") private RemoteWebView createWebView() {

        final RemoteWebView page = new RemoteWebView(this);
        web = page;
        try {

        web.setBackgroundColor(Color.WHITE);

        web.setListener(new RemoteWebView.Listener() {

            @Override public void onShowControls() { controls(); }

            @Override public void onCursorActivity() { explicitNavigationResetPage = null; cancelTabScrollRestore(); }

        });

        web.setNavigationMode(savedNavigationMode());

        WebSettings s = web.getSettings();

        // Nothing can load until the process-wide proxy callback has completed.

        s.setBlockNetworkLoads(true);

        s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);

        s.setLoadWithOverviewMode(true); s.setUseWideViewPort(true);

        s.setSupportZoom(true); s.setBuiltInZoomControls(true); s.setDisplayZoomControls(false);

        s.setAllowFileAccess(false); s.setAllowContentAccess(false);

        s.setAllowFileAccessFromFileURLs(false); s.setAllowUniversalAccessFromFileURLs(false);

        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);

        s.setJavaScriptCanOpenWindowsAutomatically(false); s.setSupportMultipleWindows(true);

        s.setMediaPlaybackRequiresUserGesture(true);

        s.setTextZoom(prefs.getInt("text_zoom", 110));

        if (Build.VERSION.SDK_INT >= 26) s.setSafeBrowsingEnabled(true);

        defaultUa = s.getUserAgentString(); setDesktopUa();

        CookieManager.getInstance().setAcceptCookie(true);

        CookieManager.getInstance().setAcceptThirdPartyCookies(web, prefs.getBoolean("third_party_cookies", false));

        web.setWebViewClient(new WebViewClient() {

            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) { return checkNavigation(url); }

            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest req) {

                if (req.isForMainFrame() && req.hasGesture()) { explicitNavigationResetPage = null; cancelTabScrollRestore(); }

                return req.isForMainFrame() && checkNavigation(req.getUrl().toString());

            }

            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest req) {

                if (!proxyReady)

                    return new WebResourceResponse("text/plain", "UTF-8", 503, "Proxy not ready", null,

                            new java.io.ByteArrayInputStream(new byte[0]));

                return super.shouldInterceptRequest(v, req);

            }

            @Override public void onPageStarted(WebView v, String url, android.graphics.Bitmap icon) {

                if (web == null || v != web) return;

                web.onPageLoading();

                if (tabScrollRestorePage == web) {
                    if (tabScrollRestoreGeneration < 0) tabScrollRestoreGeneration = web.pageGeneration();
                    else cancelTabScrollRestore();
                }

                if (explicitNavigationResetPage == web) explicitNavigationResetGeneration = web.pageGeneration();

                if (tabs != null && UrlUtils.isHttpUrl(url) && !castMode) { tabs.current().url = url; tabs.current().home = false; }

                if (castMode && !UrlUtils.isLanCastUrl(url)) {

                    castMode = false; web.setNavigationMode(savedNavigationMode()); setPageChrome();

                }

                pageHadError = false; address.setText(url); progress.setVisibility(View.VISIBLE);

                status.setText(networkLabel() + "  ·  加载中…");

            }

            @Override public void onPageCommitVisible(WebView v, String url) {

                resetExplicitNavigationScroll(v, url, false);
                restoreTabScroll(v, url, false);

            }

            @Override public void onPageFinished(WebView v, String url) {

                if (web == null || v != web) return;

                resetExplicitNavigationScroll(v, url, true);
                restoreTabScroll(v, url, true);

                web.refreshTvNavigation();

                progress.setVisibility(View.INVISIBLE);

                if (!pageHadError && !castMode && proxyReady && UrlUtils.isHttpUrl(url)) store.add("history", v.getTitle(), url);

                if (!castMode) saveTab();

                if (!homeVisible) address.setText(url);

                if (pageHadError && !homeVisible) status.setText("加载失败 · 请检查网络 / 代理，菜单可重新加载");

                else updateStatus();

            }

            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {

                handler.cancel(); pageHadError = true;

                String failed = error == null ? null : error.getUrl();

                String current = view == null ? null : view.getUrl();

                boolean mainFrame = failed == null || current == null || failed.equals(current);

                if (mainFrame) {

                    final String details = SslDiagnostics.message(error, current, prefs.getBoolean("proxy_enabled", false) || systemVpnActive());

                    runOnUiThread(() -> message("证书校验未通过", details));

                }

            }

            @Override public void onReceivedError(WebView v, WebResourceRequest req, WebResourceError error) {

                if (req.isForMainFrame()) { pageHadError = true; status.setText("加载失败 · 请检查网络 / 代理，菜单可重新加载"); }

            }

            @Override public void onReceivedError(WebView v, int code, String description, String url) {

                if (Build.VERSION.SDK_INT < 23) { pageHadError = true; status.setText("加载失败 · " + description); }

            }

            @Override public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail) {

                if (destroyed || view != page || web != page) return true;

                // Invalidate the failed owner before provider callbacks can reenter.
                web = null;
                proxyReady = false;
                try {
                    try { closeVideo(); }
                    finally { if (popups != null) popups.closeAll(); }
                } catch (RuntimeException | LinkageError ignored) {
                    // A failed provider must not skip disposal of the captured owner.
                } finally {
                    try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }
                }

                if (!destroyed && web == null) {
                    message("网页内核已退出", "请退出并重新打开浏览器。若反复发生，请更新投影仪固件或系统 WebView。收藏与设置仍保留。");
                    showHome();
                }

                return true;

            }

        });

        web.setWebChromeClient(new WebChromeClient() {

            @Override public Bitmap getDefaultVideoPoster() {

                // Some vendor WebView 66 builds lack the framework poster resource

                // and dereference its null bitmap. Always supply our own poster.

                if (defaultVideoPoster == null) {

                    defaultVideoPoster = Bitmap.createBitmap(320, 180, Bitmap.Config.ARGB_8888);

                    defaultVideoPoster.eraseColor(PANEL);

                }

                return defaultVideoPoster;

            }

            @Override public void onProgressChanged(WebView v, int value) { if (v == web) progress.setProgress(value); }

            @Override public void onReceivedTitle(WebView v, String title) { if (v == web) { currentTitle = title == null ? "" : title; saveTab(); } }

            @Override public boolean onCreateWindow(WebView view, boolean dialog, boolean userGesture, Message result) {

                if (web != null) web.stopInput();

                return popupController().create(userGesture, result);

            }

            @Override public void onCloseWindow(WebView window) { if (window == web) closeTab(); }

            @Override public void onPermissionRequest(PermissionRequest request) { request.deny(); }

            @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback cb) {

                cb.invoke(origin, false, false);

            }

            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> callback, FileChooserParams params) {

                return chooseUpload(callback, params);

            }

            @Override public void onShowCustomView(View view, CustomViewCallback callback) {

                showCustomVideo(page, view, callback);

            }

            @Override public void onHideCustomView() { if (videoOwner == page) closeVideo(); }

        });

        web.setDownloadListener(this::beginDownload);

        pageArea.addView(web, new FrameLayout.LayoutParams(-1, -1));
        } catch (RuntimeException | LinkageError error) {
            if (web == page) web = null;
            try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }
            throw error;
        }
        return page;

    }



    private void beginDownload(String url, String ua, String disposition, String mime, long length) {

            if (activeDownloadId != null) { toast("已有文件下载中，请在下载管理中查看或取消"); return; }

            if (!UrlUtils.isHttpUrl(url)) { toast("暂不支持 blob / data 下载链接"); return; }

            if (!proxyReady) { toast("代理尚未就绪，已阻止下载"); return; }

            downloadUrl = url;

            pendingDownloadGeneration = proxyGeneration;

            downloadName = android.webkit.URLUtil.guessFileName(url, disposition, mime);

            Intent intent = new Intent(Intent.ACTION_CREATE_DOCUMENT).setType("application/octet-stream")

                    .addCategory(Intent.CATEGORY_OPENABLE).putExtra(Intent.EXTRA_TITLE, downloadName);

            try { startActivityForResult(intent, DOWNLOAD); }

            catch (ActivityNotFoundException e) { message("无法保存文件", "系统没有提供文件选择器。可使用支持 SAF 的文件管理器，或改用电脑下载。"); }

    }



    private boolean chooseUpload(ValueCallback<Uri[]> callback, WebChromeClient.FileChooserParams params) {

        if (!proxyReady) { callback.onReceiveValue(null); toast("网络配置未就绪"); return true; }

        if (uploadCallback != null) uploadCallback.onReceiveValue(null);

        uploadCallback = callback;

        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT);

        intent.addCategory(Intent.CATEGORY_OPENABLE); intent.setType("*/*");

        String[] accept = params.getAcceptTypes();

        if (accept != null && accept.length == 1 && accept[0] != null && accept[0].contains("/")) intent.setType(accept[0]);

        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, params.getMode() == WebChromeClient.FileChooserParams.MODE_OPEN_MULTIPLE);

        try { startActivityForResult(intent, UPLOAD); }

        catch (ActivityNotFoundException e) { uploadCallback.onReceiveValue(null); uploadCallback = null; toast("系统缺少文件选择器"); }

        return true;

    }



    private boolean isVideoOwnerLive(RemoteWebView owner) {
        if (destroyed || owner == null) return false;
        if (popups != null && popups.active()) return popups.isCurrent(owner);
        return owner == web && !homeVisible;
    }

    private static void finishVideoCallback(WebChromeClient.CustomViewCallback callback) {
        if (callback == null) return;
        try { callback.onCustomViewHidden(); }
        catch (RuntimeException | LinkageError ignored) { }
    }

    private void showCustomVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback) {

        if (!isVideoOwnerLive(owner) || hidingVideo || customVideo != null || view == null) {
            finishVideoCallback(callback); return;
        }

        customVideo = view; videoOwner = owner; videoCallback = callback;

        owner.stopInput();

        column.setVisibility(View.GONE); root.addView(view, new FrameLayout.LayoutParams(-1, -1));

        view.requestFocus(); immersive();

        toast("返回退出视频全屏；长按下键可退出并向下翻页");

    }



    private WebPopupController popupController() {

        if (popups == null) popups = new WebPopupController(this, pageArea, prefs, new WebPopupController.Host() {

            public boolean networkReady() { return proxyReady && !destroyed && !store.isReadOnly(); }

            public boolean blockNavigation(String url) { return checkNavigation(url); }

            public void dialog(AlertDialog dialog) { showTvDialog(dialog); }

            public void toast(String value) { MainActivity.this.toast(value); }

            public Bitmap poster() {

                if (defaultVideoPoster == null) { defaultVideoPoster = Bitmap.createBitmap(320, 180, Bitmap.Config.ARGB_8888); defaultVideoPoster.eraseColor(PANEL); }

                return defaultVideoPoster;

            }

            public boolean upload(ValueCallback<Uri[]> cb, WebChromeClient.FileChooserParams params) { return chooseUpload(cb, params); }

            public void download(String url, String ua, String disposition, String mime, long length) { beginDownload(url, ua, disposition, mime, length); }

            public void showVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback) { showCustomVideo(owner, view, callback); }

            public void hideVideo() { closeVideo(); }

            public void hideVideo(RemoteWebView owner) { if (videoOwner == owner) closeVideo(); }

            public void onActive() { setPageChrome(); }

            public void onEmpty() {

                setPageChrome();

                if (uploadCallback != null) { uploadCallback.onReceiveValue(null); uploadCallback = null; }

                if (!destroyed && web != null && !homeVisible) web.requestFocus();

            }

        });

        return popups;

    }



    private boolean checkNavigation(String url) {

        if (!proxyReady) { toast("网络配置未就绪，已阻止访问"); return true; }

        if (UrlUtils.isHttpUrl(url) || "about:blank".equals(url)) return false;

        toast("已阻止外部应用或特殊协议链接"); return true;

    }



    private void showHome() {

        explicitNavigationResetPage = null;
        cancelTabScrollRestore();

        if (popups != null) popups.closeAll();

        homeVisible = true;

        castMode = false;

        if (web != null) web.setNavigationMode(savedNavigationMode());

        setPageChrome();

        if (web != null) { web.stopLoading(); web.stopInput(); web.setVisibility(View.GONE); }

        if (home != null) pageArea.removeView(home);

        ScrollView scroll = new ScrollView(this); scroll.setFillViewport(true);

        LinearLayout content = new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL);

        content.setPadding(dp(42), dp(25), dp(42), dp(20));

        scroll.addView(content, new ScrollView.LayoutParams(-1, -2));

        TextView eyebrow = label("L A N T E R N   /   T V   B R O W S E R", 11, ACCENT);

        content.addView(eyebrow);

        TextView heading = label("让大屏，自由上网。", 32, WHITE);

        heading.setTypeface(null, Typeface.BOLD); heading.setPadding(0, dp(9), 0, dp(4)); content.addView(heading);

        TextView sub = label("为遥控器设计  ·  Chromium 网页内核  ·  独立代理配置", 14, MUTED); content.addView(sub);

        LinearLayout search = new LinearLayout(this); search.setGravity(Gravity.CENTER_VERTICAL);

        EditText input = input("输入网址，或搜索你想看的内容", ""); input.setSingleLine(true);

        input.setImeOptions(EditorInfo.IME_ACTION_GO);

        input.setOnEditorActionListener((v, action, event) -> { open(input.getText().toString()); return true; });

        search.addView(input, new LinearLayout.LayoutParams(0, dp(52), 1));

        Button go = button("前往  →", v -> open(input.getText().toString()));

        LinearLayout.LayoutParams gp = new LinearLayout.LayoutParams(dp(108), dp(52)); gp.setMargins(dp(12), 0, 0, 0); search.addView(go, gp);

        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-1, -2); sp.setMargins(0, dp(22), 0, dp(22)); content.addView(search, sp);

        TextView tag = label("常用入口", 13, MUTED); content.addView(tag);

        List<HomeShortcuts.Entry> entries = shortcuts.entries();

        final View[] firstShortcut = new View[1];

        if (entries.isEmpty()) {

            content.addView(label("暂无快捷入口", 14, MUTED));

        }

        int columns = homeShortcutColumns();

        for (int start = 0; start < entries.size(); start += columns) {

            LinearLayout cards = new LinearLayout(this);

            for (int columnIndex = 0; columnIndex < columns; columnIndex++) {

                int i = start + columnIndex;

                LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(0, dp(60), 1);

                cp.setMargins(0, dp(8), columnIndex == columns - 1 ? 0 : dp(12), 0);

                if (i < entries.size()) {

                    final String url = entries.get(i).url; final int shortcutIndex = i;

                    Button b = button(entries.get(i).title + "  ↗\n" + UrlUtils.displayHost(url), v -> open(url));

                    b.setTextSize(14); b.setMaxLines(2); b.setEllipsize(TextUtils.TruncateAt.END);

                    b.setContentDescription(entries.get(i).title + "，长按编辑快捷入口");

                    b.setOnLongClickListener(v -> { shortcutActions(shortcutIndex); return true; });

                    if (i == 0) firstShortcut[0] = b;

                    cards.addView(b, cp);

                } else {

                    View spacer = new View(this);

                    spacer.setVisibility(View.INVISIBLE);

                    cards.addView(spacer, cp);

                }

            }

            content.addView(cards);

        }

        LinearLayout customize = new LinearLayout(this);

        Button manage = button("管理快捷入口", v -> shortcutsDialog());

        LinearLayout.LayoutParams manageParams = new LinearLayout.LayoutParams(0, dp(44), 1);

        manageParams.setMargins(0, dp(8), dp(12), 0); customize.addView(manage, manageParams);

        Button layout = button("调整首页布局", v -> homeLayoutDialog());

        LinearLayout.LayoutParams layoutParams = new LinearLayout.LayoutParams(0, dp(44), 1);

        layoutParams.setMargins(0, dp(8), 0, 0); customize.addView(layout, layoutParams); content.addView(customize);

        input.setOnKeyListener((view, keyCode, event) -> {

            if (event.getAction() != KeyEvent.ACTION_DOWN) return false;

            if (keyCode == KeyEvent.KEYCODE_DPAD_DOWN) {

                return (firstShortcut[0] != null ? firstShortcut[0] : manage).requestFocus();

            }

            if (keyCode == KeyEvent.KEYCODE_DPAD_RIGHT

                    && input.getSelectionStart() == input.getSelectionEnd()

                    && input.getSelectionEnd() == input.length()) {

                return go.requestFocus();

            }

            return false;

        });

        LinearLayout tools = new LinearLayout(this);

        addHomeTool(tools, "☆  我的收藏", v -> entriesDialog("bookmarks"));

        addHomeTool(tools, "◷  最近访问", v -> entriesDialog("history"));

        addHomeTool(tools, "⇄  代理与网络", v -> proxyDialog());

        addHomeTool(tools, "ⓘ  使用与兼容性", v -> compatibility());

        addHomeTool(tools, "电脑投屏", v -> castingDialog());

        addHomeTool(tools, "四窗口浏览", v -> runBrowserAction(24));

        LinearLayout.LayoutParams tp = new LinearLayout.LayoutParams(-1, dp(64)); tp.setMargins(0, dp(18), 0, 0); content.addView(tools, tp);

        TextView hint = label("TV 模式：方向键选择控件 · 确认键操作 · 长按确认 / 菜单键打开工具 · 可切换光标与翻页", 12, MUTED);

        hint.setPadding(0, dp(18), 0, 0); content.addView(hint);

        home = scroll; pageArea.addView(home, new FrameLayout.LayoutParams(-1, -1));

        address.setText("输入网址或搜索"); progress.setVisibility(View.INVISIBLE); updateStatus();

        go.requestFocus();

        if (!switchingTab && tabs != null) { tabs.current().home = true; tabs.save(); refreshTabButton(); }

    }



    private void addHomeTool(LinearLayout row, String title, View.OnClickListener action) {

        Button b = button(title, action); b.setTextSize(13);

        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(0, dp(52), 1); p.setMargins(0, 0, dp(8), 0); row.addView(b, p);

    }



    private int homeShortcutColumns() {

        int columns = prefs.getInt("home_shortcut_columns", 4);

        return columns >= 2 && columns <= 4 ? columns : 4;

    }



    private void homeLayoutDialog() {

        String[] labels = {"两列", "三列", "四列"};

        int checked = homeShortcutColumns() - 2;

        new TvDialogBuilder().setTitle("首页快捷入口布局")

                .setSingleChoiceItems(labels, checked, (dialog, which) -> {

                    prefs.edit().putInt("home_shortcut_columns", which + 2).apply();

                    dialog.dismiss();

                    showHome();

                }).setNegativeButton("返回", null).show();

    }



    private void shortcutsDialog() {

        List<HomeShortcuts.Entry> entries = shortcuts.entries();

        String[] labels = new String[entries.size() + 1]; labels[0] = "＋ 添加快捷入口";

        for (int i = 0; i < entries.size(); i++) labels[i + 1] = entries.get(i).title + "\n" + UrlUtils.displayHost(entries.get(i).url);

        new TvDialogBuilder().setTitle("首页快捷入口 · " + entries.size() + " / " + HomeShortcuts.LIMIT)

                .setItems(labels, (dialog, index) -> {

                    if (index == 0) {

                        if (entries.size() >= HomeShortcuts.LIMIT) { toast("最多添加 8 个快捷入口"); return; }

                        editShortcut(-1);

                    } else shortcutActions(index - 1);

                }).setNegativeButton("返回", null).show();

    }



    private void shortcutActions(int index) {

        List<HomeShortcuts.Entry> entries = shortcuts.entries();

        if (index < 0 || index >= entries.size()) return;

        HomeShortcuts.Entry entry = entries.get(index);

        String[] actions = {"打开", "编辑", "上移", "下移", "删除"};

        new TvDialogBuilder().setTitle(entry.title).setItems(actions, (dialog, action) -> {

            switch (action) {

                case 0: open(entry.url); break;

                case 1: editShortcut(index); break;

                case 2: if (shortcuts.move(index, -1)) showHome(); else toast("已经在最上方"); break;

                case 3: if (shortcuts.move(index, 1)) showHome(); else toast("已经在最下方"); break;

                case 4:

                    new TvDialogBuilder().setTitle("删除快捷入口？").setMessage(entry.title)

                            .setPositiveButton("删除", (confirm, which) -> {

                                if (shortcuts.remove(index)) showHome(); else toast("删除失败；设置未更改");

                            }).setNegativeButton("取消", null).show();

                    break;

            }

        }).setNegativeButton("返回", null).show();

    }



    private void editShortcut(int index) { editShortcut(index, "", ""); }



    private void editShortcut(int index, String suggestedTitle, String suggestedUrl) {

        List<HomeShortcuts.Entry> entries = shortcuts.entries();

        boolean editing = index >= 0 && index < entries.size();

        HomeShortcuts.Entry existing = editing ? entries.get(index) : null;

        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL);

        EditText title = input("名称（最多 48 个字符）", existing == null ? suggestedTitle : existing.title);

        title.setSingleLine(true); box.addView(title, new LinearLayout.LayoutParams(-1, dp(58)));

        EditText url = input("https://example.com", existing == null ? suggestedUrl : existing.url);

        url.setSingleLine(true); url.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);

        box.addView(url, new LinearLayout.LayoutParams(-1, dp(58)));

        AlertDialog dialog = new TvDialogBuilder().setTitle(editing ? "编辑快捷入口" : "添加快捷入口")

                .setView(padded(box)).setPositiveButton("保存", (d, which) -> {

                    String name = title.getText().toString().trim(), target = url.getText().toString().trim();

                    boolean saved = editing ? shortcuts.update(index, name, target) : shortcuts.add(name, target);

                    if (saved) {

                        if (!editing && !homeVisible) toast("已添加到首页快捷入口");

                        else showHome();

                    } else toast("保存失败；请填写名称和有效的 HTTP / HTTPS 地址");

                }).setNegativeButton("取消", null).create();

        showTvDialog(dialog);
        // Some TV builds let single-line EditText consume vertical D-pad keys
        // without moving focus. Keep text-caret Left/Right, but make this form's
        // two fields and footer reachable with an ordinary TV remote.
        View.OnKeyListener fieldNavigation = (view, keyCode, event) -> {
            View target;
            if (keyCode == KeyEvent.KEYCODE_DPAD_DOWN)
                target = view == title ? url : dialog.getButton(AlertDialog.BUTTON_POSITIVE);
            else if (keyCode == KeyEvent.KEYCODE_DPAD_UP && view == url) target = title;
            else return false;
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) target.requestFocus();
            return true;
        };
        title.setOnKeyListener(fieldNavigation); url.setOnKeyListener(fieldNavigation);
        View.OnKeyListener footerNavigation = (view, keyCode, event) -> {
            if (keyCode != KeyEvent.KEYCODE_DPAD_UP) return false;
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) url.requestFocus();
            return true;
        };
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnKeyListener(footerNavigation);
        dialog.getButton(AlertDialog.BUTTON_NEGATIVE).setOnKeyListener(footerNavigation);
        title.requestFocus();

    }



    private void addCurrentShortcut() {

        if (homeVisible || web == null || !UrlUtils.isHttpUrl(web.getUrl())) {

            toast("先打开一个网页"); return;

        }

        if (shortcuts.entries().size() >= HomeShortcuts.LIMIT) {

            toast("首页快捷入口已满，请先管理或删除一个"); return;

        }

        editShortcut(-1, HomeShortcuts.suggestedTitle(currentTitle, web.getUrl()), web.getUrl());

    }



    private void open(String raw) {

        open(raw, false);

    }

    void openFromPhone(String raw) { open(raw); }



    private void open(String raw, boolean requestCast) {

        if (raw == null || raw.trim().isEmpty()) return;
        cancelTabScrollRestore();

        if (popups != null) popups.closeAll();

        String url = UrlUtils.normalizeInput(raw, prefs.getString("search_engine", "baidu"));

        boolean nextCastMode = requestCast && UrlUtils.isLanCastUrl(url);

        if (web == null) { message("网页内核不可用", "请更新固件 / WebView 后重新打开浏览器。"); return; }

        if (!proxyReady) { pendingUrl = url; pendingCastMode = nextCastMode; message("网络暂不可用", proxyBusy ? "正在应用代理配置，请稍候。" : "请在“代理与网络”中修正设置，或明确切换到系统网络。"); return; }

        pendingUrl = null; pendingCastMode = false; hideKeyboard();

        castMode = nextCastMode;

        if (tabs != null && !castMode) {

            tabs.current().url = url; tabs.current().home = false;

            tabs.current().x = 0; tabs.current().y = 0; tabs.save();

        }

        web.setNavigationMode(castMode ? RemoteWebView.MODE_SCROLL : savedNavigationMode());

        homeVisible = false; if (home != null) home.setVisibility(View.GONE);

        setPageChrome();

        web.setVisibility(View.VISIBLE); web.requestFocus(); web.resetCursorPosition();

        // WebView 66 may restore the old document's scroll after loadUrl(), so
        // reset again once this explicit navigation has committed. Fragment
        // navigation and history/tab restoration keep their own positions.
        explicitNavigationResetPage = Uri.parse(url).getFragment() == null ? web : null;
        explicitNavigationResetGeneration = -1;
        address.setText(url); web.prepareForNavigation(); web.loadUrl(url); updateStatus();

    }



    private void resetExplicitNavigationScroll(WebView view, String url, boolean finished) {

        if (destroyed || homeVisible || view != web || view != explicitNavigationResetPage
                || explicitNavigationResetGeneration != web.pageGeneration()
                || url == null || !url.equals(view.getUrl())) return;
        if (Uri.parse(url).getFragment() != null) { explicitNavigationResetPage = null; return; }
        view.scrollTo(0, 0);
        view.evaluateJavascript("window.scrollTo(0,0);", null);
        if (finished) explicitNavigationResetPage = null;

    }

    private void cancelTabScrollRestore() {
        ++tabScrollRestoreTicket;
        tabScrollRestorePage = null; tabScrollRestoreTab = null; tabScrollRestoreGeneration = -1;
    }

    private void restoreTabScroll(WebView view, String url, boolean finished) {
        if (destroyed || homeVisible || view != web || view != tabScrollRestorePage
                || tabs.current() != tabScrollRestoreTab
                || url == null || !url.equals(view.getUrl())
                || tabScrollRestoreGeneration != web.pageGeneration()) return;
        final RemoteWebView page = tabScrollRestorePage;
        final BrowserTabs.Tab tab = tabScrollRestoreTab;
        final int x = tabScrollRestoreX, y = tabScrollRestoreY;
        final int generation = tabScrollRestoreGeneration, ticket = tabScrollRestoreTicket;
        page.scrollTo(x, y);
        // Old WebView can finish layout/focus scrolling after these callbacks.
        // Keep the immutable snapshot until the final guarded restoration;
        // title/finish callbacks must not save the new view's temporary zero.
        page.postDelayed(() -> {
            if (destroyed || homeVisible || web != page || tabs.current() != tab
                    || tabScrollRestorePage != page || tabScrollRestoreTicket != ticket
                    || page.pageGeneration() != generation) return;
            page.scrollTo(x, y);
            if (finished) { cancelTabScrollRestore(); saveTab(); }
        }, 100L);
    }

    private void addressDialog() {

        EditText field = input("https://example.com 或搜索词", homeVisible || web == null ? "" : web.getUrl());

        field.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);

        field.setSelectAllOnFocus(true); field.setSingleLine(true);

        AlertDialog d = new TvDialogBuilder().setTitle("网址 / 搜索")

                .setView(padded(field)).setPositiveButton("前往", (dialog, which) -> open(field.getText().toString()))

                .setNegativeButton("取消", null).create();

        field.setOnEditorActionListener((v, action, event) -> { d.dismiss(); open(field.getText().toString()); return true; });

        showTvDialog(d); field.requestFocus();

    }



    private void controls() {

        if (destroyed || store == null || store.isReadOnly()) return;

        if (popups != null && popups.active()) { popups.tools(); return; }

        if (web != null) web.stopInput();

        String[] groups = {"网页与窗口", "收藏与记录", "外观与设置", "网络与投屏", "全部工具"};

        int[][] actions = {{0, 1, 2, 3, 4, 17, 24, 8, 15, 16, 18, 13}, {5, 6, 7, 23, 19, 21},

                {25, 9, 10, 20, 12}, {11, 14, 26}};

        new TvDialogBuilder().setTitle("浏览工具").setItems(groups, (dialog, which) -> {

            if (which == 4) {

                int[] all = new int[browserActions().length];

                for (int i = 0; i < all.length; i++) all[i] = i;

                browserActionGroup("全部工具", all);

            } else browserActionGroup(groups[which], actions[which]);

        }).setNegativeButton("返回网页", null).show();

    }



    private String[] browserActions() {

        return new String[]{"输入网址 / 搜索", "后退", "前进", "重新加载", "返回主页", "收藏当前网页", "我的收藏", "最近访问",

                "网页操作模式（TV / 光标 / 翻页）", desktop ? "切换为移动版网页" : "切换为桌面版网页",

                "网页缩放 / 文字大小", "FlClash · 订阅与 VPN", "隐私、备份与兼容性", fullScreenPage || castMode ? "退出全屏浏览" : "全屏浏览", "电脑投屏",

                customVideo != null ? "退出视频全屏并向下翻页" : "向下翻页（越过播放器）", "向上翻页",

                "标签页管理", "在网页中查找", "下载管理", "搜索引擎", "Google 账号与收藏同步", "打开 FlClash",

                "添加当前页到首页快捷入口", "四窗口浏览（2 × 2）", "外观与布局",

                phoneRemoteServer == null ? "手机遥控（本地网络）" : "手机遥控设置（已开启）"};

    }



    private void browserActionGroup(String title, int[] actions) {

        String[] all = browserActions(), options = new String[actions.length];

        for (int i = 0; i < actions.length; i++) options[i] = all[actions[i]];

        new TvDialogBuilder().setTitle("浏览工具 · " + title)

                .setItems(options, (d, i) -> runBrowserAction(actions[i]))

                .setNegativeButton("返回分组", (d, which) -> controls()).show();

    }



    private void runBrowserAction(int i) {

                    if (web == null && i >= 1 && i <= 3) return;

                    switch (i) {

                        case 0: addressDialog(); break;

                        case 1: if (web.canGoBack()) revealPageAndRun(() -> web.goBack()); else showHome(); break;

                        case 2: if (web.canGoForward() && proxyReady) revealPageAndRun(() -> web.goForward()); break;

                        case 3: if (proxyReady) revealPageAndRun(() -> web.reload()); break;

                        case 4: showHome(); break;

                        case 5: if (!homeVisible && web != null && UrlUtils.isHttpUrl(web.getUrl())) { toast(store.add("bookmarks", currentTitle, web.getUrl()) ? "已加入收藏" : "无法保存；已有数据保留，请检查备份 / 数据版本"); } else toast("先打开一个网页"); break;

                        case 6: entriesDialog("bookmarks"); break;

                        case 7: entriesDialog("history"); break;

                        case 8: navigationDialog(); break;

                        case 9: desktop = !desktop; prefs.edit().putBoolean("desktop", desktop).apply(); setDesktopUa(); if (web != null && proxyReady && !homeVisible) revealPageAndRun(() -> web.reload()); break;

                        case 10: zoomDialog(); break;

                        case 11: proxyDialog(); break;

                        case 12: settingsDialog(); break;

                        case 13:

                            if (castMode) { castMode = false; if (web != null) web.setNavigationMode(savedNavigationMode()); }

                            else { fullScreenPage = !fullScreenPage; prefs.edit().putBoolean("fullscreen_page", fullScreenPage).apply(); }

                            setPageChrome(); toast("长按确认键 / 菜单键可随时打开工具"); break;

                        case 14: castingDialog(); break;

                        case 15: remotePage(1); break;

                        case 16: remotePage(-1); break;

                        case 17: tabsDialog(); break;

                        case 18: findDialog(); break;

                        case 19: downloadsDialog(); break;

                        case 20: searchEngineDialog(); break;

                        case 21: startActivity(new Intent(this, GoogleSyncActivity.class)); break;

                        case 22: launchProxy(); break;

                        case 23: addCurrentShortcut(); break;

                        case 24:

                            launchMultiWindow();

                            break;

                        case 25: appearanceDialog(); break;

                        case 26: phoneRemoteDialog(); break;

                    }

    }



    private void phoneRemoteDialog() {

        if (phoneRemoteServer == null) {

            try {

                phoneRemoteServer = new PhoneRemoteServer(this, (action, value) -> {

                    // The first paired command closes this setup dialog, then routes

                    // to the TV page or the native dialog that now has focus.

                    if (phoneRemoteDialog != null && phoneRemoteDialog.isShowing()) phoneRemoteDialog.dismiss();

                    return PhoneRemoteBridge.dispatch(action, value);

                });

                phoneRemoteServer.start();

            } catch (Exception error) {

                if (phoneRemoteServer != null) phoneRemoteServer.close();

                phoneRemoteServer = null;

                toast("手机遥控无法启动；请确认投影仪已连接 Wi-Fi");

                return;

            }

        }

        String address = phoneRemoteServer.getAddress();

        String code = phoneRemoteServer.getCode();

        String message = "手机和投影仪连接同一 Wi-Fi 后，用手机浏览器打开：\n\n" + address

                + (code == null ? "\n\n本次会话已完成配对。" : "\n\n一次性配对码：\n" + code)

                + "\n\n手机首次发送按键后，投影仪会自动退出此提示并开始遥控当前窗口。关闭应用会结束遥控会话。";

        phoneRemoteDialog = new TvDialogBuilder().setTitle("手机遥控")

                .setMessage(message)

                .setPositiveButton("停止手机遥控", (dialog, which) -> {

                    phoneRemoteServer.close(); phoneRemoteServer = null; phoneRemoteDialog = null;

                    toast("手机遥控已停止");

                })

                .setNegativeButton("保持开启", (dialog, which) -> phoneRemoteDialog = null)

                .create();

        phoneRemoteDialog.setOnCancelListener(dialog -> phoneRemoteDialog = null);

        showTvDialog(phoneRemoteDialog);

    }



    private final class TvDialogBuilder extends AlertDialog.Builder {

        TvDialogBuilder() { super(MainActivity.this); }

        @Override public AlertDialog show() {

            AlertDialog dialog = create();

            showTvDialog(dialog);

            return dialog;

        }

    }



    private void showTvDialog(AlertDialog dialog) {

        if (web != null) web.stopInput();

        // Let the dialog attach before transferring focus from the old WebView.

        // Android 9 / WebView 66 can otherwise miss the first focus notification.

        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);

        dialog.getWindow().getDecorView().setSystemUiVisibility(

                View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION

                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);

        dialog.show();

        PhoneRemoteBridge.dialog(this, dialog);

        dialog.getWindow().getDecorView().post(() -> {

            if (dialog.isShowing()) dialog.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);

        });

    }



    private void remotePage(int direction) {

        explicitNavigationResetPage = null;
        cancelTabScrollRestore();

        if (customVideo != null) closeVideo();

        if (popups != null && popups.active()) { popups.scrollPage(direction); return; }

        if (web != null && !homeVisible) {

            web.requestFocus();

            final RemoteWebView page = web;
            final int generation = page.pageGeneration();
            page.postDelayed(() -> {
                if (!destroyed && web == page && !homeVisible && page.pageGeneration() == generation)
                    page.scrollPage(direction);
            }, 120L);

        }

    }



    private void revealPageAndRun(Runnable action) {

        if (web == null || !proxyReady) { toast("网络配置未就绪"); return; }

        explicitNavigationResetPage = null;
        cancelTabScrollRestore();

        homeVisible = false; if (home != null) home.setVisibility(View.GONE);

        setPageChrome();

        web.setVisibility(View.VISIBLE); web.requestFocus(); action.run(); updateStatus();

    }



    private String savedNavigationMode() {

        String mode = prefs.getString("navigation_mode", RemoteWebView.MODE_CURSOR);

        return RemoteWebView.MODE_CURSOR.equals(mode) ? RemoteWebView.MODE_CURSOR

                : RemoteWebView.MODE_SCROLL.equals(mode) ? RemoteWebView.MODE_SCROLL : RemoteWebView.MODE_TV;

    }



    private String navigationLabel() {

        String mode = web == null ? savedNavigationMode() : web.getNavigationMode();

        return RemoteWebView.MODE_TV.equals(mode) ? "TV 焦点 · 兼容模式"

                : RemoteWebView.MODE_CURSOR.equals(mode) ? "光标模式 · 持续按住边缘方向滚动" : "翻页模式";

    }



    private void navigationDialog() {

        String[] modes = {RemoteWebView.MODE_TV, RemoteWebView.MODE_CURSOR, RemoteWebView.MODE_SCROLL};

        String[] titles = {"TV 焦点（兼容）：部分网页控件需改用光标", "光标模式（推荐）：短按微调，长按加速，边缘滚动", "翻页模式：方向键滚动页面"};

        String current = savedNavigationMode(); int checked = 0;

        for (int i = 0; i < modes.length; i++) if (modes[i].equals(current)) checked = i;

        new TvDialogBuilder().setTitle("网页操作模式")

                .setSingleChoiceItems(titles, checked, (dialog, which) -> {

                    prefs.edit().putString("navigation_mode", modes[which])

                            .putBoolean("cursor_mode", which == 1).apply();

                    castMode = false; setPageChrome();

                    if (web != null) web.setNavigationMode(modes[which]);

                    updateStatus(); dialog.dismiss(); toast(titles[which]);

                }).setNegativeButton("返回", null).show();

    }



    private void entriesDialog(String key) {

        List<BrowserStore.Entry> entries = store.entries(key);

        if (entries.isEmpty()) { message("bookmarks".equals(key) ? "我的收藏" : "最近访问", "还没有记录。打开网页后，可通过菜单收藏。"); return; }

        String[] titles = new String[entries.size()];

        for (int i = 0; i < entries.size(); i++) titles[i] = entries.get(i).title + "\n" + UrlUtils.displayHost(entries.get(i).url);

        new TvDialogBuilder().setTitle("bookmarks".equals(key) ? "我的收藏" : "最近访问")

                .setItems(titles, (d, i) -> {

                    BrowserStore.Entry e = entries.get(i);

                    new TvDialogBuilder().setTitle(e.title).setMessage(e.url)

                            .setPositiveButton("打开", (di, n) -> open(e.url))

                            .setNeutralButton("删除", (di, n) -> toast(store.remove(key, e.url) ? "已删除" : "删除未完成，原始数据已保留"))

                            .setNegativeButton("取消", null).show();

                }).setNegativeButton("关闭", null).show();

    }



    private void zoomDialog() {

        String[] options = {"页面放大 +", "页面缩小 −", "文字 100%", "文字 110%（默认）", "文字 125%", "文字 150%"};

        new TvDialogBuilder().setTitle("缩放 / 文字大小").setItems(options, (d, i) -> {

            if (web == null) return;

            if (i == 0) web.zoomIn(); else if (i == 1) web.zoomOut();

            else { int size = new int[]{100, 110, 125, 150}[i - 2]; web.getSettings().setTextZoom(size); prefs.edit().putInt("text_zoom", size).apply(); }

        }).show();

    }



    private boolean proxySupported() {

        try { return WebViewFeature.isFeatureSupported(WebViewFeature.PROXY_OVERRIDE); }

        catch (RuntimeException | LinkageError e) { return false; }

    }



    private String proxyPanelStatus() {
        return systemVpnStatus() + (prefs.getBoolean("proxy_enabled", false)
                ? "\n本浏览器的应用代理已启用，设置在下方高级选项中。" : "")
                + "\nFlClash 安装不代表订阅已导入或代理已连接。";
    }

    private void proxyDialog() {

        LinearLayout form = new LinearLayout(this); form.setOrientation(LinearLayout.VERTICAL);

        form.setPadding(dp(24), dp(6), dp(24), dp(12));

        proxyStatus = label(proxyPanelStatus(), 15, WHITE);

        form.addView(proxyStatus);

        form.addView(button("打开 FlClash · 管理订阅 / 连接 VPN", v -> launchProxy()));

        TextView guidance = label("在 FlClash 内导入、选择、更新和删除订阅，再连接 VPN。浏览器跟随系统网络，无需电脑常开。", 14, MUTED);
        guidance.setPadding(0, dp(8), 0, dp(12)); form.addView(guidance);

        LinearLayout compatibility = new LinearLayout(this); compatibility.setOrientation(LinearLayout.VERTICAL);
        boolean wasEnabled = prefs.getBoolean("proxy_enabled", false);
        Button more = button(wasEnabled ? "收起高级设置（应用代理已启用）" : "高级设置 · 应用代理 / 旧版配置", null);
        form.addView(more);
        form.addView(compatibility); compatibility.setVisibility(wasEnabled ? View.VISIBLE : View.GONE);
        more.setOnClickListener(v -> {
            boolean expand = compatibility.getVisibility() != View.VISIBLE;
            compatibility.setVisibility(expand ? View.VISIBLE : View.GONE);
            more.setText(expand ? "收起高级设置" : "高级设置 · 应用代理 / 旧版配置");
        });

        TextView explanation = label("\u63a8\u8350\u6a21\u5f0f\uff1a\u8ba9 FlClash \u8d1f\u8d23\u7cfb\u7edf VPN\uff0c\u6d4f\u89c8\u5668\u81ea\u52a8\u8ddf\u968f\uff1b\u8fd9\u91cc\u4e0d\u5d4c\u5165\u3001\u4e0d\u4fee\u6539 FlClash \u5185\u6838\u3002\n\u4e0b\u65b9\u201c\u9ad8\u7ea7\u5e94\u7528\u4ee3\u7406\u201d\u53ea\u5728\u4f60\u660e\u786e\u9700\u8981\u672c\u6d4f\u89c8\u5668\u5355\u72ec\u8d70 HTTP / SOCKS \u7aef\u53e3\u65f6\u4f7f\u7528\u3002", 14, MUTED);

        compatibility.addView(explanation);

        CheckBox enabled = new CheckBox(this); enabled.setText("\u9ad8\u7ea7\uff1a\u542f\u7528\u672c\u6d4f\u89c8\u5668\u7684\u5e94\u7528\u4ee3\u7406"); enabled.setTextSize(16);

        enabled.setChecked(wasEnabled); compatibility.addView(enabled);

        enabled.setEnabled(proxySupported() || enabled.isChecked());

        LinearLayout advanced = new LinearLayout(this); advanced.setOrientation(LinearLayout.VERTICAL);

        android.widget.Spinner scheme = new android.widget.Spinner(this);

        scheme.setAdapter(new android.widget.ArrayAdapter<String>(this, android.R.layout.simple_spinner_dropdown_item, new String[]{"HTTP / 混合端口", "SOCKS5"}));

        scheme.setSelection("socks".equals(prefs.getString("proxy_scheme", "http")) ? 1 : 0); advanced.addView(scheme);

        EditText host = input("代理主机，如 127.0.0.1 / 路由器 IP", prefs.getString("proxy_host", "127.0.0.1")); host.setSingleLine(true); advanced.addView(host);

        EditText port = input("端口，以客户端实际设置为准", prefs.getString("proxy_port", "7890")); port.setInputType(InputType.TYPE_CLASS_NUMBER); port.setSingleLine(true); advanced.addView(port);

        TextView warning = label("\u5e94\u7528\u4ee3\u7406\u670d\u52a1\u8981\u5148\u542f\u52a8\uff1b\u672a\u5f00\u542f\u65f6\u7f51\u9875\u4f1a\u5931\u8d25\uff0c\u4e0d\u4f1a\u81ea\u52a8\u6539\u4e3a\u76f4\u8fde\u3002\u5b83\u4e0d\u7b49\u4e8e\u5168\u673a VPN\u3002", 12, MUTED); warning.setPadding(0, dp(8), 0, dp(8)); advanced.addView(warning);

        compatibility.addView(advanced); advanced.setVisibility(enabled.isChecked() ? View.VISIBLE : View.GONE);

        TextView legacy = label("旧版 TV 管理器仅保留本地订阅副本；这里的更新或删除不会同步到 FlClash。日常请使用上方 FlClash。", 12, MUTED);
        legacy.setPadding(0, dp(12), 0, dp(4)); compatibility.addView(legacy);
        compatibility.addView(button("兼容旧版 · 查看本地订阅副本", v -> launchTvProxy()));

        ScrollView sc = new ScrollView(this); sc.addView(form);

        AlertDialog dialog = new TvDialogBuilder().setTitle("FlClash · 订阅与 VPN")

                .setView(sc).setPositiveButton("保存并应用", null)

                .setNeutralButton("检测应用代理端口", null).setNegativeButton("返回", null).create();

        dialog.setOnDismissListener(d -> proxyStatus = null);

        dialog.setOnShowListener(d -> {

            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setVisibility(enabled.isChecked() ? View.VISIBLE : View.GONE);
            enabled.setOnCheckedChangeListener((view, checked) -> {
                advanced.setVisibility(checked ? View.VISIBLE : View.GONE);
                dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setVisibility(checked ? View.VISIBLE : View.GONE);
            });

            dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {

                String h = host.getText().toString().trim(), p = port.getText().toString().trim();

                if (enabled.isChecked() && (!validProxyHost(h) || !validPort(p))) { toast("主机请填域名 / IP；端口为 1–65535"); return; }

                if (enabled.isChecked() && !proxySupported()) { message("当前内核不支持应用代理", "请取消勾选，并在 FlClash 开启系统 VPN；或升级官方固件 / WebView 后重试。此次没有更改设置。"); return; }

                prefs.edit().putBoolean("proxy_enabled", enabled.isChecked()).putString("proxy_host", h)

                        .putString("proxy_port", p).putString("proxy_scheme", scheme.getSelectedItemPosition() == 0 ? "http" : "socks").apply();

                dialog.dismiss(); applyProxy();

            });

            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(v -> {

                String h = host.getText().toString().trim(), p = port.getText().toString().trim();

                if (!validProxyHost(h) || !validPort(p)) { toast("请先填写有效代理地址"); return; }

                testProxy(h, Integer.parseInt(p));

            });

        });

        showTvDialog(dialog);

    }



    private static boolean validProxyHost(String h) {

        // Bracketed IPv6 or an ordinary DNS/IPv4 host, never credentials or a URL.

        if (h == null || h.length() > 253 || h.isEmpty()) return false;

        if (h.startsWith("[") && h.endsWith("]")) return h.substring(1, h.length()-1).matches("[0-9a-fA-F:]+") && h.contains(":");

        return h.matches("[a-zA-Z0-9][a-zA-Z0-9.\\-]*");

    }

    private static boolean validPort(String p) { try { int n = Integer.parseInt(p); return n > 0 && n <= 65535; } catch (Exception e) { return false; } }



    private void applyProxy() {

        final int generation = ++proxyGeneration;

        proxyReady = false; proxyBusy = true;

        if (popups != null) popups.closeAll();

        if (tabs != null) for (BrowserTabs.Tab tab : tabs.items) tab.state = null;

        HttpURLConnection transfer = activeDownload;

        if (transfer != null) transfer.disconnect();

        if (web != null) {

            web.stopLoading(); web.stopInput(); web.getSettings().setBlockNetworkLoads(true);

            // Destroy old page contexts, including existing WebSockets, on a network switch.

            // Merely stopping a navigation does not close those connections.

            if (web.getUrl() != null) {

                if (!homeVisible && pendingUrl == null && UrlUtils.isHttpUrl(web.getUrl())) {

                    pendingUrl = web.getUrl(); pendingCastMode = castMode;

                }

                closeVideo();

                if (uploadCallback != null) { uploadCallback.onReceiveValue(null); uploadCallback = null; }

                pageArea.removeView(web); web.destroy(); web = null;

                try { createWebView(); web.setVisibility(homeVisible ? View.GONE : View.VISIBLE); }

                catch (RuntimeException | LinkageError e) { proxyBusy = false; updateStatus(); showNoWebView(e); return; }

            }

        }

        updateStatus();

        // A single-worker barrier ensures an old transfer has exited before a new

        // network mode is reported ready. No network or disk wait blocks the UI.

        io.execute(() -> runOnUiThread(() -> {

            if (!destroyed && generation == proxyGeneration) completeProxySwitch(generation);

        }));

    }



    private void completeProxySwitch(final int generation) {

        boolean enabled = prefs.getBoolean("proxy_enabled", false);

        Runnable done = () -> {

            if (destroyed || generation != proxyGeneration) return;

            proxyReady = true; proxyBusy = false;

            if (web != null) web.getSettings().setBlockNetworkLoads(false);

            updateStatus();

            if (pendingUrl != null) open(pendingUrl, pendingCastMode);

            else if (!homeVisible && web != null && UrlUtils.isHttpUrl(web.getUrl())) { cancelTabScrollRestore(); web.reload(); }

        };

        if (!proxySupported()) {

            if (enabled) { proxyBusy = false; updateStatus(); message("应用代理无法启用", "当前系统 WebView 不支持应用代理。网页访问保持阻止状态。请进入代理设置，切换系统网络并在 FlClash 启动 VPN，或更新内核。"); }

            else done.run();

            return;

        }

        try {

            Executor ui = command -> runOnUiThread(command);

            if (enabled) {

                String host = prefs.getString("proxy_host", "127.0.0.1"), port = prefs.getString("proxy_port", "7890");

                if (!validProxyHost(host) || !validPort(port)) throw new IllegalArgumentException("无效代理配置");

                String rule = prefs.getString("proxy_scheme", "http") + "://" + host + ":" + port;

                ProxyConfig config = new ProxyConfig.Builder().addProxyRule(rule).build();

                ProxyController.getInstance().setProxyOverride(config, ui, done);

            } else ProxyController.getInstance().clearProxyOverride(ui, done);

        } catch (RuntimeException | LinkageError e) {

            proxyBusy = false; updateStatus(); message("网络配置失败", "网页访问已阻止。请检查系统内核与代理设置。\n" + e.getClass().getSimpleName());

        }

    }



    private void testProxy(String host, int port) {

        toast("正在检测 TCP 端口…");

        io.execute(() -> {

            String result;

            String raw = host.startsWith("[") ? host.substring(1, host.length()-1) : host;

            try (java.net.Socket socket = new java.net.Socket()) {

                socket.connect(new InetSocketAddress(raw, port), 4000);

                result = "端口可连接。此检查不代表代理协议、节点或外网已经可用，请再打开网页验证。";

            } catch (Exception e) { result = "无法连接代理端口。请检查主机、端口和代理服务是否启动。"; }

            final String text = result; runOnUiThread(() -> { if (!destroyed) message("连接检测", text); });

        });

    }



    private void launchProxy() {

        Intent launch = getPackageManager().getLeanbackLaunchIntentForPackage("com.follow.clash");

        if (launch == null) launch = getPackageManager().getLaunchIntentForPackage("com.follow.clash");

        if (launch != null) { try { startActivity(launch); } catch (RuntimeException e) { toast("无法启动，请从投影仪应用列表打开 FlClash"); } }

        else message("请先安装 FlClash", "配套安装包位于交付目录 dist/proxy。按设备 CPU 与 Android 版本选择安装包，导入你自己的订阅并启动。\n\n如果该客户端不支持当前固件，可使用路由器代理或其他兼容的 Android VPN 客户端；浏览器无需更换。");

    }



    private void castingDialog() {

        if (web != null) web.stopInput();

        String[] items = {"Windows 无线镜像（Miracast）", "Mac / 手机投屏（系统接收端）", "有线网卡电脑投屏（仅画面）", "电脑连接说明"};

        new TvDialogBuilder().setTitle("电脑投屏到大屏")

                .setItems(items, (dialog, which) -> {

                    if (which == 0) {

                        new TvDialogBuilder().setTitle("开启 Windows 无线接收")

                                .setMessage("需要电脑的无线网卡、显卡和驱动支持 Miracast。\n\n开启后，在电脑按 Win + K，选择投影仪。此模式可能暂时断开投影仪原有 Wi-Fi 和手机控制连接；退出接收界面后再恢复网络。\n\n只有有线网卡的台式机可能无法使用此方式，可用 HDMI 连接。")

                                .setPositiveButton("开启接收", (d, w) -> launchCastReceiver(true))

                                .setNegativeButton("返回", null).show();

                    } else if (which == 1) {

                        new TvDialogBuilder().setTitle("系统投屏接收端")

                                .setMessage("电脑或手机与投影仪连接同一局域网。\n\nMac 在控制中心选择“屏幕镜像”；其他设备按系统接收端的提示连接。接收端的“电脑镜像”页面也提供连接说明。\n\n投屏由投影仪自带服务接收，正常使用不需要 ADB 或额外电脑中转。")

                                .setPositiveButton("打开接收端", (d, w) -> launchCastReceiver(false))

                                .setNegativeButton("返回", null).show();

                    } else if (which == 2) {

                        message("局域网电脑画面投屏", "适合没有无线网卡的 Windows 电脑，电脑和投影仪需在同一局域网。\n\n在电脑双击项目中的 dist/tools/Start-PC-Cast.cmd，填写本投影仪 IP，点击“开始分享主屏幕”。发送端会尝试通过已有 ADB 打开接收页；也可手动输入发送端显示的地址。\n\n此兼容方式约 6 帧/秒、最高 720p，只传画面，不传声音。投屏结束请点击电脑的“停止分享”或关闭窗口，不需要另一台电脑中转。\n\n发送端需要 Windows、Python 3.10+ 和 Pillow 10.4+；不会自动安装依赖。");

                    } else {

                        message("电脑连接说明", "Windows：无线网卡、显卡及驱动需支持 Miracast，电脑按 Win + K 连接。只有有线网卡不代表支持无线镜像。\n\nMac：与投影仪同一局域网，在控制中心使用“屏幕镜像”，按接收端提示选择设备。\n\n无法无线连接时可用 HDMI。连接能力、声音及受保护视频以系统接收端和发送设备为准。浏览器入口不会新增 Chromecast 接收协议。\n\n退出投屏请按遥控器返回键。此功能不是把投影仪画面反向传到电脑。");

                    }

                }).setNegativeButton("关闭", null).show();

    }



    private void launchCastReceiver(boolean miracast) {

        final String receiver = "com.xgimi.wirelessscreen";

        Intent intent;

        if (miracast) intent = new Intent("com.xgimi.NEWMIRACAST").setPackage(receiver);

        else {

            intent = getPackageManager().getLeanbackLaunchIntentForPackage(receiver);

            if (intent == null) intent = getPackageManager().getLaunchIntentForPackage(receiver);

        }

        if (intent == null) {

            message("未找到系统投屏接收端", "请从投影仪应用列表打开“无线投屏 / 极米投屏”。本浏览器使用设备自带接收能力；没有接收服务时无法直接接收电脑屏幕。");

            return;

        }

        try { startActivity(intent); }

        catch (ActivityNotFoundException | SecurityException e) {

            message("无法打开投屏接收端", "当前固件没有开放此接收入口，请从投影仪应用列表打开“无线投屏 / 极米投屏”，再选择“电脑镜像”。");

        }

    }



    private String networkLabel() {

        if (proxyBusy) return "正在切换网络 · 已暂停访问";

        if (!proxyReady) return "网络未就绪 · 已阻止网页访问";

        return prefs.getBoolean("proxy_enabled", false) ? "应用代理 · " + prefs.getString("proxy_host", "") + ":" + prefs.getString("proxy_port", "") : systemVpnStatus();

    }

    private String systemVpnStatus() {

        try {

            ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);

            if (cm == null) return "系统网络 · 无法读取 VPN 状态";

            if (Build.VERSION.SDK_INT >= 23) {

                NetworkCapabilities caps = cm.getNetworkCapabilities(cm.getActiveNetwork());

                if (caps == null) return "系统网络 · 当前无网络连接";

                return caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)

                        ? "本浏览器已连接 VPN · 节点与外网仍需验证" : "系统网络 · 本浏览器未连接 VPN";

            }

            return "系统网络 · 请在 FlClash 核对 VPN 状态";

        } catch (RuntimeException e) { return "系统网络 · 无法读取 VPN 状态"; }

    }
    private boolean systemVpnActive() {
        try {
            ConnectivityManager cm = (ConnectivityManager) getSystemService(CONNECTIVITY_SERVICE);
            if (cm == null || Build.VERSION.SDK_INT < 23) return false;
            NetworkCapabilities caps = cm.getNetworkCapabilities(cm.getActiveNetwork());
            return caps != null && caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
        } catch (RuntimeException e) { return false; }
    }

    private void updateStatus() {

        if (status == null) return;

        status.setText(networkLabel() + "  ·  " + navigationLabel());

        if (backButton != null) backButton.setAlpha(!homeVisible && web != null && web.canGoBack() ? 1f : .55f);

        if (forwardButton != null) { boolean available = !homeVisible && web != null && web.canGoForward(); forwardButton.setEnabled(available); forwardButton.setAlpha(available ? 1f : .4f); }

    }

    private void setPageChrome() {

        boolean show = (popups == null || !popups.active()) && (homeVisible || (!fullScreenPage && !castMode));

        if (toolbar != null) toolbar.setVisibility(show ? View.VISIBLE : View.GONE);

        if (status != null) status.setVisibility(show ? View.VISIBLE : View.GONE);

    }



    private void setDesktopUa() {

        if (web == null) return;

        // Keep the actual Chromium version; avoid pinning an obsolete Chrome UA.

        String ua = desktop ? defaultUa.replaceAll("\\(Linux; Android[^)]*\\)", "(X11; Linux x86_64)").replace("; wv", "").replace(" Mobile", "") : defaultUa;

        web.getSettings().setUserAgentString(ua + " LanternTV/" + versionName);

    }



    private void settingsDialog() {

        String[] items = {"内核、系统与兼容性", "遥控器使用说明", "打开 FlClash", "导出收藏备份", "导入收藏备份",

                prefs.getBoolean("third_party_cookies", false) ? "关闭第三方 Cookie" : "允许第三方 Cookie（部分登录需要）", "清空浏览记录", "清除 Cookie 和网页缓存", "打开系统设置"};

        new TvDialogBuilder().setTitle("设置与维护").setItems(items, (d, i) -> {

            switch (i) {

                case 0: compatibility(); break;

                case 1: help(); break;

                case 2: launchProxy(); break;

                case 3: chooseBackup(true); break;

                case 4: chooseBackup(false); break;

                case 5: boolean value = !prefs.getBoolean("third_party_cookies", false); prefs.edit().putBoolean("third_party_cookies", value).apply(); if (web != null) CookieManager.getInstance().setAcceptThirdPartyCookies(web, value); toast("已更新 Cookie 设置"); break;

                case 6: new TvDialogBuilder().setMessage("清空本机浏览记录？收藏将保留。").setPositiveButton("清空", (x, y) -> { prefs.edit().remove("history").apply(); if (web != null) web.clearHistory(); toast("已清空"); }).setNegativeButton("取消", null).show(); break;

                case 7: new TvDialogBuilder().setMessage("清除 Cookie、网站存储和缓存？这会退出网站登录。").setPositiveButton("清除", (x, y) -> clearWebData()).setNegativeButton("取消", null).show(); break;

                case 8: try { startActivity(new Intent(Settings.ACTION_SETTINGS)); } catch (ActivityNotFoundException e) { toast("请使用遥控器打开系统设置"); } break;

            }

        }).show();

    }



    private void compatibility() {

        String kernel = "无法读取（旧系统以 UA 为准）";

        if (Build.VERSION.SDK_INT >= 26) {

            try { PackageInfo p = WebView.getCurrentWebViewPackage(); if (p != null) kernel = p.packageName + " " + p.versionName; } catch (RuntimeException ignored) { }

        }

        String abis = TextUtils.join(", ", Build.SUPPORTED_ABIS);

        message("灯塔浏览器 " + versionName + " · 兼容性",

                "设备：" + Build.MANUFACTURER + " " + Build.MODEL + "\nAndroid " + Build.VERSION.RELEASE + " / API " + Build.VERSION.SDK_INT +

                "\nCPU：" + abis + "\nWebView：" + kernel + "\n应用代理：" + (proxySupported() ? "内核支持" : "不支持，使用系统 VPN") +

                "\n\n本浏览器采用系统 Chromium WebView，不捆绑桌面 Chrome。内核更新由官方固件 / 系统 WebView 提供，不安装来源不明的内核 APK。\n\n浏览器最低 Android 5.0；实际网页、DRM 视频和第三方 VPN 的要求各不相同。未来固件仍需回归测试，不保证所有网站和升级版本兼容。\n\n" + (web == null ? "" : "UA：" + web.getSettings().getUserAgentString()));

    }



    private void help() {

        message("遥控器操作", "主页：方向键选择，确认打开。\nTV 焦点（兼容）：方向键选择可识别网页控件，绿色框表示当前位置；确认键点击或编辑，没有可选控件时继续滚动。\n长按确认键 / 菜单键：打开浏览工具，可切换 TV、光标、翻页模式。\n光标模式（推荐）：短按方向键微调 2 像素，长按加速移动，确认键点击；到达屏幕边缘后继续按住方向键可滚动。\n翻页模式：方向键直接滚动页面。\nPage / 频道上下键：直接向上、向下翻页；菜单也提供“向下翻页（越过播放器）”。\n视频全屏：返回键退出；长按下键可退出全屏并向下翻页。\n返回键：退出投屏 / 全屏视频 → 网页后退 → 主页。\n输入框：确认后使用系统输入法，也支持 USB / 蓝牙键盘鼠标。\n\n跨域框架、画布和复杂自定义控件可能需要光标模式。\n\n代理：先在 FlClash 导入订阅并启动系统 VPN；浏览器保持“系统网络”，并查看“本浏览器已连接 VPN”的状态。安装 FlClash 不代表已经连通，仍需打开网页验证。\n\n导入、导出、上传、下载需要系统提供文件选择器。");

    }



    private void chooseBackup(boolean export) {

        Intent intent = new Intent(export ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);

        intent.addCategory(Intent.CATEGORY_OPENABLE).setType(export ? "application/json" : "*/*");

        if (export) intent.putExtra(Intent.EXTRA_TITLE, "lantern-bookmarks-v1.json");

        try { startActivityForResult(intent, export ? EXPORT : IMPORT); }

        catch (ActivityNotFoundException e) { message("缺少文件选择器", "此固件未提供 Android 文档选择器。请安装支持 SAF 的文件管理器，或使用支持该功能的固件。"); }

    }

    private void clearWebData() {

        try {

            CookieManager.getInstance().removeAllCookies(null); CookieManager.getInstance().flush();

            android.webkit.WebStorage.getInstance().deleteAllData();

            if (web != null) web.clearCache(true); toast("已清除");

        } catch (RuntimeException | LinkageError e) { message("内核不可用", "当前无法清除网站数据。请恢复受支持的系统 WebView 后重试。"); }

    }



    @Override protected void onActivityResult(int request, int result, Intent data) {

        super.onActivityResult(request, result, data);

        if (request == UPLOAD) {

            if (uploadCallback == null) return;

            Uri[] uris = null;

            if (result == RESULT_OK && data != null) {

                if (data.getClipData() != null) {

                    uris = new Uri[data.getClipData().getItemCount()];

                    for (int i = 0; i < uris.length; i++) uris[i] = data.getClipData().getItemAt(i).getUri();

                } else if (data.getData() != null) uris = new Uri[]{data.getData()};

            }

            uploadCallback.onReceiveValue(uris); uploadCallback = null; return;

        }

        if (result != RESULT_OK || data == null || data.getData() == null) return;

        final Uri uri = data.getData();

        if (request == DOWNLOAD) { beginDownload(uri); return; }

        if (request != EXPORT && request != IMPORT) return;

        io.execute(() -> {

            String message;

            try {

                if (request == EXPORT) {

                    byte[] bytes = store.exportBookmarks().getBytes("UTF-8");

                    try (OutputStream out = getContentResolver().openOutputStream(uri, "wt")) { if (out == null) throw new Exception(); out.write(bytes); }

                    message = "收藏已导出；不包含 Cookie、密码和代理订阅";

                } else {

                    ByteArrayOutputStream bytes = new ByteArrayOutputStream();

                    try (InputStream in = getContentResolver().openInputStream(uri)) {

                        if (in == null) throw new Exception(); byte[] buffer = new byte[8192]; int n;

                        while ((n = in.read(buffer)) != -1) { bytes.write(buffer, 0, n); if (bytes.size() > 1048576) throw new Exception("备份超过 1 MB"); }

                    }

                    int count = store.importBookmarks(bytes.toString("UTF-8")); message = "已合并 " + count + " 项收藏";

                }

            } catch (Exception e) { message = (e instanceof IllegalArgumentException || e instanceof IllegalStateException) ? "操作失败：" + e.getMessage() : "操作失败：请检查文件、权限及备份版本"; }

            final String m = message; runOnUiThread(() -> { if (!destroyed) toast(m); });

        });

    }



    private void beginDownload(Uri destination) {

        if (activeDownloadId != null) { toast("已有下载进行中"); return; }

        final String url = downloadUrl;

        final int generation = pendingDownloadGeneration;

        if (!proxyReady || generation != proxyGeneration || !UrlUtils.isHttpUrl(url)) { toast("网络配置已变更，已取消下载；请删除空文件后重试"); return; }

        final boolean useProxy = prefs.getBoolean("proxy_enabled", false);

        final String scheme = prefs.getString("proxy_scheme", "http"), host = prefs.getString("proxy_host", "127.0.0.1");

        final int port = useProxy ? Integer.parseInt(prefs.getString("proxy_port", "7890")) : 7890;

        final String ua = web == null ? defaultUa : web.getSettings().getUserAgentString();

        final String cookie = CookieManager.getInstance().getCookie(url);

        final String recordId = java.util.UUID.randomUUID().toString();

        activeDownloadId = recordId; downloadCancelled = false;

        final String fileName = downloadName;

        try { getContentResolver().takePersistableUriPermission(destination, Intent.FLAG_GRANT_READ_URI_PERMISSION | Intent.FLAG_GRANT_WRITE_URI_PERMISSION); } catch (RuntimeException ignored) { }

        downloadRecord(recordId, fileName, destination.toString(), "下载中", 0);

        toast("开始保存；完成前请保持浏览器在前台");

        io.execute(() -> {

            HttpURLConnection conn = null; String resultMessage; long received = 0; long reportAt = 0;

            try {

                String rawHost = host.startsWith("[") ? host.substring(1, host.length()-1) : host;

                Proxy proxy = useProxy ? new Proxy("socks".equals(scheme) ? Proxy.Type.SOCKS : Proxy.Type.HTTP, new InetSocketAddress(rawHost, port)) : Proxy.NO_PROXY;

                URL target = new URL(url); URL original = target;

                int statusCode = 0;

                for (int redirects = 0; redirects <= 8; redirects++) {

                    if (destroyed || downloadCancelled || generation != proxyGeneration || Thread.currentThread().isInterrupted()) throw new Exception("网络配置已变更或下载已取消");

                    conn = (HttpURLConnection) (useProxy ? target.openConnection(proxy) : target.openConnection());

                    activeDownload = conn;

                    if (destroyed || generation != proxyGeneration) throw new Exception("网络配置已变更");

                    conn.setConnectTimeout(15000); conn.setReadTimeout(30000); conn.setInstanceFollowRedirects(false);

                    conn.setRequestProperty("User-Agent", ua);

                    if (sameOrigin(original, target) && cookie != null) conn.setRequestProperty("Cookie", cookie);

                    if (destroyed || generation != proxyGeneration) throw new Exception("网络配置已变更");

                    statusCode = conn.getResponseCode();

                    if (statusCode == 301 || statusCode == 302 || statusCode == 303 || statusCode == 307 || statusCode == 308) {

                        String location = conn.getHeaderField("Location");

                        if (location == null) throw new Exception("无效重定向");

                        URL next = new URL(target, location);

                        if (!UrlUtils.isHttpUrl(next.toString()) || ("https".equalsIgnoreCase(target.getProtocol()) && !"https".equalsIgnoreCase(next.getProtocol()))) throw new Exception("已阻止不安全重定向");

                        conn.disconnect(); conn = null; target = next; continue;

                    }

                    break;

                }

                if (conn == null || statusCode < 200 || statusCode >= 300) throw new Exception("HTTP " + statusCode);

                try (InputStream in = conn.getInputStream(); OutputStream out = getContentResolver().openOutputStream(destination, "wt")) {

                    if (out == null) throw new Exception("无法写入文件");

                    byte[] buf = new byte[32768]; int n;

                    while ((n = in.read(buf)) != -1) {

                        if (destroyed || downloadCancelled || generation != proxyGeneration || Thread.currentThread().isInterrupted()) throw new Exception("下载取消");

                        out.write(buf, 0, n); received += n;

                        if (System.currentTimeMillis() - reportAt > 1000) { downloadRecord(recordId, fileName, destination.toString(), "下载中", received); reportAt = System.currentTimeMillis(); }

                    }

                }

                downloadRecord(recordId, fileName, destination.toString(), "已完成", received);

                resultMessage = "文件已保存到你选择的位置";

            } catch (Exception e) {

                downloadRecord(recordId, fileName, destination.toString(), downloadCancelled ? "已取消（部分文件保留）" : "失败（部分文件保留）", received);

                resultMessage = "下载未完成，可在下载管理查看；部分文件保留在所选位置";

            }

            finally { if (conn != null) conn.disconnect(); activeDownload = null; activeDownloadId = null; }

            final String m = resultMessage; runOnUiThread(() -> { if (!destroyed) message("下载结果", m); });

        });

    }

    private static boolean sameOrigin(URL a, URL b) {

        int ap = a.getPort() < 0 ? a.getDefaultPort() : a.getPort(), bp = b.getPort() < 0 ? b.getDefaultPort() : b.getPort();

        return a.getProtocol().equalsIgnoreCase(b.getProtocol()) && a.getHost().equalsIgnoreCase(b.getHost()) && ap == bp;

    }



    private void showNoWebView(Throwable e) {

        TextView text = label("系统网页内核不可用\n\n请在极米官方系统更新中检查固件，或由系统提供受支持的 WebView 后重试。\n\n" + e.getClass().getSimpleName(), 20, WHITE);

        text.setPadding(dp(40), dp(40), dp(40), dp(40)); pageArea.addView(text);

        status.setText("启动未完成 · 收藏与设置未清除");

    }

    private void closeVideo() {

        if (hidingVideo || customVideo == null) return;

        final View view = customVideo;
        final WebChromeClient.CustomViewCallback callback = videoCallback;
        customVideo = null; videoOwner = null; videoCallback = null;
        hidingVideo = true;
        try {
            root.removeView(view); column.setVisibility(View.VISIBLE);
        } finally {
            try { finishVideoCallback(callback); }
            finally { hidingVideo = false; }
        }

        if (!destroyed) {
            if (popups != null && popups.active()) popups.requestFocus();
            else if (web != null && !homeVisible) web.requestFocus();
            immersive();
        }

    }



    @Override public boolean dispatchKeyEvent(KeyEvent event) {

        int key = event.getKeyCode();

        boolean pageKey = key == KeyEvent.KEYCODE_PAGE_DOWN || key == KeyEvent.KEYCODE_PAGE_UP

                || key == KeyEvent.KEYCODE_CHANNEL_DOWN || key == KeyEvent.KEYCODE_CHANNEL_UP;

        if (customVideo != null && event.getAction() == KeyEvent.ACTION_DOWN

                && (pageKey || (key == KeyEvent.KEYCODE_DPAD_DOWN && event.getRepeatCount() > 0))) {

            leavingVideoWithPageKey = true;

            remotePage(key == KeyEvent.KEYCODE_PAGE_UP || key == KeyEvent.KEYCODE_CHANNEL_UP ? -1 : 1);

            return true;

        }

        if (leavingVideoWithPageKey && (pageKey || key == KeyEvent.KEYCODE_DPAD_DOWN)) {

            if (event.getAction() == KeyEvent.ACTION_UP) leavingVideoWithPageKey = false;

            return true;

        }

        if (key == KeyEvent.KEYCODE_MENU) {

            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) controls();

            return true;

        }

        return super.dispatchKeyEvent(event);

    }

    @Override protected void onNewIntent(Intent intent) {

        super.onNewIntent(intent); setIntent(intent);

        if (intent != null && intent.getData() != null && !store.isReadOnly()) {

            String url = intent.getDataString();

            if (UrlUtils.isHttpUrl(url)) open(url, intent.getBooleanExtra("lantern.cast", false));

        }

    }

    @Override public void onBackPressed() {

        if (customVideo != null) { closeVideo(); return; }

        if (popups != null && popups.back()) return;

        if (castMode) { showHome(); return; }

        if (!homeVisible && web != null && proxyReady && web.canGoBack()) { explicitNavigationResetPage = null; cancelTabScrollRestore(); web.goBack(); return; }

        if (!homeVisible) { showHome(); return; }

        new TvDialogBuilder().setTitle("退出灯塔浏览器？").setPositiveButton("退出", (d, w) -> finish()).setNegativeButton("继续使用", null).show();

    }

    @Override protected void onPause() {

        PhoneRemoteBridge.inactive(this);

        saveTab();

        if (popups != null) popups.pause();

        if (web != null) {

            web.stopInput(); web.onPause();

            try { CookieManager.getInstance().flush(); } catch (RuntimeException | LinkageError ignored) { }

        }

        super.onPause();

    }

    @Override protected void onResume() {

        super.onResume();
        restoreMultiWindowTab();
        PhoneRemoteBridge.active(this); if (web != null) web.onResume();

        if (popups != null) popups.resume();

        if (prefs != null && proxyReady) updateStatus();

        if (proxyStatus != null) proxyStatus.setText(proxyPanelStatus());

        immersive();

    }

    @Override protected void onDestroy() {

        if (destroyed) return;
        destroyed = true; multiWindowStashed = false; ++proxyGeneration;
        // Revoke every captured owner before external callbacks can reenter.
        final ValueCallback<Uri[]> callback = uploadCallback; uploadCallback = null;
        final RemoteWebView page = web; web = null;
        final WebPopupController closingPopups = popups; popups = null;
        final PhoneRemoteServer server = phoneRemoteServer; phoneRemoteServer = null;
        final HttpURLConnection transfer = activeDownload; activeDownload = null;
        try {
            try { io.shutdownNow(); } catch (RuntimeException | LinkageError ignored) { }
            try { if (server != null) server.close(); } catch (RuntimeException | LinkageError ignored) { }
            try { if (transfer != null) transfer.disconnect(); } catch (RuntimeException | LinkageError ignored) { }
            try { if (callback != null) callback.onReceiveValue(null); } catch (RuntimeException | LinkageError ignored) { }
            try { closeVideo(); } catch (RuntimeException | LinkageError ignored) { }
            try { if (closingPopups != null) closingPopups.closeAll(); } catch (RuntimeException | LinkageError ignored) { }
        } finally {
            try {
                try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }
            } finally { super.onDestroy(); }
        }

    }



    private void saveTab() {

        if (tabs == null || switchingTab || castMode || web == null) return;

        BrowserTabs.Tab tab = tabs.current();

        String url = web.getUrl();

        if (UrlUtils.isHttpUrl(url)) tab.url = url;

        if (!currentTitle.isEmpty()) tab.title = currentTitle;

        tab.home = homeVisible;
        if (web != tabScrollRestorePage || tab != tabScrollRestoreTab) {
            tab.x = web.getScrollX(); tab.y = web.getScrollY();
        }

        tabs.save(); refreshTabButton();

    }

    private void refreshTabButton() { if (tabButton != null && tabs != null) tabButton.setText("标签 " + tabs.items.size()); }

    private void stashTab() {

        explicitNavigationResetPage = null;

        saveTab();
        final RemoteWebView page = web;
        final BrowserTabs.Tab tab = page != null && !castMode && tabs != null ? tabs.current() : null;
        // Provider callbacks must no longer see this page as the current owner.
        web = null;
        cancelTabScrollRestore();

        try {
            try {
                closeVideo();
                if (popups != null) popups.closeAll();
                if (page != null && tab != null) { Bundle state = new Bundle(); page.saveState(state); tab.state = state; }
            } finally { disposeTabPage(page); }
        } finally {
            final ValueCallback<Uri[]> callback = uploadCallback; uploadCallback = null;
            if (callback != null) callback.onReceiveValue(null);
        }

    }

    private void disposeTabPage(RemoteWebView page) {
        if (page == null) return;
        // Preserve failure reporting to the caller, while attempting every
        // cleanup operation even when a dead renderer rejects an earlier one.
        try { page.stopInput(); } finally {
            try { page.stopLoading(); } finally {
                try { page.onPause(); } finally {
                    try { pageArea.removeView(page); } finally {
                        try { page.setWebChromeClient(null); } finally {
                            try { page.setWebViewClient(null); } finally { page.destroy(); }
                        }
                    }
                }
            }
        }
    }

    private void launchMultiWindow() {
        if (destroyed || multiWindowTransition || multiWindowStashed) return;
        if (!proxyReady || proxyBusy) { toast("请先完成代理与网络配置"); return; }
        Throwable failure = null;
        multiWindowTransition = true;
        try {
            final String url = !homeVisible && !castMode && web != null ? web.getUrl() : UrlUtils.DEFAULT_HOME;
            stashTab();
            if (destroyed) return;
            if (web != null) throw new IllegalStateException("单窗口仍在使用中");
            multiWindowStashed = true;
            MultiWindowActivity.launch(this, url);
        } catch (RuntimeException | LinkageError error) {
            multiWindowStashed = !destroyed && web == null;
            failure = error;
        } finally { multiWindowTransition = false; }
        if (failure != null && !destroyed) {
            restoreMultiWindowTab();
            toast("四窗口未能启动，请重试");
        }
    }

    private void restoreMultiWindowTab() {
        if (destroyed || multiWindowTransition || !multiWindowStashed) return;
        multiWindowStashed = false;
        if (web != null || tabs == null) return;
        multiWindowTransition = true;
        try { showTab(); }
        catch (RuntimeException | LinkageError error) {
            if (!destroyed && web == null) showNoWebView(error);
        } finally { switchingTab = false; multiWindowTransition = false; }
    }

    private void showTab() {

        if (destroyed || tabs == null || web != null) return;
        BrowserTabs.Tab tab = tabs.current(); switchingTab = true; currentTitle = tab.title; castMode = false;
        RemoteWebView page = null;
        try {

            page = createWebView(); page.getSettings().setBlockNetworkLoads(!proxyReady);

            if (!tab.home && !tab.url.isEmpty() && tab.state != null && proxyReady) {
                tabScrollRestorePage = page; tabScrollRestoreTab = tab;
                tabScrollRestoreX = tab.x; tabScrollRestoreY = tab.y;
                tabScrollRestoreGeneration = -1; ++tabScrollRestoreTicket;
            }

            boolean restored = tab.state != null && page.restoreState(tab.state) != null;
            if (destroyed || web != page) return;

            if (tab.home || tab.url.isEmpty()) showHome();

            else if (restored && proxyReady) {

                homeVisible = false; if (home != null) home.setVisibility(View.GONE);

                page.setVisibility(View.VISIBLE); page.requestFocus(); address.setText(tab.url); setPageChrome();

            } else open(tab.url);

        } catch (RuntimeException | LinkageError error) {
            if (page != null && !destroyed) {
                if (web == page) web = null;
                if (tabScrollRestorePage == page) cancelTabScrollRestore();
                try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }
            }
            throw error;
        } finally { switchingTab = false; }
        tabs.save(); refreshTabButton(); updateStatus();

    }

    private void newTab(boolean homePage) {

        if (tabs.items.size() >= BrowserTabs.LIMIT) { toast("最多 8 个标签，请先关闭不用的标签"); return; }

        stashTab(); tabs.items.add(new BrowserTabs.Tab()); tabs.selected = tabs.items.size() - 1; showTab();

    }

    private void closeTab() {

        stashTab(); tabs.closed = tabs.items.remove(tabs.selected);

        if (tabs.items.isEmpty()) tabs.items.add(new BrowserTabs.Tab());

        tabs.selected = Math.min(tabs.selected, tabs.items.size() - 1); showTab();

    }

    private void tabsDialog() {

        if (tabs == null) return;

        saveTab(); java.util.ArrayList<String> labels = new java.util.ArrayList<>();

        labels.add("＋ 新标签页"); labels.add("关闭当前标签");

        labels.add(tabs.closed == null ? "恢复最近关闭（暂无）" : "恢复最近关闭");

        for (int i = 0; i < tabs.items.size(); i++) {

            BrowserTabs.Tab tab = tabs.items.get(i);

            labels.add((i == tabs.selected ? "● " : "○ ") + (i + 1) + "  " + (tab.home ? "新标签页" : tab.title) + "\n" + UrlUtils.displayHost(tab.url));

        }

        new TvDialogBuilder().setTitle("标签页 · " + tabs.items.size() + " / 8")

                .setItems(labels.toArray(new String[0]), (d, index) -> {

                    if (index == 0) newTab(true);

                    else if (index == 1) closeTab();

                    else if (index == 2) {

                        if (tabs.closed == null || tabs.items.size() >= BrowserTabs.LIMIT) return;

                        stashTab(); tabs.items.add(tabs.closed); tabs.closed = null; tabs.selected = tabs.items.size() - 1; showTab();

                    } else if (index - 3 != tabs.selected) { stashTab(); tabs.selected = index - 3; showTab(); }

                }).setNegativeButton("返回", null).show();

    }

    private void findDialog() {

        if (web == null || homeVisible) { toast("先打开一个网页"); return; }

        final RemoteWebView target = web;

        LinearLayout box = new LinearLayout(this); box.setOrientation(LinearLayout.VERTICAL);

        EditText query = input("查找网页文字", ""); query.setSingleLine(true); box.addView(query);

        TextView count = label("输入文字后显示匹配数量", 16, MUTED); box.addView(count);

        target.setFindListener((index, total, finished) -> { if (finished) count.setText(total == 0 ? "没有匹配" : (index + 1) + " / " + total); });

        query.addTextChangedListener(new TextWatcher() {

            public void beforeTextChanged(CharSequence s, int start, int count, int after) { }

            public void onTextChanged(CharSequence s, int start, int before, int count) { target.findAllAsync(s.toString()); }

            public void afterTextChanged(Editable e) { }

        });

        Button previous = button("上一个", v -> { hideKeyboard(); target.findNext(false); });
        box.addView(previous, new LinearLayout.LayoutParams(-1, dp(48)));

        Button next = button("下一个", v -> { hideKeyboard(); target.findNext(true); });
        box.addView(next, new LinearLayout.LayoutParams(-1, dp(48)));

        AlertDialog dialog = new TvDialogBuilder().setTitle("在网页中查找").setView(padded(box)).setNegativeButton("完成", null).create();

        dialog.setOnDismissListener(d -> { target.clearMatches(); target.setFindListener(null); }); showTvDialog(dialog);

        // Single-line EditText can consume vertical D-pad keys on older TV
        // builds. Keep Left/Right for its caret and make every find action
        // reachable in both directions, including the native dialog footer.
        View[] order = {query, previous, next, dialog.getButton(AlertDialog.BUTTON_NEGATIVE)};
        for (int i = 0; i < order.length; i++) {
            final int index = i;
            order[i].setOnKeyListener((view, keyCode, event) -> {
                if (keyCode != KeyEvent.KEYCODE_DPAD_DOWN && keyCode != KeyEvent.KEYCODE_DPAD_UP) return false;
                if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                    int destination = Math.max(0, Math.min(order.length - 1, index + (keyCode == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : -1)));
                    if (destination != index) { if (view == query) hideKeyboard(); order[destination].requestFocus(); }
                }
                return true;
            });
        }
        query.requestFocus();

    }

    private void searchEngineDialog() {

        String[] ids = {"baidu", "bing", "google", "duckduckgo"};

        String[] labels = {"百度", "Bing", "Google", "DuckDuckGo"}; int selected = 0;

        for (int i = 0; i < ids.length; i++) if (ids[i].equals(prefs.getString("search_engine", "baidu"))) selected = i;

        new TvDialogBuilder().setTitle("默认搜索引擎").setSingleChoiceItems(labels, selected, (d, i) -> { prefs.edit().putString("search_engine", ids[i]).apply(); d.dismiss(); toast("已选择 " + labels[i]); }).setNegativeButton("返回", null).show();

    }

    private synchronized void downloadRecord(String id, String name, String uri, String state, long bytes) {

        try {

            JSONArray old = new JSONArray(prefs.getString("downloads_v1", "[]")), list = new JSONArray();

            list.put(new JSONObject().put("id", id).put("name", name).put("uri", uri).put("state", state).put("bytes", bytes));

            for (int i = 0; i < old.length() && list.length() < 50; i++) if (!id.equals(old.getJSONObject(i).optString("id"))) list.put(old.getJSONObject(i));

            prefs.edit().putString("downloads_v1", list.toString()).apply();

        } catch (Exception ignored) { }

    }

    private void downloadsDialog() {

        try {

            JSONArray records = new JSONArray(prefs.getString("downloads_v1", "[]"));

            if (records.length() == 0) { message("下载管理", "还没有下载记录。网页文件会保存到你选择的位置。"); return; }

            String[] titles = new String[records.length()];

            for (int i = 0; i < titles.length; i++) {

                JSONObject record = records.getJSONObject(i); String state = record.optString("state");

                if ("下载中".equals(state) && !record.optString("id").equals(activeDownloadId)) state = "已中断（请重新下载）";

                titles[i] = record.optString("name") + "\n" + state + " · " + record.optLong("bytes") / 1024 + " KB";

            }

            new TvDialogBuilder().setTitle("下载管理").setItems(titles, (d, i) -> {

                JSONObject record = records.optJSONObject(i); boolean active = record.optString("id").equals(activeDownloadId);

                new TvDialogBuilder().setTitle(record.optString("name")).setMessage(titles[i])

                    .setPositiveButton(active ? "取消下载" : "打开文件", (di, which) -> {

                        if (active) { downloadCancelled = true; if (activeDownload != null) activeDownload.disconnect(); }

                        else try { startActivity(new Intent(Intent.ACTION_VIEW).setDataAndType(Uri.parse(record.optString("uri")), "*/*").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)); } catch (RuntimeException e) { toast("文件已移动、权限失效或没有可打开的应用"); }

                    }).setNeutralButton("移除记录", (di, which) -> {

                        if (active) { toast("请先取消下载"); return; }

                        synchronized (MainActivity.this) {

                            try { JSONArray current = new JSONArray(prefs.getString("downloads_v1", "[]")), keep = new JSONArray();

                                for (int j = 0; j < current.length(); j++) if (!record.optString("id").equals(current.getJSONObject(j).optString("id"))) keep.put(current.getJSONObject(j));

                                prefs.edit().putString("downloads_v1", keep.toString()).apply();

                            } catch (Exception ignored) { }

                        }

                    }).setNegativeButton("返回", null).show();

            }).setNegativeButton("关闭", null).show();

        } catch (Exception e) { message("下载记录不可读", "原始记录已保留，请先备份应用数据。"); }

    }

    private void launchTvProxy() {

        try { startActivity(new Intent().setClassName("com.lantern.tvproxy", "com.lantern.tvproxy.ProxyActivity")); }

        catch (ActivityNotFoundException e) { message("未安装旧版 TV 管理器", "日常管理订阅和连接 VPN，请返回后打开 FlClash。旧版管理器是可选的本地副本工具，不需要额外安装。"); }

    }

    @Override public void onWindowFocusChanged(boolean hasFocus) { super.onWindowFocusChanged(hasFocus); if (hasFocus) immersive(); }

    private void immersive() { getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE); }

    private void hideKeyboard() { View view = getCurrentFocus(); if (view != null) ((InputMethodManager) getSystemService(INPUT_METHOD_SERVICE)).hideSoftInputFromWindow(view.getWindowToken(), 0); }

    private int dp(float value) { return Math.round(getResources().getDisplayMetrics().density * value); }

    private TextView label(String text, int sp, int color) { TextView v = new TextView(this); v.setText(text); v.setTextSize(sp); v.setTextColor(color); return v; }

    private Button button(String title, View.OnClickListener action) {

        Button b = new Button(this); b.setText(title); b.setTextSize(15); b.setTextColor(WHITE); b.setAllCaps(false);

        b.setMinWidth(0); b.setMinimumWidth(0); b.setMinHeight(0); b.setMinimumHeight(0);

        b.setPadding(dp(12), 0, dp(12), 0); b.setBackground(focusBackground()); b.setOnClickListener(action); return b;

    }

    private EditText input(String hint, String text) {

        EditText e = new EditText(this); e.setTextSize(16); e.setTextColor(WHITE); e.setHintTextColor(MUTED);

        e.setHint(hint); e.setText(text == null ? "" : text); e.setPadding(dp(14), dp(10), dp(14), dp(10)); e.setBackground(focusBackground()); return e;

    }

    private StateListDrawable focusBackground() {

        StateListDrawable bg = new StateListDrawable();

        bg.addState(new int[]{android.R.attr.state_focused}, rounded(0xff26443f, ACCENT));

        bg.addState(new int[]{android.R.attr.state_pressed}, rounded(0xff26443f, ACCENT));

        bg.addState(new int[]{}, rounded(PANEL, 0xff334550)); return bg;

    }

    private GradientDrawable rounded(int fill, int stroke) { GradientDrawable d = new GradientDrawable(); d.setColor(fill); d.setCornerRadius(dp(9)); d.setStroke(dp(1.5f), stroke); return d; }

    private View padded(View view) { FrameLayout frame = new FrameLayout(this); frame.setPadding(dp(24), dp(8), dp(24), dp(8)); frame.addView(view, new FrameLayout.LayoutParams(-1, -2)); return frame; }

    private void toast(String text) { if (!destroyed) Toast.makeText(this, text, Toast.LENGTH_LONG).show(); }

    private void message(String title, String text) { if (!destroyed && !isFinishing()) new TvDialogBuilder().setTitle(title).setMessage(text).setPositiveButton("知道了", null).show(); }

}
