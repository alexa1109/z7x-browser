package com.lantern.tvbrowser;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.drawable.GradientDrawable;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.graphics.Bitmap;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;

/** Four live pages, deliberately separate from saved single-window tabs. */
public final class MultiWindowActivity extends Activity {
    // A process-local, one-use grant: process restoration must return through
    // MainActivity's proxy initialization before any network request is allowed.
    private static boolean launchAuthorized;
    static void launch(MainActivity owner, String url) {
        launchAuthorized = true;
        try { owner.startActivity(new Intent(owner, MultiWindowActivity.class).putExtra("url", url)); }
        catch (RuntimeException error) { launchAuthorized = false; throw error; }
    }

    private final RemoteWebView[] pages = new RemoteWebView[4];
    private final boolean[] creatingPages = new boolean[4];
    private final java.util.Set<RemoteWebView> ownedPages = java.util.Collections.newSetFromMap(
            new java.util.IdentityHashMap<RemoteWebView, Boolean>());
    private final LinearLayout[] panels = new LinearLayout[4];
    private final FrameLayout[] contents = new FrameLayout[4];
    private final TextView[] captions = new TextView[4];
    private final int[] paneScrollX = new int[4], paneScrollY = new int[4];
    private final int[] paneScrollGeneration = new int[4], paneFocusTicket = new int[4];
    private final boolean[] paneScrollSaved = new boolean[4];
    private FrameLayout root;
    private LinearLayout layout;
    private TextView hint;
    private SharedPreferences prefs;
    private int selected;
    private boolean selecting = true, destroyed, consumeCenterUp;
    private View video;
    private RemoteWebView videoOwner;
    private WebChromeClient.CustomViewCallback videoCallback;
    private boolean hidingVideo;
    private Bitmap videoPoster;
    private boolean handlingRendererFailure;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        boolean allowed = launchAuthorized; launchAuthorized = false;
        if (!allowed) {
            Toast.makeText(this, "请从浏览器工具重新进入四窗口，以检查网络配置", Toast.LENGTH_LONG).show();
            finish(); return;
        }
        prefs = getSharedPreferences("lantern_browser_v1", MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        root = new FrameLayout(this); root.setBackgroundColor(Color.rgb(15, 20, 30));
        layout = new LinearLayout(this); layout.setOrientation(LinearLayout.VERTICAL);
        root.addView(layout, new FrameLayout.LayoutParams(-1, -1));
        hint = text("", 15); hint.setPadding(dp(12), dp(6), dp(12), dp(6));
        hint.setFocusable(true); hint.setFocusableInTouchMode(true); hint.setOnClickListener(v -> tools());
        layout.addView(hint, new LinearLayout.LayoutParams(-1, dp(38)));
        for (int row = 0; row < 2; row++) {
            LinearLayout line = new LinearLayout(this);
            layout.addView(line, new LinearLayout.LayoutParams(-1, 0, 1));
            for (int col = 0; col < 2; col++) {
                final int slot = row * 2 + col;
                panels[slot] = new LinearLayout(this); panels[slot].setOrientation(LinearLayout.VERTICAL);
                panels[slot].setPadding(dp(3), dp(3), dp(3), dp(3));
                LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(0, -1, 1);
                lp.setMargins(dp(2), dp(2), dp(2), dp(2)); line.addView(panels[slot], lp);
                captions[slot] = text("窗口 " + (slot + 1) + " · 空闲", 13);
                captions[slot].setSingleLine(true); captions[slot].setFocusable(true);
                captions[slot].setOnClickListener(v -> { select(slot); tools(); });
                panels[slot].addView(captions[slot], new LinearLayout.LayoutParams(-1, dp(28)));
                contents[slot] = new FrameLayout(this);
                panels[slot].addView(contents[slot], new LinearLayout.LayoutParams(-1, 0, 1));
                empty(slot);
            }
        }
        setContentView(root);
        String initial = getIntent().getStringExtra("url");
        if (!UrlUtils.isHttpUrl(initial) || UrlUtils.isLanCastUrl(initial)) initial = UrlUtils.DEFAULT_HOME;
        open(0, initial); select(0);
    }

    private void empty(int slot) {
        TextView empty = text("空闲窗口\n方向键选窗 · 确认打开网址", 17);
        empty.setGravity(android.view.Gravity.CENTER); empty.setFocusable(false);
        contents[slot].removeAllViews(); contents[slot].addView(empty, new FrameLayout.LayoutParams(-1, -1));
    }

    @SuppressWarnings("deprecation")
    private RemoteWebView create(final int slot) {
        if (destroyed || handlingRendererFailure || creatingPages[slot] || pages[slot] != null) throw new IllegalStateException();
        creatingPages[slot] = true;
        try {
            final RemoteWebView page = new RemoteWebView(this);
            ownedPages.add(page);
            try { configure(slot, page); return page; }
            catch (RuntimeException | LinkageError error) { disposePage(slot, page); throw error; }
        } finally { creatingPages[slot] = false; }
    }

    @SuppressWarnings("deprecation")
    private void configure(final int slot, final RemoteWebView page) {
        WebSettings s = page.getSettings();
        s.setBlockNetworkLoads(true); s.setJavaScriptEnabled(true); s.setDomStorageEnabled(true);
        s.setUseWideViewPort(true); s.setLoadWithOverviewMode(true);
        s.setBuiltInZoomControls(true); s.setDisplayZoomControls(false);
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
            public void onShowControls() { select(slot); tools(); }
            public void onCursorActivity() { ++paneFocusTicket[slot]; }
        });
        page.setWebViewClient(new WebViewClient() {
            @Override public boolean shouldOverrideUrlLoading(WebView view, String url) {
                if (UrlUtils.isHttpUrl(url)) return false;
                toast("四窗口仅支持 HTTP / HTTPS 网页"); return true;
            }
            @Override public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return shouldOverrideUrlLoading(view, request.getUrl().toString());
            }
            @Override public void onPageStarted(WebView view, String url, Bitmap icon) {
                if (pages[slot] == page) page.onPageLoading();
            }
            @Override public void onPageFinished(WebView view, String url) {
                if (pages[slot] == page) { page.refreshTvNavigation(); caption(slot); }
            }
            @Override public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
                handler.cancel();
                String failed = error == null ? null : error.getUrl();
                String current = view == null ? null : view.getUrl();
                if (failed == null || current == null || failed.equals(current))
                    toast("证书校验失败：" + SslDiagnostics.message(error, current, prefs.getBoolean("proxy_enabled", false)).replace('\n', ' '));
            }
            @Override public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
                return handleRendererGone(slot, page, view);
            }
        });
        page.setWebChromeClient(new WebChromeClient() {
            @Override public Bitmap getDefaultVideoPoster() {
                if (videoPoster == null) { videoPoster = Bitmap.createBitmap(320, 180, Bitmap.Config.ARGB_8888); videoPoster.eraseColor(Color.rgb(25, 32, 44)); }
                return videoPoster;
            }
            @Override public void onPermissionRequest(android.webkit.PermissionRequest request) { request.deny(); }
            @Override public void onGeolocationPermissionsShowPrompt(String origin, android.webkit.GeolocationPermissions.Callback callback) {
                callback.invoke(origin, false, false);
            }
            @Override public void onReceivedTitle(WebView view, String title) { if (pages[slot] == page) caption(slot); }
            @Override public boolean onCreateWindow(WebView view, boolean dialog, boolean gesture, android.os.Message result) {
                // Preserve the opener; each user popup occupies an available live pane.
                if (!gesture || destroyed || handlingRendererFailure || view != page || pages[slot] != page) return false;
                int free = -1; for (int i = 0; i < 4; i++) if (pages[i] == null && !creatingPages[i]) { free = i; break; }
                if (free < 0) { toast("已打开四个窗口，请先关闭一个"); return false; }
                final int target = free;
                RemoteWebView child = null;
                try {
                    child = create(target);
                    if (destroyed || handlingRendererFailure || pages[target] != null) { disposePage(target, child); return false; }
                    pages[target] = child;
                    contents[target].removeAllViews(); contents[target].addView(child, new FrameLayout.LayoutParams(-1, -1));
                    ((WebView.WebViewTransport) result.obj).setWebView(child); result.sendToTarget();
                    if (destroyed || handlingRendererFailure || pages[target] != child) { disposePage(target, child); return false; }
                    select(target); enter(); return true;
                } catch (RuntimeException | LinkageError error) {
                    if (pages[target] == child) close(target); else disposePage(target, child);
                    if (!destroyed) toast("无法创建网页窗口"); return false;
                }
            }
            @Override public void onCloseWindow(WebView window) {
                if (pages[slot] == page) { close(slot); if (slot == selected) select(slot); }
            }
            @Override public void onShowCustomView(View view, CustomViewCallback callback) {
                if (destroyed || pages[slot] != page || hidingVideo || video != null || view == null) {
                    finishVideoCallback(callback); return;
                }
                video = view; videoOwner = page; videoCallback = callback;
                layout.setVisibility(View.GONE); root.addView(view, new FrameLayout.LayoutParams(-1, -1));
                toast("返回键退出视频全屏；菜单键打开工具");
            }
            @Override public void onHideCustomView() { if (videoOwner == page) hideVideo(); }
        });
        s.setBlockNetworkLoads(false); // Main's process-wide proxy was applied before the launch grant.
    }

    private void open(int slot, String url) {
        if (destroyed || handlingRendererFailure || creatingPages[slot]) return;
        paneScrollSaved[slot] = false; ++paneFocusTicket[slot];
        RemoteWebView page = pages[slot];
        try {
            if (page == null) {
                page = create(slot);
                if (destroyed || handlingRendererFailure || pages[slot] != null) { disposePage(slot, page); return; }
                pages[slot] = page;
                contents[slot].removeAllViews(); contents[slot].addView(page, new FrameLayout.LayoutParams(-1, -1));
            }
            page.loadUrl(url); if (!destroyed && pages[slot] == page) caption(slot);
        } catch (RuntimeException | LinkageError error) {
            if (pages[slot] == page) close(slot); else disposePage(slot, page);
            if (!destroyed) toast("系统 WebView 无法创建窗口，请减少已打开网页");
        }
    }

    private void caption(int slot) {
        RemoteWebView page = pages[slot];
        String title = page == null ? "空闲" : page.getTitle();
        if (title == null || title.trim().isEmpty()) title = "正在载入";
        captions[slot].setText("窗口 " + (slot + 1) + " · " + title);
    }

    private void select(int slot) {
        if (destroyed) return;
        if (!selecting && pages[selected] != null) {
            paneScrollX[selected] = pages[selected].getScrollX();
            paneScrollY[selected] = pages[selected].getScrollY();
            paneScrollGeneration[selected] = pages[selected].pageGeneration();
            paneScrollSaved[selected] = true;
            ++paneFocusTicket[selected];
            // Chromium can scroll a previously clicked offscreen control into
            // view when the pane regains native focus. Release DOM focus as
            // we leave the pane, preserving its page and playback position.
            pages[selected].evaluateJavascript("(function(){var e=document.activeElement;"
                    + "try{while(e&&e.shadowRoot&&e.shadowRoot.activeElement)e=e.shadowRoot.activeElement;"
                    + "if(e&&e!==document.body&&e.blur)e.blur();}catch(ignored){}})()", null);
        }
        hideVideo(); selected = slot; selecting = true;
        for (int i = 0; i < 4; i++) {
            if (pages[i] != null) pages[i].stopInput();
            GradientDrawable bg = new GradientDrawable(); bg.setColor(Color.rgb(25, 32, 44));
            bg.setStroke(dp(i == selected ? 3 : 1), i == selected ? Color.rgb(94, 224, 188) : Color.rgb(60, 70, 85));
            panels[i].setBackground(bg);
            panels[i].setDescendantFocusability(ViewGroup.FOCUS_BLOCK_DESCENDANTS);
        }
        hint.setText("选窗：方向键切换 · 确认进入 / 新建 · 菜单键操作 · 返回单窗口");
        hint.requestFocus();
    }

    private void enter() {
        if (destroyed || handlingRendererFailure) return;
        if (pages[selected] == null) { address(); return; }
        selecting = false; panels[selected].setDescendantFocusability(ViewGroup.FOCUS_AFTER_DESCENDANTS);
        hint.setText("窗口 " + (selected + 1) + " 操作中 · 返回键选窗 · 菜单 / 长按确认：工具");
        // RemoteWebView dispatches the remote keys itself. Prefer touch-style
        // focus, then preserve the saved scroll against old Chromium's delayed
        // DOM focus scrolling.
        pages[selected].requestFocusFromTouch();
        final int slot = selected;
        final RemoteWebView page = pages[slot];
        if (paneScrollSaved[slot] && paneScrollGeneration[slot] == page.pageGeneration()) {
            final int ticket = ++paneFocusTicket[slot];
            final int x = paneScrollX[slot], y = paneScrollY[slot];
            final int generation = page.pageGeneration();
            // Old Chromium can finish its DOM focus scroll after requestFocus
            // returns. Restore only this pane/document, before any new input.
            Runnable restore = () -> {
                if (!destroyed && !selecting && selected == slot && pages[slot] == page
                        && page.pageGeneration() == generation && paneFocusTicket[slot] == ticket)
                    page.scrollTo(x, y);
            };
            page.post(restore);
            page.postDelayed(restore, 100L);
        }
        paneScrollSaved[slot] = false;
    }

    private void address() {
        final int target = selected;
        EditText input = new EditText(this); input.setSingleLine(true); input.setTextSize(20);
        input.setInputType(android.text.InputType.TYPE_CLASS_TEXT | android.text.InputType.TYPE_TEXT_VARIATION_URI);
        if (pages[target] != null && UrlUtils.isHttpUrl(pages[target].getUrl())) input.setText(pages[target].getUrl());
        input.selectAll();
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("窗口 " + (target + 1) + " · 网址 / 搜索")
                .setView(input).setPositiveButton("前往", (d, n) -> {
                    open(target, UrlUtils.normalizeInput(input.getText().toString(), prefs.getString("search_engine", "baidu"))); enter();
                }).setNegativeButton("取消", null).create();
        show(dialog); input.requestFocus();
    }
    void openFromPhone(String raw) {
        if (destroyed || handlingRendererFailure) return;
        hideVideo();
        if (destroyed || handlingRendererFailure) return;
        open(selected, UrlUtils.normalizeInput(raw, prefs.getString("search_engine", "baidu"))); enter();
    }

    private void tools() {
        if (destroyed) return;
        hideVideo(); if (pages[selected] != null) pages[selected].stopInput();
        final int slot = selected;
        String[] actions = {"进入当前窗口", "网址 / 搜索", "选择其他窗口", "后退", "前进", "重新加载",
                "TV 焦点（兼容）", "光标模式", "翻页模式", "向下翻页（退出视频全屏）", "向上翻页", "关闭当前窗口", "返回单窗口浏览器"};
        show(new AlertDialog.Builder(this).setTitle("窗口 " + (slot + 1) + " · 四窗口工具")
                .setItems(actions, (d, which) -> {
                    RemoteWebView page = pages[slot];
                    switch (which) {
                        case 0: enter(); break;
                        case 1: address(); break;
                        case 2: select(slot); break;
                        case 3: if (page != null && page.canGoBack()) { paneScrollSaved[slot] = false; ++paneFocusTicket[slot]; page.goBack(); } enter(); break;
                        case 4: if (page != null && page.canGoForward()) { paneScrollSaved[slot] = false; ++paneFocusTicket[slot]; page.goForward(); } enter(); break;
                        case 5: if (page != null) { paneScrollSaved[slot] = false; ++paneFocusTicket[slot]; page.reload(); } enter(); break;
                        case 6: case 7: case 8:
                            if (page != null) page.setNavigationMode(which == 6 ? RemoteWebView.MODE_TV : which == 7 ? RemoteWebView.MODE_CURSOR : RemoteWebView.MODE_SCROLL);
                            enter(); break;
                        case 9: case 10: if (page != null) { enter(); ++paneFocusTicket[slot]; int direction = which == 9 ? 1 : -1; page.scrollPage(direction); } break;
                        case 11: close(slot); select(slot); break;
                        case 12: finish(); break;
                    }
                }).setNegativeButton("取消", null).create());
    }

    private void show(AlertDialog dialog) {
        dialog.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        dialog.show(); PhoneRemoteBridge.dialog(this, dialog); dialog.getWindow().getDecorView().post(() -> {
            if (dialog.isShowing()) dialog.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        });
    }
    private static void finishVideoCallback(WebChromeClient.CustomViewCallback callback) {
        if (callback == null) return;
        try { callback.onCustomViewHidden(); }
        catch (RuntimeException | LinkageError ignored) { } // A failed renderer must not block cleanup.
    }
    private void hideVideo() {
        if (video == null) return;
        final View hidden = video;
        final WebChromeClient.CustomViewCallback callback = videoCallback;
        // Invalidate the old session before provider callbacks can reenter.
        // Reject reentrant shows until cleanup finishes, and never let an old
        // page's onHideCustomView callback dismiss another page's fullscreen.
        video = null; videoOwner = null; videoCallback = null; hidingVideo = true;
        try {
            root.removeView(hidden); layout.setVisibility(View.VISIBLE);
        } finally {
            try { finishVideoCallback(callback); } finally { hidingVideo = false; }
        }
    }
    private void close(int slot) {
        paneScrollSaved[slot] = false; ++paneFocusTicket[slot];
        RemoteWebView page = pages[slot]; pages[slot] = null;
        disposePage(slot, page);
        if (!destroyed && pages[slot] == null) { empty(slot); caption(slot); }
    }
    private void disposePage(int slot, RemoteWebView page) {
        // Drop ownership before callbacks; an old callback must not dispose a
        // replacement, nor destroy the same WebView a second time.
        if (page == null || !ownedPages.remove(page)) return;
        try {
            try { if (videoOwner == page) hideVideo(); } catch (RuntimeException | LinkageError ignored) { }
            try { page.stopInput(); } catch (RuntimeException | LinkageError ignored) { }
            try { page.stopLoading(); } catch (RuntimeException | LinkageError ignored) { }
            try { page.onPause(); } catch (RuntimeException | LinkageError ignored) { }
            try { contents[slot].removeView(page); } catch (RuntimeException | LinkageError ignored) { }
            try { page.setWebChromeClient(null); } catch (RuntimeException | LinkageError ignored) { }
            try { page.setWebViewClient(null); } catch (RuntimeException | LinkageError ignored) { }
        } finally {
            try { page.destroy(); } catch (RuntimeException | LinkageError ignored) { }
        }
    }
    private boolean handleRendererGone(int slot, RemoteWebView page, WebView view) {
        if (destroyed || handlingRendererFailure || view != page || pages[slot] != page) return true;
        handlingRendererFailure = true;
        final RemoteWebView[] failed = pages.clone();
        for (int i = 0; i < 4; i++) {
            pages[i] = null; paneScrollSaved[i] = false; ++paneFocusTicket[i];
        }
        try {
            try { hideVideo(); } catch (RuntimeException | LinkageError ignored) { }
            // Retain the existing whole-group recovery policy, but release only
            // the captured old instances after every current owner is invalidated.
            for (int i = 0; i < 4; i++) disposePage(i, failed[i]);
        } finally { handlingRendererFailure = false; }
        if (!destroyed) {
            for (int i = 0; i < 4; i++) if (pages[i] == null) { empty(i); caption(i); }
            select(slot); toast("网页内核退出，四窗口已释放，可重新打开网页");
        }
        return true;
    }
    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        if (consumeCenterUp && event.getKeyCode() == KeyEvent.KEYCODE_DPAD_CENTER && event.getAction() == KeyEvent.ACTION_UP) {
            consumeCenterUp = false; return true;
        }
        if (event.getKeyCode() == KeyEvent.KEYCODE_MENU) {
            if (event.getAction() == KeyEvent.ACTION_UP) tools(); return true;
        }
        if (selecting && event.getKeyCode() >= KeyEvent.KEYCODE_DPAD_UP && event.getKeyCode() <= KeyEvent.KEYCODE_DPAD_CENTER) {
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                int next = selected;
                switch (event.getKeyCode()) {
                    case KeyEvent.KEYCODE_DPAD_LEFT: next = selected & 2; break;
                    case KeyEvent.KEYCODE_DPAD_RIGHT: next = selected | 1; break;
                    case KeyEvent.KEYCODE_DPAD_UP: next = selected & 1; break;
                    case KeyEvent.KEYCODE_DPAD_DOWN: next = selected | 2; break;
                    case KeyEvent.KEYCODE_DPAD_CENTER: consumeCenterUp = pages[selected] != null; enter(); return true;
                }
                select(next);
            }
            return true;
        }
        return super.dispatchKeyEvent(event);
    }
    @Override public void onBackPressed() {
        if (video != null) { hideVideo(); return; }
        if (!selecting) { select(selected); return; }
        finish();
    }
    @Override protected void onPause() {
        PhoneRemoteBridge.inactive(this);
        super.onPause(); for (RemoteWebView page : pages) if (page != null) { page.stopInput(); page.onPause(); }
    }
    @Override protected void onResume() {
        super.onResume(); PhoneRemoteBridge.active(this); for (RemoteWebView page : pages) if (page != null) page.onResume();
    }
    @Override protected void onDestroy() {
        destroyed = true;
        try {
            try { hideVideo(); } catch (RuntimeException | LinkageError ignored) { }
            for (int i = 0; i < 4; i++) close(i);
        } finally { super.onDestroy(); }
    }
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private TextView text(String value, int size) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size); view.setTextColor(Color.WHITE); return view;
    }
    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }
}
