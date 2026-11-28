package com.lantern.tvbrowser;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Rect;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.AttributeSet;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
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

    private final Runnable boundsRefresh = new Runnable() {
        @Override public void run() {
            if (!MODE_TV.equals(navigationMode) || !hasWindowFocus() || !isShown()) return;
            final int generation = tvInputGeneration;
            evaluateJavascript("window.__lanternTvFocusV1 ? window.__lanternTvFocusV1.bounds() : null", value -> {
                if (generation != tvInputGeneration) return;
                updateTvBounds(value);
                inputHandler.removeCallbacks(this);
                inputHandler.postDelayed(this, 220L);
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
            final float distance = density * (5f + acceleration * 14f) * frameScale;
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
        tvOutline.setColor(Color.rgb(94, 224, 188));
        setFocusable(true);
        setFocusableInTouchMode(true);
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
                "\nif(window.__lanternTvFocusV1)window.__lanternTvFocusV1.setEnabled(true);", null);
        else evaluateJavascript("if(window.__lanternTvFocusV1)window.__lanternTvFocusV1.setEnabled(false);", null);
        inputHandler.removeCallbacks(boundsRefresh);
        if (MODE_TV.equals(navigationMode)) inputHandler.postDelayed(boundsRefresh, 220L);
    }

    private void moveTvFocus(int direction) {
        String name = direction == LEFT ? "left" : direction == RIGHT ? "right" : direction == UP ? "up" : "down";
        final int generation = tvInputGeneration;
        evaluateJavascript(tvNavigationScript + "\n(function(){if(window.__lanternTvFocusV1){window.__lanternTvFocusV1.setEnabled(true);window.__lanternTvFocusV1.move('" + name + "');return window.__lanternTvFocusV1.bounds();}return null;})()",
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
        invalidate();
    }

    public void onPageLoading() { stopInput(); tvFocusVisible = false; invalidate(); }

    private void tapTvFocus() {
        final int generation = tvInputGeneration;
        evaluateJavascript("window.__lanternTvFocusV1 ? window.__lanternTvFocusV1.point() : null", value -> {
            if (generation != tvInputGeneration || !MODE_TV.equals(navigationMode) || !hasWindowFocus() || !isShown()) return;
            try {
                JSONObject point = new JSONObject(value);
                float x = (float) point.getDouble("x"), y = (float) point.getDouble("y");
                if (x >= 0 && x <= 1 && y >= 0 && y <= 1) touchAt(x * getWidth(), y * getHeight());
            } catch (Exception ignored) { moveTvFocus(DOWN); }
        });
    }

    public void showCursor() {
        ensureCursor();
        cursorVisible = true;
        inputHandler.removeCallbacks(hideTemporaryCursor);
        invalidate();
    }

    public void hideCursor() {
        cursorVisible = false;
        inputHandler.removeCallbacks(hideTemporaryCursor);
        invalidate();
    }

    public void resetCursorPosition() {
        cursorInitialized = false;
        ensureCursor();
        invalidate();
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
        if (direction != 0) queueScroll(0, Math.round(getHeight() * 0.72f) * (direction < 0 ? -1 : 1), true);
        notifyActivity(true);
    }

    @Override public boolean dispatchKeyEvent(KeyEvent event) {
        final int key = event.getKeyCode();
        if (key == KeyEvent.KEYCODE_PAGE_DOWN || key == KeyEvent.KEYCODE_PAGE_UP
                || key == KeyEvent.KEYCODE_CHANNEL_DOWN || key == KeyEvent.KEYCODE_CHANNEL_UP) {
            if (event.getAction() == KeyEvent.ACTION_DOWN) scrollPage(
                    key == KeyEvent.KEYCODE_PAGE_DOWN || key == KeyEvent.KEYCODE_CHANNEL_DOWN ? 1 : -1);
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
                    if (cursorMode) movePointer(sx * density * 26f, sy * density * 26f);
                    else scrollAtCursor(Math.round(sx * density * 85f), Math.round(sy * density * 85f));
                    notifyActivity(true);
                    if (!movementPosted) {
                        movementPosted = true;
                        inputHandler.postDelayed(movement, 60L);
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
        if (key == KeyEvent.KEYCODE_DPAD_CENTER) {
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
        float marginX = Math.min(24f * density, getWidth() / 4f);
        float marginY = Math.min(24f * density, getHeight() / 4f);
        float minimumX = marginX;
        float maximumX = Math.max(minimumX, getWidth() - marginX);
        float minimumY = marginY;
        float maximumY = Math.max(minimumY, getHeight() - marginY);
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
        invalidate();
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

    @Override public boolean onTouchEvent(MotionEvent event) {
        if (!injectingTouch && (event.getActionMasked() == MotionEvent.ACTION_DOWN
                || event.getActionMasked() == MotionEvent.ACTION_MOVE)) {
            cursorX = event.getX();
            cursorY = event.getY();
            cursorInitialized = true;
            if (event.isFromSource(InputDevice.SOURCE_MOUSE)) showCursor();
            else hideCursor();
            notifyActivity(false);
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
                notifyActivity(false);
            }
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

    @Override protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        ensureCursor();
        if (MODE_TV.equals(navigationMode) && tvFocusVisible) {
            int saved = canvas.save();
            canvas.translate(getScrollX(), getScrollY());
            float inset = 3f * density;
            canvas.drawRoundRect(Math.max(inset, tvLeft * getWidth() - inset),
                    Math.max(inset, tvTop * getHeight() - inset),
                    Math.min(getWidth() - inset, tvRight * getWidth() + inset),
                    Math.min(getHeight() - inset, tvBottom * getHeight() + inset),
                    5f * density, 5f * density, tvOutline);
            canvas.restoreToCount(saved);
        }
        if (!cursorVisible || !cursorInitialized) return;
        int saved = canvas.save();
        // View's drawing canvas has already been translated by its scroll offset.
        canvas.translate(getScrollX(), getScrollY());
        float radius = (centerDown ? 8f : 9.5f) * density;
        canvas.drawCircle(cursorX, cursorY, radius + 2f * density, cursorOutline);
        canvas.drawCircle(cursorX, cursorY, radius, cursorFill);
        canvas.drawCircle(cursorX, cursorY, 3f * density, cursorDot);
        canvas.restoreToCount(saved);
    }

    @Override protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
        super.onSizeChanged(width, height, oldWidth, oldHeight);
        if (!cursorInitialized) {
            ensureCursor();
        } else {
            if (oldWidth > 0) cursorX *= width / (float) oldWidth;
            if (oldHeight > 0) cursorY *= height / (float) oldHeight;
            cursorX = Math.max(0f, Math.min(width, cursorX));
            cursorY = Math.max(0f, Math.min(height, cursorY));
        }
    }

    @Override protected void onFocusChanged(boolean gainFocus, int direction, Rect oldRect) {
        super.onFocusChanged(gainFocus, direction, oldRect);
        if (!gainFocus) stopInput();
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (!hasFocus) stopInput();
        else if (MODE_TV.equals(navigationMode)) { inputHandler.removeCallbacks(boundsRefresh); inputHandler.post(boundsRefresh); }
    }

    @Override public void onPause() {
        stopInput();
        super.onPause();
    }

    @Override protected void onDetachedFromWindow() {
        stopInput();
        super.onDetachedFromWindow();
    }
}
