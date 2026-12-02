package com.lantern.tvbrowser;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AttributeSet;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.ViewParent;
import android.widget.FrameLayout;
import android.webkit.WebView;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import org.json.JSONObject;

/** TV spatial focus navigation, plus optional remote pointer and scrolling modes. */
public final class RemoteWebView extends WebView {
    public static final String MODE_TV = "tv", MODE_CURSOR = "cursor", MODE_SCROLL = "scroll";
    public interface Listener {
        void onShowControls();
        void onCursorActivity();
    }

    private static final int LEFT = 1;
    private static final int RIGHT = 2;
    private static final int UP = 4;
    private static final int DOWN = 8;
    private static final long LONG_PRESS_MS = 650L;
    private static final long FRAME_MS = 16L;
    private final Handler inputHandler = new Handler(Looper.getMainLooper());
    private final Paint cursorFill = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint cursorOutline = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint cursorDot = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final float density;
    private Listener listener;
    private boolean cursorMode;
    private boolean cursorVisible;
    private String navigationMode = MODE_TV;
    private String tvNavigationScript = "";
    private long lastTvStep;
    private int tvInputGeneration;
    private boolean tvFocusVisible;
    private float tvLeft, tvTop, tvRight, tvBottom;
    private final Paint tvOutline = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint tvHalo = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final TvWebControls nativeControls;
    private boolean pausingLifecycle, detachingLifecycle;
    private int pageGeneration;
    private int pageScrollRequest;
    private boolean cursorInitialized;
    private boolean centerDown;
    private boolean longPressTriggered;
    private boolean injectingTouch;
    private boolean movementPosted;
    private int heldDirections;
    private float cursorX;
    private float cursorY;
    private long moveStartedAt;
    private long lastMovementAt;
    private long lastActivityAt;
    private int pendingScrollX, pendingScrollY;
    private boolean scrollRequestInFlight, pendingScrollForce;
    // A normal sibling View owns this drawable. WebView content scrolling must
    // never participate in its canvas, and later popup/home siblings cover it.
    private NavigationOverlayHost navigationOverlayHost;
    private int navigationOverlayGeneration;
    private boolean navigationOverlayAttachPosted;
    private final Drawable navigationOverlay = new Drawable() {
        @Override public void draw(Canvas canvas) {
            NavigationOverlayHost host = navigationOverlayHost;
            if (host == null || !isAttachedToWindow() || !isShown()
                    || host.getParent() != getParent() || getWidth() <= 0 || getHeight() <= 0) return;
            int saved = canvas.save();
            try {
                if (canvas.clipRect(0, 0, getWidth(), getHeight())) drawNavigationOverlay(canvas);
            } finally {
                canvas.restoreToCount(saved);
            }
        }
        @Override public void setAlpha(int alpha) { }
        @Override public void setColorFilter(ColorFilter filter) { }
        @Override public int getOpacity() { return PixelFormat.TRANSLUCENT; }
    };

    private final class NavigationOverlayHost extends View {
        NavigationOverlayHost() {
            super(RemoteWebView.this.getContext());
            setFocusable(false);
            setFocusableInTouchMode(false);
            setClickable(false);
            setLongClickable(false);
            setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        }

        @Override protected void onMeasure(int widthSpec, int heightSpec) {
            setMeasuredDimension(RemoteWebView.this.getMeasuredWidth(), RemoteWebView.this.getMeasuredHeight());
        }

        @Override public void layout(int left, int top, int right, int bottom) {
            // Reuse actual sibling bounds, including parent padding and popup
            // caption margins exactly once. FrameLayout gravity is irrelevant.
            if (getParent() != null && getParent() == RemoteWebView.this.getParent()) {
                super.layout(RemoteWebView.this.getLeft(), RemoteWebView.this.getTop(),
                        RemoteWebView.this.getRight(), RemoteWebView.this.getBottom());
            } else {
                super.layout(0, 0, 0, 0);
            }
        }
    }

    private void scheduleNavigationOverlayHost() {
        if (inputHandler == null || navigationOverlayAttachPosted || !isAttachedToWindow()) return;
        final int generation = navigationOverlayGeneration;
        navigationOverlayAttachPosted = true;
        inputHandler.post(() -> {
            if (generation != navigationOverlayGeneration) return;
            navigationOverlayAttachPosted = false;
            if (!isAttachedToWindow() || !(getParent() instanceof FrameLayout)) return;
            FrameLayout parent = (FrameLayout) getParent();
            NavigationOverlayHost host = navigationOverlayHost;
            if (host == null) {
                int ownerIndex = parent.indexOfChild(RemoteWebView.this);
                if (ownerIndex < 0) return;
                host = new NavigationOverlayHost();
                host.setVisibility(getVisibility());
                navigationOverlayHost = host;
                // Run on the UI queue, outside parent attach/layout iteration.
                parent.addView(host, ownerIndex + 1, new FrameLayout.LayoutParams(0, 0));
                host.layout(0, 0, 0, 0);
                host.getOverlay().add(navigationOverlay);
            }
            syncNavigationOverlayGeometry();
        });
    }

    private void syncNavigationOverlayGeometry() {
        NavigationOverlayHost host = navigationOverlayHost;
        if (host == null || host.getParent() != getParent()) return;
        if (host.getLeft() != getLeft() || host.getTop() != getTop()
                || host.getRight() != getRight() || host.getBottom() != getBottom()) {
            ViewParent parent = host.getParent();
            if (parent instanceof View) ((View) parent).invalidate();
            host.layout(0, 0, 0, 0);
            host.invalidate();
        }
        if (host.getVisibility() != getVisibility()) host.setVisibility(getVisibility());
    }

    private void detachNavigationOverlayHost() {
        ++navigationOverlayGeneration;
        navigationOverlayAttachPosted = false;
        final NavigationOverlayHost oldHost = navigationOverlayHost;
        navigationOverlayHost = null;
        if (oldHost == null) return;
        oldHost.setVisibility(View.INVISIBLE);
        oldHost.getOverlay().remove(navigationOverlay);
        final ViewParent oldParent = oldHost.getParent();
        if (oldParent instanceof View) ((View) oldParent).invalidate();
        // Parent dispatchDetachedFromWindow/removeAllViews may be iterating.
        // Capture exact old identities so reattachment cannot remove a new host.
        inputHandler.post(() -> {
            if (oldParent instanceof ViewGroup && oldHost.getParent() == oldParent) {
                ((ViewGroup) oldParent).removeView(oldHost);
                ((ViewGroup) oldParent).invalidate();
            }
        });
    }

    private final Runnable boundsRefresh = new Runnable() {
        @Override public void run() {
            if (!MODE_TV.equals(navigationMode) || !hasWindowFocus() || !isShown() || !isFocused()) return;
            final int generation = tvInputGeneration;
            evaluateJavascript("window.__lanternTvFocusV1 ? window.__lanternTvFocusV1.bounds() : null", value -> {
                if (generation != tvInputGeneration) return;
                updateTvBounds(value);
                inputHandler.removeCallbacks(this);
                inputHandler.postDelayed(this, 120L);
            });
        }
    };

    private final Runnable movement = new Runnable() {
        @Override public void run() {
            movementPosted = false;
            if (heldDirections == 0 || !hasWindowFocus() || !isShown()) return;
            final long now = SystemClock.uptimeMillis();
            final float frameScale = Math.max(0.5f, Math.min(2.2f,
                    (now - lastMovementAt) / (float) FRAME_MS));
            final float acceleration = Math.min(1f, (now - moveStartedAt) / 1000f);
            // Keep short D-pad taps precise enough for compact TV controls;
            // holding a direction still accelerates for long-page scrolling.
            final float distance = density * (3f + acceleration * 9f) * frameScale;
            lastMovementAt = now;
            int horizontal = ((heldDirections & RIGHT) != 0 ? 1 : 0)
                    - ((heldDirections & LEFT) != 0 ? 1 : 0);
            int vertical = ((heldDirections & DOWN) != 0 ? 1 : 0)
                    - ((heldDirections & UP) != 0 ? 1 : 0);
            float diagonalScale = horizontal != 0 && vertical != 0 ? 0.7071068f : 1f;
            if (cursorMode) {
                movePointer(horizontal * distance * diagonalScale,
                        vertical * distance * diagonalScale);
            } else {
                scrollAtCursor(Math.round(horizontal * distance * 2.7f),
                        Math.round(vertical * distance * 2.7f));
            }
            notifyActivity(false);
            if (heldDirections != 0) {
                movementPosted = true;
                inputHandler.postDelayed(this, FRAME_MS);
            }
        }
    };

    private final Runnable centerLongPress = new Runnable() {
        @Override public void run() {
            if (!centerDown) return;
            longPressTriggered = true;
            showControls();
        }
    };

    private final Runnable hideTemporaryCursor = new Runnable() {
        @Override public void run() {
            if (!cursorMode) hideCursor();
        }
    };

    public RemoteWebView(Context context) { this(context, null); }

    public RemoteWebView(Context context, AttributeSet attributes) {
        this(context, attributes, android.R.attr.webViewStyle);
    }

    public RemoteWebView(Context context, AttributeSet attributes, int defStyleAttr) {
        super(context, attributes, defStyleAttr);
        density = getResources().getDisplayMetrics().density;
        cursorFill.setColor(Color.WHITE);
        cursorFill.setStyle(Paint.Style.FILL);
        cursorOutline.setColor(Color.rgb(20, 26, 35));
        cursorOutline.setStyle(Paint.Style.STROKE);
        cursorOutline.setStrokeWidth(2f * density);
        cursorDot.setColor(Color.rgb(19, 128, 245));
        cursorDot.setStyle(Paint.Style.FILL);
        tvOutline.setStyle(Paint.Style.STROKE);
        tvOutline.setStrokeWidth(3f * density);
        tvOutline.setColor(Color.rgb(116, 239, 207));
        tvHalo.setStyle(Paint.Style.STROKE); tvHalo.setStrokeWidth(8f * density);
        tvHalo.setColor(0xd9101c27);
        nativeControls = new TvWebControls(this);
        setFocusable(true);
        setFocusableInTouchMode(true);
        // The native default focus highlight tints the entire web surface,
        // including its pointer. This view supplies its own precise TV frame.
        if (android.os.Build.VERSION.SDK_INT >= 26) setDefaultFocusHighlightEnabled(false);
        try (InputStream in = context.getAssets().open("tv-navigation.js")) {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            byte[] buffer = new byte[4096]; int count;
            while ((count = in.read(buffer)) != -1) bytes.write(buffer, 0, count);
            tvNavigationScript = bytes.toString("UTF-8");
        } catch (java.io.IOException ignored) { }
    }

    public void setListener(Listener listener) { this.listener = listener; }

    /** With cursor mode disabled, remote arrows scroll the page directly. */
    public void setCursorMode(boolean enabled) {
        setNavigationMode(enabled ? MODE_CURSOR : MODE_SCROLL);
    }

    public void setNavigationMode(String mode) {
        nativeControls.dismiss();
        stopInput();
        tvFocusVisible = false;
        navigationMode = MODE_CURSOR.equals(mode) ? MODE_CURSOR : MODE_SCROLL.equals(mode) ? MODE_SCROLL : MODE_TV;
        cursorMode = MODE_CURSOR.equals(navigationMode);
        if (cursorMode) showCursor(); else hideCursor();
        refreshTvNavigation();
    }

    public boolean isCursorMode() { return cursorMode; }
    public String getNavigationMode() { return navigationMode; }

    public void refreshTvNavigation() {
        if (MODE_TV.equals(navigationMode)) evaluateJavascript(tvNavigationScript +
                "\nif(window.__lanternTvFocusV1)window.__lanternTvFocusV1.setEnabled(true,true);", null);
        else evaluateJavascript("if(window.__lanternTvFocusV1)window.__lanternTvFocusV1.setEnabled(false);", null);
        inputHandler.removeCallbacks(boundsRefresh);
        if (MODE_TV.equals(navigationMode)) inputHandler.postDelayed(boundsRefresh, 220L);
    }

    private void moveTvFocus(int direction) {
        String name = direction == LEFT ? "left" : direction == RIGHT ? "right" : direction == UP ? "up" : "down";
        final int generation = tvInputGeneration;
        evaluateJavascript(tvNavigationScript + "\n(function(){if(window.__lanternTvFocusV1){window.__lanternTvFocusV1.setEnabled(true,true);window.__lanternTvFocusV1.move('" + name + "');return window.__lanternTvFocusV1.bounds();}return null;})()",
                value -> { if (generation == tvInputGeneration) updateTvBounds(value); });
    }

    private void updateTvBounds(String value) {
        if (!MODE_TV.equals(navigationMode)) return;
        try {
            JSONObject bounds = new JSONObject(value);
            tvLeft = (float) bounds.getDouble("left"); tvTop = (float) bounds.getDouble("top");
            tvRight = (float) bounds.getDouble("right"); tvBottom = (float) bounds.getDouble("bottom");
            tvFocusVisible = tvRight > tvLeft && tvBottom > tvTop;
        } catch (Exception ignored) { tvFocusVisible = false; }
        invalidateNavigationOverlay();
    }

    /** Invalidates pending app paging before an explicit navigation starts. */
    public void prepareForNavigation() { ++pageScrollRequest; stopInput(); }

    public void onPageLoading() { ++pageGeneration; nativeControls.dismiss(); stopInput(); tvFocusVisible = false; invalidateNavigationOverlay(); }
    int pageGeneration() { return pageGeneration; }

    private void tapTvFocus() {
        final int generation = tvInputGeneration;
        evaluateJavascript("window.__lanternTvFocusV1 ? window.__lanternTvFocusV1.activation() : null", value -> {
            if (generation != tvInputGeneration || !MODE_TV.equals(navigationMode) || !hasWindowFocus() || !isShown()) return;
            try {
                JSONObject control = new JSONObject(value);
                if (nativeControls.open(control)) return;
                JSONObject point = control.getJSONObject("point");
                float x = (float) point.getDouble("x"), y = (float) point.getDouble("y");
                if (x >= 0 && x <= 1 && y >= 0 && y <= 1) touchAt(x * getWidth(), y * getHeight());
            } catch (Exception ignored) { moveTvFocus(DOWN); }
        });
    }

    public void showCursor() {
        ensureCursor();
        cursorVisible = true;
        inputHandler.removeCallbacks(hideTemporaryCursor);
        invalidateNavigationOverlay();
    }

    public void hideCursor() {
        cursorVisible = false;
        inputHandler.removeCallbacks(hideTemporaryCursor);
        invalidateNavigationOverlay();
    }

    public void resetCursorPosition() {
        cursorInitialized = false;
        ensureCursor();
        invalidateNavigationOverlay();
    }

    /** Clears all key state when opening controls or pausing the activity. */
    public void stopInput() {
        ++tvInputGeneration;
        heldDirections = 0;
        movementPosted = false;
        centerDown = false;
        longPressTriggered = false;
        inputHandler.removeCallbacks(movement);
        inputHandler.removeCallbacks(centerLongPress);
        inputHandler.removeCallbacks(hideTemporaryCursor);
        inputHandler.removeCallbacks(boundsRefresh);
        pendingScrollX = pendingScrollY = 0;
        pendingScrollForce = scrollRequestInFlight = false;
    }

    /** Scrolls almost one page while preserving WebView's normal page behavior. */
    public void scrollPage(int direction) {
        ensureCursor();
        if (direction != 0) {
            final int generation = pageGeneration;
            final int request = ++pageScrollRequest;
            final int sign = direction < 0 ? -1 : 1;
            final String requestKey = generation + ":" + request;
            final String metrics = "var r=document.scrollingElement||document.documentElement,b=document.body;"
                    + "var h=window.innerHeight||r.clientHeight;"
                    + "var y=typeof window.scrollY==='number'?window.scrollY:(r.scrollTop||0);"
                    + "var maximum=Math.max(0,Math.max(r.scrollHeight,b?b.scrollHeight:0)-h);";
            final String snapshot = "(function(){if(window.__lanternPageScrollRequest!=='" + requestKey + "')return null;"
                    + metrics + "return {y:y,viewport:h,maximum:maximum};})()";
            // DOM and native offsets can use different units. Capture a CSS
            // baseline before Chromium's native action, not an absolute y>0.
            evaluateJavascript("(function(){window.__lanternPageScrollRequest='" + requestKey + "';"
                    + metrics + "return {y:y,viewport:h,maximum:maximum};})()", baselineValue -> {
                if (generation != pageGeneration || request != pageScrollRequest || !isAttachedToWindow()) return;
                final int nativeBefore = getScrollY();
                final double[] baseline = {Double.NaN, Double.NaN, Double.NaN};
                try {
                    JSONObject state = new JSONObject(baselineValue);
                    baseline[0] = state.getDouble("y");
                    baseline[1] = state.getDouble("viewport");
                    baseline[2] = state.getDouble("maximum");
                } catch (Exception ignored) { }
                // Use one immediate, range-bounded native action. Provider pageDown/up
                // starts an animation whose lifetime the app cannot bind to its page token.
                final int nativeExtent = Math.max(0, computeVerticalScrollExtent());
                final long nativeMaximum = Math.max(0L, (long) computeVerticalScrollRange() - nativeExtent);
                final long nativeStep = nativeExtent > 48 ? nativeExtent - 24L : nativeExtent / 2L;
                final int nativeTarget = (int) Math.max(0L, Math.min(nativeMaximum,
                        (long) nativeBefore + sign * nativeStep));
                RemoteWebView.super.scrollTo(getScrollX(), nativeTarget);
                boolean nativeAccepted = nativeTarget != nativeBefore && getScrollY() == nativeTarget;
                if (nativeAccepted) return;
                // If JavaScript is unavailable, retain normal native paging;
                // unknown DOM coordinates must not cause a second blind page.
                if (!(baseline[1] > 0 && baseline[1] <= Double.MAX_VALUE
                        && baseline[2] >= 0 && baseline[2] <= Double.MAX_VALUE
                        && baseline[0] >= 0 && baseline[0] <= baseline[2])) return;
                final double target = Math.max(0, Math.min(baseline[2], baseline[0] + sign * baseline[1] * 0.72));
                final double distance = (target - baseline[0]) * sign;
                if (distance < 1) return;
                postDelayed(() -> {
                    if (generation != pageGeneration || request != pageScrollRequest || !isAttachedToWindow()) return;
                    // Finish only the missing signed distance to a fixed
                    // bounded target. A full relative page would double-scroll
                    // a slow/partly completed native animation on WebView 66.
                    evaluateJavascript(
                        "(function(){if(window.__lanternPageScrollRequest!=='" + requestKey + "')return null;"
                        + metrics + "var goal=Math.max(0,Math.min(maximum," + target + "));"
                        + "if((goal-y)*" + sign + ">1){window.scrollTo(0,goal);"
                        + "var a=typeof window.scrollY==='number'?window.scrollY:(r.scrollTop||0);"
                        + "if((goal-a)*" + sign + ">1){r.scrollTop=goal;if(b)b.scrollTop=goal;}}"
                        + "return {y:typeof window.scrollY==='number'?window.scrollY:(r.scrollTop||0)};})()",
                        correctedValue -> {
                            if (generation != pageGeneration || request != pageScrollRequest || !isAttachedToWindow()) return;
                            try {
                                double y = new JSONObject(correctedValue).getDouble("y");
                                if ((y - baseline[0]) * sign >= distance - 1) return;
                            } catch (Exception ignored) { }
                            // Give a deferred DOM/layout update time to finish
                            // before considering one native supplement. This
                            // replaces the independent, racing native timer.
                            postDelayed(() -> {
                                if (generation != pageGeneration || request != pageScrollRequest || !isAttachedToWindow()) return;
                                evaluateJavascript(snapshot, settledValue -> {
                                    if (generation != pageGeneration || request != pageScrollRequest || !isAttachedToWindow()) return;
                                    try {
                                        double y = new JSONObject(settledValue).getDouble("y");
                                        if (!(y >= 0 && y <= Double.MAX_VALUE)) return;
                                        if (!((target - y) * sign > 1)) return;
                                        double scale = getHeight() / baseline[1];
                                        double missingDom = (target - y) * sign * scale;
                                        double missingNative = distance * scale - (getScrollY() - nativeBefore) * sign;
                                        int supplement = (int) Math.round(Math.max(0, Math.min(missingDom, missingNative)));
                                        if (supplement > 0) RemoteWebView.super.scrollBy(0, sign * supplement);
                                    } catch (Exception ignored) { }
                                });
                            }, 180L);
                        });
                }, 240L);
            });
        }
        notifyActivity(true);
    }

    /** Force the outer document scroll used by the four-window page action. */
    void scrollDocumentPage(int direction) {
        if (direction == 0) return;
        final int generation = pageGeneration;
        final double amount = direction < 0 ? -0.78 : 0.78;
        final int[] retries = {0};
        Runnable action = new Runnable() { @Override public void run() {
            if (generation != pageGeneration || !isAttachedToWindow()) return;
            evaluateJavascript(
                "(function(){try{var n=window.innerHeight*" + amount + ";"
                + "var d=document, r=d.scrollingElement||d.documentElement, b=d.body;"
                + "var before=window.scrollY||r.scrollTop||0;"
                + "window.scrollBy(0,n);"
                + "var after=window.scrollY||r.scrollTop||0;"
                + "if(Math.abs(after-before)<1){r.scrollTop=before+n;"
                + "if(b)b.scrollTop=before+n;window.scrollTo(0,before+n);"
                + "after=window.scrollY||r.scrollTop||0;}"
                + "return {before:before,after:after};}"
                + "catch(e){return {error:String(e)};}})()",
                value -> {
                    if (generation != pageGeneration || !isAttachedToWindow()) return;
                    try {
                        JSONObject result = new JSONObject(value);
                        if (Math.abs(result.optDouble("after", 0) - result.optDouble("before", 0)) < 1 && retries[0]++ < 2) {
                            // Retry after Chromium has completed a pending
                            // layout; this is needed by WebView 66 on long pages.
                            postDelayed(this, 180L);
                        }
                    } catch (Exception ignored) { if (retries[0]++ < 2) postDelayed(this, 180L); }
                });
        }};
        postDelayed(action, 100L);
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        final int key = event.getKeyCode();
        if (key == KeyEvent.KEYCODE_PAGE_DOWN || key == KeyEvent.KEYCODE_PAGE_UP
                || key == KeyEvent.KEYCODE_CHANNEL_DOWN || key == KeyEvent.KEYCODE_CHANNEL_UP) {
            if (event.getAction() == KeyEvent.ACTION_DOWN) {
                notifyActivity(true);
                scrollPage(key == KeyEvent.KEYCODE_PAGE_DOWN || key == KeyEvent.KEYCODE_CHANNEL_DOWN ? 1 : -1);
            }
            return true;
        }
        if (key == KeyEvent.KEYCODE_MENU) {
            if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
                showControls();
            }
            return true;
        }
        final int direction = directionFor(key);
        if (direction != 0) {
            if (MODE_TV.equals(navigationMode)) {
                if (event.getAction() == KeyEvent.ACTION_DOWN) {
                    long now = SystemClock.uptimeMillis();
                    if (event.getRepeatCount() == 0 || now - lastTvStep >= 140) {
                        lastTvStep = now; hideCursor(); moveTvFocus(direction); notifyActivity(true);
                    }
                }
                return true;
            }
            if (event.getAction() == KeyEvent.ACTION_DOWN) {
                if ((heldDirections & direction) == 0) {
                    if (heldDirections == 0) {
                        moveStartedAt = SystemClock.uptimeMillis();
                        lastMovementAt = moveStartedAt - FRAME_MS;
                    }
                    heldDirections |= direction;
                    if (cursorMode) showCursor();
                    // A short down/up pair can finish before a posted Runnable.
                    // Apply one visible step synchronously, then accelerate holds.
                    float sx = direction == LEFT ? -1 : direction == RIGHT ? 1 : 0;
                    float sy = direction == UP ? -1 : direction == DOWN ? 1 : 0;
                    if (cursorMode) movePointer(sx * 2f, sy * 2f);
                    else scrollAtCursor(Math.round(sx * density * 85f), Math.round(sy * density * 85f));
                    notifyActivity(true);
                    if (!movementPosted) {
                        movementPosted = true;
                        // Leave short taps as a single two-pixel adjustment.
                        // Continuous movement starts only after a deliberate hold.
                        inputHandler.postDelayed(movement, cursorMode ? 220L : 60L);
                    }
                }
            } else if (event.getAction() == KeyEvent.ACTION_UP) {
                heldDirections &= ~direction;
                if (heldDirections == 0) {
                    movementPosted = false;
                    inputHandler.removeCallbacks(movement);
                }
            }
            return true;
        }
        if (key == KeyEvent.KEYCODE_DPAD_CENTER || key == KeyEvent.KEYCODE_ENTER || key == KeyEvent.KEYCODE_NUMPAD_ENTER) {
            if (event.getAction() == KeyEvent.ACTION_DOWN) {
                if (!centerDown && event.getRepeatCount() == 0) {
                    heldDirections = 0;
                    movementPosted = false;
                    inputHandler.removeCallbacks(movement);
                    centerDown = true;
                    longPressTriggered = false;
                    if (MODE_TV.equals(navigationMode)) hideCursor(); else showCursor();
                    notifyActivity(true);
                    inputHandler.postDelayed(centerLongPress, LONG_PRESS_MS);
                } else if (centerDown && event.isLongPress() && !longPressTriggered) {
                    inputHandler.removeCallbacks(centerLongPress);
                    centerLongPress.run();
                }
            } else if (event.getAction() == KeyEvent.ACTION_UP) {
                inputHandler.removeCallbacks(centerLongPress);
                final boolean shouldClick = centerDown && !longPressTriggered && !event.isCanceled();
                centerDown = false;
                longPressTriggered = false;
                if (shouldClick) { if (MODE_TV.equals(navigationMode)) tapTvFocus(); else tapAtCursor(); }
            }
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    private void showControls() {
        stopInput();
        if (listener != null) listener.onShowControls();
    }

    private int directionFor(int key) {
        if (key == KeyEvent.KEYCODE_DPAD_LEFT) return LEFT;
        if (key == KeyEvent.KEYCODE_DPAD_RIGHT) return RIGHT;
        if (key == KeyEvent.KEYCODE_DPAD_UP) return UP;
        if (key == KeyEvent.KEYCODE_DPAD_DOWN) return DOWN;
        return 0;
    }

    private void ensureCursor() {
        if (!cursorInitialized && getWidth() > 0 && getHeight() > 0) {
            cursorX = getWidth() / 2f;
            cursorY = getHeight() / 2f;
            cursorInitialized = true;
        }
    }

    private void movePointer(float dx, float dy) {
        ensureCursor();
        // The pointer's hotspot can reach every drawable pixel. A visual
        // cursor radius must never reserve an unclickable border around pages.
        float minimumX = 0f;
        float maximumX = Math.max(0f, getWidth() - 1f);
        float minimumY = 0f;
        float maximumY = Math.max(0f, getHeight() - 1f);
        float nextX = cursorX + dx;
        float nextY = cursorY + dy;
        int scrollX = 0;
        int scrollY = 0;
        if (nextX < minimumX) {
            scrollX = Math.round((nextX - minimumX) * 1.8f);
        } else if (nextX > maximumX) {
            scrollX = Math.round((nextX - maximumX) * 1.8f);
        }
        if (nextY < minimumY) {
            scrollY = Math.round(Math.min(-16f * density, (nextY - minimumY) * 2.3f));
        } else if (nextY > maximumY) {
            scrollY = Math.round(Math.max(16f * density, (nextY - maximumY) * 2.3f));
        }
        cursorX = Math.max(minimumX, Math.min(maximumX, nextX));
        cursorY = Math.max(minimumY, Math.min(maximumY, nextY));
        if (scrollX != 0 || scrollY != 0) scrollAtCursor(scrollX, scrollY);
        dispatchHover();
        invalidateNavigationOverlay();
    }

    private void scrollAtCursor(int dx, int dy) {
        queueScroll(dx, dy, false);
    }

    private void queueScroll(int dx, int dy, boolean forcePage) {
        if (dx == 0 && dy == 0) return;
        ensureCursor();
        pendingScrollX += dx; pendingScrollY += dy; pendingScrollForce |= forcePage;
        flushScroll();
    }

    private void flushScroll() {
        if (scrollRequestInFlight || (pendingScrollX == 0 && pendingScrollY == 0) || getWidth() == 0 || getHeight() == 0) return;
        final int dx = pendingScrollX, dy = pendingScrollY, generation = tvInputGeneration;
        final boolean forcePage = pendingScrollForce;
        pendingScrollX = pendingScrollY = 0; pendingScrollForce = false; scrollRequestInFlight = true;
        // Scroll the nearest DOM overflow container, chaining to the page at its
        // boundary. Player wheel handlers cannot consume this remote action.
        String call = tvNavigationScript + "\nwindow.__lanternTvFocusV1 ? window.__lanternTvFocusV1.remoteScroll("
                + (dx / (double) getWidth()) + "," + (dy / (double) getHeight()) + ","
                + (cursorX / getWidth()) + "," + (cursorY / getHeight()) + "," + forcePage + ") : null";
        evaluateJavascript(call, value -> {
            if (generation != tvInputGeneration) return;
            scrollRequestInFlight = false;
            try {
                JSONObject result = new JSONObject(value);
                if (!result.optBoolean("moved") && result.optBoolean("opaque")) nativeWheel(dx, dy);
            } catch (Exception ignored) { nativeWheel(dx, dy); }
            if (MODE_TV.equals(navigationMode)) {
                inputHandler.removeCallbacks(boundsRefresh); inputHandler.post(boundsRefresh);
            }
            if (pendingScrollX != 0 || pendingScrollY != 0) inputHandler.postDelayed(() -> flushScroll(), 32L);
        });
    }

    private void nativeWheel(int dx, int dy) {
        MotionEvent.PointerProperties property = new MotionEvent.PointerProperties();
        property.id = 0;
        property.toolType = MotionEvent.TOOL_TYPE_MOUSE;
        MotionEvent.PointerCoords coordinates = new MotionEvent.PointerCoords();
        coordinates.x = cursorX;
        coordinates.y = cursorY;
        coordinates.setAxisValue(MotionEvent.AXIS_HSCROLL, dx == 0 ? 0 : -Math.signum(dx) * Math.max(1f, Math.abs(dx) / (48f * density)));
        coordinates.setAxisValue(MotionEvent.AXIS_VSCROLL, dy == 0 ? 0 : -Math.signum(dy) * Math.max(1f, Math.abs(dy) / (48f * density)));
        long now = SystemClock.uptimeMillis();
        MotionEvent wheel = MotionEvent.obtain(now, now, MotionEvent.ACTION_SCROLL, 1,
                new MotionEvent.PointerProperties[] { property },
                new MotionEvent.PointerCoords[] { coordinates }, 0, 0, 1f, 1f,
                0, 0, InputDevice.SOURCE_MOUSE, 0);
        try {
            // Chromium routes a wheel event to the scrollable element under the cursor,
            // including overflow panels and frames, instead of only the outer document.
            if (!super.onGenericMotionEvent(wheel)) scrollBy(dx, dy);
        } finally {
            wheel.recycle();
        }
    }

    private void dispatchHover() {
        long now = SystemClock.uptimeMillis();
        MotionEvent event = MotionEvent.obtain(now, now, MotionEvent.ACTION_HOVER_MOVE,
                cursorX, cursorY, 0);
        event.setSource(InputDevice.SOURCE_MOUSE);
        try {
            super.onHoverEvent(event);
        } finally {
            event.recycle();
        }
    }

    private void tapAtCursor() {
        ensureCursor();
        showCursor();
        touchAt(cursorX, cursorY);
        if (!cursorMode) inputHandler.postDelayed(hideTemporaryCursor, 1600L);
    }

    private void touchAt(float x, float y) {
        if (!isFocused()) requestFocus();
        final long now = SystemClock.uptimeMillis();
        MotionEvent down = MotionEvent.obtain(now, now, MotionEvent.ACTION_DOWN,
                x, y, 0);
        MotionEvent up = MotionEvent.obtain(now, now + 32L, MotionEvent.ACTION_UP,
                x, y, 0);
        down.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        up.setSource(InputDevice.SOURCE_TOUCHSCREEN);
        injectingTouch = true;
        try {
            super.onTouchEvent(down);
            super.onTouchEvent(up);
        } finally {
            injectingTouch = false;
            down.recycle();
            up.recycle();
        }
    }

    interface MediaPlayResult { void onResult(boolean touched); }
    void playMediaWithTrustedTouch(MediaPlayResult result) {
        final int generation = pageGeneration;
        evaluateJavascript("window.__lanternTvFocusV1 && window.__lanternTvFocusV1.prepareMediaPlay()", value -> {
            if (generation != pageGeneration || !isShown() || getWidth() <= 0 || getHeight() <= 0) { result.onResult(false); return; }
            try {
                JSONObject point = new JSONObject(value);
                double x = point.getDouble("x"), y = point.getDouble("y");
                if (!point.has("x") || !point.has("y") || x < 0 || x > 1 || y < 0 || y > 1) throw new IllegalArgumentException();
                touchAt((float)(x * getWidth()), (float)(y * getHeight())); result.onResult(true);
            } catch (Exception error) {
                evaluateJavascript("window.__lanternTvFocusV1 && window.__lanternTvFocusV1.cancelMediaPlay()", null);
                result.onResult(false);
            }
        });
    }

    @Override public boolean onTouchEvent(MotionEvent event) {
        if (!injectingTouch && (event.getActionMasked() == MotionEvent.ACTION_DOWN
                || event.getActionMasked() == MotionEvent.ACTION_MOVE)) {
            cursorX = event.getX();
            cursorY = event.getY();
            cursorInitialized = true;
            if (event.isFromSource(InputDevice.SOURCE_MOUSE)) showCursor();
            else hideCursor();
            notifyActivity(true);
        }
        return super.onTouchEvent(event);
    }

    @Override public boolean onGenericMotionEvent(MotionEvent event) {
        if (event.isFromSource(InputDevice.SOURCE_CLASS_POINTER)) {
            if (event.getActionMasked() == MotionEvent.ACTION_HOVER_MOVE
                    || event.getActionMasked() == MotionEvent.ACTION_HOVER_ENTER) {
                cursorX = event.getX();
                cursorY = event.getY();
                cursorInitialized = true;
                showCursor();
                notifyActivity(true);
            }
            if (event.getActionMasked() == MotionEvent.ACTION_SCROLL) notifyActivity(true);
        }
        return super.onGenericMotionEvent(event);
    }

    private void notifyActivity(boolean force) {
        long now = SystemClock.uptimeMillis();
        if (listener != null && (force || now - lastActivityAt >= 350L)) {
            lastActivityAt = now;
            listener.onCursorActivity();
        }
    }

    private void invalidateNavigationOverlay() {
        if (navigationOverlay != null) navigationOverlay.invalidateSelf();
        NavigationOverlayHost host = navigationOverlayHost;
        if (host != null) {
            syncNavigationOverlayGeometry();
            host.invalidate();
        } else {
            scheduleNavigationOverlayHost();
        }
        invalidate();
    }

    @Override protected void onScrollChanged(int x, int y, int oldX, int oldY) {
        super.onScrollChanged(x, y, oldX, oldY);
        invalidateNavigationOverlay();
    }

    private void drawNavigationOverlay(Canvas canvas) {
        ensureCursor();
        if (MODE_TV.equals(navigationMode) && tvFocusVisible && isFocused()) {
            int saved = canvas.save();
            float inset = 3f * density;
            float left = Math.max(inset, tvLeft * getWidth() - inset), top = Math.max(inset, tvTop * getHeight() - inset);
            float right = Math.min(getWidth() - inset, tvRight * getWidth() + inset), bottom = Math.min(getHeight() - inset, tvBottom * getHeight() + inset);
            canvas.drawRoundRect(left, top, right, bottom, 8f * density, 8f * density, tvHalo);
            canvas.drawRoundRect(left, top, right, bottom, 8f * density, 8f * density, tvOutline);
            canvas.restoreToCount(saved);
        }
        if (!cursorVisible || !cursorInitialized) return;
        int saved = canvas.save();
        float radius = (centerDown ? 6f : 7f) * density;
        canvas.drawCircle(cursorX, cursorY, radius + 2f * density, cursorOutline);
        canvas.drawCircle(cursorX, cursorY, radius, cursorFill);
        canvas.drawCircle(cursorX, cursorY, 3f * density, cursorDot);
        canvas.restoreToCount(saved);
    }

    @Override protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
        super.onSizeChanged(width, height, oldWidth, oldHeight);
        if (navigationOverlay != null) navigationOverlay.setBounds(0, 0, width, height);
        tvFocusVisible = false;
        inputHandler.removeCallbacks(boundsRefresh);
        if (MODE_TV.equals(navigationMode)) inputHandler.postDelayed(boundsRefresh, 60);
        if (!cursorInitialized) {
            ensureCursor();
        } else {
            if (oldWidth > 0) cursorX *= width / (float) oldWidth;
            if (oldHeight > 0) cursorY *= height / (float) oldHeight;
            cursorX = Math.max(0f, Math.min(Math.max(0, width - 1), cursorX));
            cursorY = Math.max(0f, Math.min(Math.max(0, height - 1), cursorY));
        }
    }

    @Override protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        ++navigationOverlayGeneration;
        navigationOverlayAttachPosted = false;
        scheduleNavigationOverlayHost();
    }

    @Override protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
        super.onLayout(changed, left, top, right, bottom);
        if (changed) syncNavigationOverlayGeometry();
    }

    @Override protected void onVisibilityChanged(View changedView, int visibility) {
        super.onVisibilityChanged(changedView, visibility);
        if (navigationOverlayHost != null) {
            syncNavigationOverlayGeometry();
            navigationOverlayHost.invalidate();
        }
    }

    @Override protected void onFocusChanged(boolean gainFocus, int direction, Rect oldRect) {
        super.onFocusChanged(gainFocus, direction, oldRect);
        if (!gainFocus) stopInput();
        else if (MODE_TV.equals(navigationMode)) { inputHandler.removeCallbacks(boundsRefresh); inputHandler.post(boundsRefresh); }
        invalidateNavigationOverlay();
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (!hasFocus) stopInput();
        else if (MODE_TV.equals(navigationMode)) { inputHandler.removeCallbacks(boundsRefresh); inputHandler.post(boundsRefresh); }
    }

    @Override public void onPause() {
        if (pausingLifecycle) return;
        pausingLifecycle = true;
        // Dismiss callbacks can reenter. Always reach the remaining cleanup
        // and native lifecycle; preserve normal Java finally error propagation.
        try {
            try { nativeControls.dismiss(); }
            finally {
                try { stopInput(); } finally { super.onPause(); }
            }
        } finally { pausingLifecycle = false; }
    }

    @Override protected void onDetachedFromWindow() {
        if (detachingLifecycle) return;
        detachingLifecycle = true;
        try {
            try { detachNavigationOverlayHost(); }
            finally {
                try { nativeControls.dismiss(); }
                finally {
                    try { stopInput(); } finally { super.onDetachedFromWindow(); }
                }
            }
        } finally { detachingLifecycle = false; }
    }
}
