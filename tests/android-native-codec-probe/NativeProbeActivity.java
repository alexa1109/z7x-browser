package com.lantern.nativecodecprobe;

import android.app.Activity;
import android.graphics.SurfaceTexture;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.media.MediaCodecInfo;
import android.media.MediaCodecList;
import android.opengl.EGL14;
import android.opengl.EGLConfig;
import android.opengl.EGLContext;
import android.opengl.EGLDisplay;
import android.opengl.EGLSurface;
import android.opengl.GLES11Ext;
import android.opengl.GLES20;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Process;
import android.view.Surface;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.ByteBuffer;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

/** Disposable framework-only probe. Never reads production storage or settings. */
public final class NativeProbeActivity extends Activity {
    private static final String VENDOR = "OMX.MS.AVC.Decoder";
    private static final String GOOGLE = "OMX.google.h264.decoder";
    private static final int MAX_MEDIA_BYTES = 32 * 1024 * 1024;
    private volatile boolean cancelled;
    private boolean startedByButton;
    private boolean loopEnabled;
    private String endpoint, mode, codecName, expectedHash;
    private int expectedBytes, sequence;
    private TextView status;
    private final Object eglLock = new Object();
    private EGLDisplay sharedDisplay = EGL14.EGL_NO_DISPLAY;
    private int displayUsers;

    private EGLDisplay acquireDisplay() {
        synchronized (eglLock) {
            if (displayUsers == 0) {
                sharedDisplay = EGL14.eglGetDisplay(EGL14.EGL_DEFAULT_DISPLAY); int[] version = new int[2];
                if (sharedDisplay == EGL14.EGL_NO_DISPLAY || !EGL14.eglInitialize(sharedDisplay, version, 0, version, 1))
                    throw new IllegalStateException();
            }
            displayUsers++; return sharedDisplay;
        }
    }
    private void releaseDisplay() {
        synchronized (eglLock) {
            if (--displayUsers == 0) {
                if (!EGL14.eglTerminate(sharedDisplay)) throw new IllegalStateException();
                sharedDisplay = EGL14.EGL_NO_DISPLAY;
            }
        }
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        endpoint = getIntent().getStringExtra("endpoint");
        mode = getIntent().getStringExtra("codec");
        expectedHash = getIntent().getStringExtra("media_sha256");
        expectedBytes = getIntent().getIntExtra("media_bytes", 0);
        loopEnabled = getIntent().getBooleanExtra("loop", true);
        boolean valid = endpoint != null && endpoint.matches("http://127\\.0\\.0\\.1:[0-9]{1,5}/[0-9a-f]{32}/")
                && ("vendor".equals(mode) || "google".equals(mode))
                && expectedHash != null && expectedHash.matches("[0-9a-f]{64}")
                && expectedBytes > 0 && expectedBytes <= MAX_MEDIA_BYTES;
        codecName = "google".equals(mode) ? GOOGLE : VENDOR;
        LinearLayout layout = new LinearLayout(this); layout.setOrientation(LinearLayout.VERTICAL);
        status = new TextView(this); status.setText(valid ? "Native codec QA ready: " + codecName : "QA arguments rejected");
        layout.addView(status);
        Button start = new Button(this); start.setAllCaps(false); start.setText("QA Start native ladder"); start.setEnabled(valid);
        start.setOnClickListener(v -> {
            if (startedByButton) return;
            startedByButton = true; start.setEnabled(false);
            new Thread(this::runLadder, "qa-native-orchestrator").start();
        });
        layout.addView(start); setContentView(layout);
    }

    private void display(String text) { runOnUiThread(() -> status.setText(text)); }
    private static String errorKind(Throwable error) {
        return error instanceof MediaCodec.CodecException ? "codec_exception"
                : error instanceof java.io.IOException ? "io"
                : error instanceof IllegalStateException ? "illegal_state"
                : error instanceof IllegalArgumentException ? "illegal_argument"
                : error instanceof InterruptedException ? "interrupted" : "other";
    }
    private static String sha256(String value) throws Exception {
        StringBuilder out = new StringBuilder();
        for (byte item : MessageDigest.getInstance("SHA-256").digest(value.getBytes("UTF-8")))
            out.append(String.format(java.util.Locale.US, "%02x", item & 255));
        return out.toString();
    }
    private JSONObject codecInventory() throws Exception {
        JSONObject value = new JSONObject(); JSONArray names = new JSONArray();
        boolean vendor = false, google = false; int count = 0;
        for (MediaCodecInfo info : new MediaCodecList(MediaCodecList.REGULAR_CODECS).getCodecInfos()) {
            if (info.isEncoder()) continue;
            boolean avc = false;
            for (String type : info.getSupportedTypes()) avc |= "video/avc".equalsIgnoreCase(type);
            if (!avc) continue;
            if (++count > 128) throw new IllegalStateException();
            String name = info.getName(); JSONObject item = new JSONObject();
            if (VENDOR.equalsIgnoreCase(name)) { vendor = true; put(item, "kind", "vendor"); }
            else if (GOOGLE.equalsIgnoreCase(name)) { google = true; put(item, "kind", "google"); }
            else { put(item, "kind", "other"); put(item, "nameSha256", sha256(name)); }
            names.put(item);
        }
        put(value, "vendorAvailable", vendor); put(value, "googleAvailable", google);
        put(value, "selectedAvailable", "vendor".equals(mode) ? vendor : google);
        put(value, "avcDecoderCount", count); put(value, "avcDecoders", names); return value;
    }
    private static void put(JSONObject object, String key, Object value) {
        try { object.put(key, value); } catch (Exception ignored) { }
    }
    private void post(JSONObject value) {
        put(value, "sequence", ++sequence); put(value, "pid", Process.myPid());
        put(value, "codec", mode); put(value, "codecName", codecName);
        HttpURLConnection connection = null;
        try {
            byte[] data = value.toString().getBytes("UTF-8");
            connection = (HttpURLConnection) new URL(endpoint + "metrics").openConnection();
            connection.setConnectTimeout(3000); connection.setReadTimeout(3000);
            connection.setRequestMethod("POST"); connection.setDoOutput(true);
            connection.setFixedLengthStreamingMode(data.length); connection.setRequestProperty("Content-Type", "application/json");
            try (OutputStream output = connection.getOutputStream()) { output.write(data); }
            connection.getResponseCode();
        } catch (Exception ignored) { } finally { if (connection != null) connection.disconnect(); }
    }
    private File download() throws Exception {
        File file = new File(getCacheDir(), "owned-native-fixture.mp4");
        HttpURLConnection connection = (HttpURLConnection) new URL(endpoint + "media.mp4").openConnection();
        connection.setConnectTimeout(5000); connection.setReadTimeout(5000);
        connection.setInstanceFollowRedirects(false);
        MessageDigest digest = MessageDigest.getInstance("SHA-256"); int size = 0;
        try {
            if (connection.getResponseCode() != 200) throw new IllegalArgumentException();
            try (InputStream input = connection.getInputStream(); FileOutputStream output = new FileOutputStream(file)) {
                byte[] buffer = new byte[8192]; int length;
                while ((length = input.read(buffer)) != -1) {
                    size += length; if (size > expectedBytes) throw new IllegalArgumentException();
                    output.write(buffer, 0, length); digest.update(buffer, 0, length);
                }
            }
            StringBuilder hash = new StringBuilder();
            for (byte value : digest.digest()) hash.append(String.format(java.util.Locale.US, "%02x", value & 255));
            if (size != expectedBytes || !expectedHash.equals(hash.toString())) throw new IllegalArgumentException();
            return file;
        } finally { connection.disconnect(); }
    }

    private void runLadder() {
        JSONObject result = new JSONObject(); JSONArray stages = new JSONArray();
        ArrayList<Player> players = new ArrayList<>(); Player fresh = null;
        File file = new File(getCacheDir(), "owned-native-fixture.mp4"); boolean passed = true;
        put(result, "kind", "final"); put(result, "mediaSha256", expectedHash);
        put(result, "mediaBytes", expectedBytes); put(result, "startedByButton", startedByButton);
        put(result, "loopEnabled", loopEnabled);
        put(result, "runError", "none");
        put(result, "codecInventoryStatus", "failed");
        try {
            JSONObject inventory = codecInventory(); put(result, "codecInventory", inventory);
            put(result, "codecInventoryStatus", "observed");
            if (!inventory.optBoolean("selectedAvailable")) { put(result, "runError", "unsupported"); passed = false; return; }
            file = download();
            int[] counts = {1, 3, 4}; String[] labels = {"one", "three", "four"};
            for (int index = 0; index < counts.length; index++) {
                if (cancelled) throw new InterruptedException();
                while (players.size() < counts[index]) {
                    Player player = new Player(players.size(), file); players.add(player); player.start();
                }
                JSONObject stage = measure(labels[index], players); stages.put(stage);
                passed &= stage.optBoolean("passed");
            }
            stopAll(players);
            JSONArray released = snapshots(players); boolean allReleased = allReleased(players);
            put(result, "released", released); put(result, "releaseAllPassed", allReleased); passed &= allReleased;
            if (allReleased && !cancelled) {
                fresh = new Player(4, file); fresh.start();
                ArrayList<Player> single = new ArrayList<>(); single.add(fresh);
                JSONObject stage = measure("fresh", single); put(result, "fresh", stage); passed &= stage.optBoolean("passed");
            } else { put(result, "freshSkipped", "release_failed"); passed = false; }
        } catch (InterruptedException error) { put(result, "runError", "cancelled"); passed = false; }
          catch (Exception error) { put(result, "runError", "orchestration_failed"); passed = false; }
        finally {
            stopAll(players);
            if (fresh != null) { fresh.requestStop(); fresh.awaitStop(); put(result, "freshReleased", fresh.snapshot()); passed &= fresh.released; }
            for (Player player : players) passed &= player.released && !player.stopFailed && "none".equals(player.errorType);
            if (fresh != null) passed &= !fresh.stopFailed && "none".equals(fresh.errorType);
            put(result, "stages", stages); put(result, "cancelled", cancelled);
            if (!result.has("released")) { put(result, "released", snapshots(players)); put(result, "releaseAllPassed", allReleased(players)); }
            boolean deleted = !file.exists() || file.delete(); put(result, "cacheDeleted", deleted);
            put(result, "passed", passed && stages.length() == 3 && !cancelled && deleted);
            post(result); display("unsupported".equals(result.optString("runError")) ? "QA selected codec UNSUPPORTED"
                    : result.optBoolean("passed") ? "QA native ladder PASS" : "QA native ladder FAIL");
        }
    }
    private JSONObject measure(String label, ArrayList<Player> players) throws InterruptedException {
        display("QA native stage " + label);
        JSONObject progress = new JSONObject(); put(progress, "kind", "progress"); put(progress, "label", label); post(progress);
        long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(8);
        while (System.nanoTime() < deadline && !cancelled) {
            boolean ready = true;
            for (Player player : players) ready &= player.outputFrames >= 3 || !"none".equals(player.errorType);
            if (ready) break; Thread.sleep(30);
        }
        JSONArray before = snapshots(players);
        long start = System.nanoTime();
        while (System.nanoTime() - start < TimeUnit.SECONDS.toNanos(3) && !cancelled) Thread.sleep(30);
        JSONArray after = snapshots(players); boolean passed = !cancelled;
        for (int index = 0; index < players.size(); index++) {
            JSONObject a = before.optJSONObject(index), b = after.optJSONObject(index);
            passed &= b.optBoolean("started") && b.optBoolean("threadAlive") && "none".equals(b.optString("errorType"))
                    && b.optBoolean("glThreadAlive") && b.optBoolean("glInitialized")
                    && "none".equals(b.optString("glErrorType")) && b.optLong("glTicks") > a.optLong("glTicks")
                    && b.optLong("glLastTickAgeMs") >= 0 && b.optLong("glLastTickAgeMs") <= 1000
                    && (loopEnabled || (!a.optBoolean("inputEos") && !b.optBoolean("inputEos")
                        && !a.optBoolean("outputEos") && !b.optBoolean("outputEos")
                        && a.optLong("seekCount") == 0 && b.optLong("seekCount") == 0))
                    && b.optLong("inputFrames") > a.optLong("inputFrames")
                    && b.optLong("outputFrames") >= a.optLong("outputFrames") + 5
                    && b.optLong("outputPtsUs") >= a.optLong("outputPtsUs") + 500000
                    && b.optLong("consumedFrames") >= a.optLong("consumedFrames") + 3
                    && b.optLong("consumedPtsNs") >= a.optLong("consumedPtsNs") + 500000000L;
        }
        JSONObject value = new JSONObject(); put(value, "label", label); put(value, "count", players.size());
        put(value, "before", before); put(value, "after", after); put(value, "passed", passed); return value;
    }
    private JSONArray snapshots(ArrayList<Player> players) {
        JSONArray values = new JSONArray(); for (Player player : players) values.put(player.snapshot()); return values;
    }
    private boolean allReleased(ArrayList<Player> players) {
        for (Player player : players) if (!player.released) return false; return true;
    }
    private void stopAll(ArrayList<Player> players) {
        for (Player player : players) player.requestStop();
        for (Player player : players) player.awaitStop();
    }
    @Override public void onDestroy() { cancelled = true; super.onDestroy(); }

    private final class Player extends Thread {
        final int id; final File file; volatile boolean running = true, started, released, stopFailed;
        volatile long inputFrames, outputFrames, consumedFrames, inputPtsUs = -1, outputPtsUs = -1, consumedPtsNs = -1;
        volatile long durationUs, seekCount; volatile boolean inputEos, outputEos;
        volatile String errorType = "none", errorStage = "none", diagnostic = "none";
        volatile int errorCode; volatile boolean recoverable, transientError;
        volatile String stage = "extractor"; Consumer consumer;
        Player(int id, File file) { super("qa-native-decoder-" + id); this.id = id; this.file = file; }
        void fail(Throwable error, String where) {
            synchronized (this) {
                if (!"none".equals(errorType)) return;
                errorStage = where;
                if (error instanceof MediaCodec.CodecException) {
                    MediaCodec.CodecException codecError = (MediaCodec.CodecException) error;
                    errorCode = codecError.getErrorCode(); recoverable = codecError.isRecoverable(); transientError = codecError.isTransient();
                    String raw = codecError.getDiagnosticInfo();
                    diagnostic = raw == null ? "none" : raw.matches("android\\.media\\.MediaCodec\\.error_neg_[0-9]+") ? "android_codec_error_negative"
                            : raw.matches("android\\.media\\.MediaCodec\\.error_[0-9]+") ? "android_codec_error_positive" : "other";
                    errorType = "codec_exception";
                } else errorType = errorKind(error);
                running = false;
            }
        }
        public void run() {
            MediaExtractor extractor = null; MediaCodec codec = null; boolean cleanupOK = true;
            try {
                extractor = new MediaExtractor(); extractor.setDataSource(file.getAbsolutePath());
                MediaFormat format = null;
                for (int index = 0; index < extractor.getTrackCount(); index++) {
                    MediaFormat candidate = extractor.getTrackFormat(index);
                    if ("video/avc".equals(candidate.getString(MediaFormat.KEY_MIME))) { format = candidate; extractor.selectTrack(index); break; }
                }
                if (format == null || format.getInteger(MediaFormat.KEY_WIDTH) != 320
                        || format.getInteger(MediaFormat.KEY_HEIGHT) != 180) throw new IllegalArgumentException();
                long duration = format.getLong(MediaFormat.KEY_DURATION); if (duration <= 0) throw new IllegalArgumentException();
                durationUs = duration;
                stage = "gl_init"; consumer = new Consumer(this); consumer.open();
                stage = "create"; codec = MediaCodec.createByCodecName(codecName);
                stage = "configure"; codec.configure(format, consumer.surface, null, 0);
                stage = "start"; codec.start(); started = true;
                MediaCodec.BufferInfo info = new MediaCodec.BufferInfo(); long epoch = 0, base = System.nanoTime();
                while (running && !cancelled) {
                    stage = "dequeue_input"; int input = inputEos ? -1 : codec.dequeueInputBuffer(1000);
                    if (input >= 0) {
                        ByteBuffer buffer = codec.getInputBuffer(input); if (buffer == null) throw new IllegalStateException(); buffer.clear();
                        int size = extractor.readSampleData(buffer, 0);
                        if (size < 0 && loopEnabled) {
                            extractor.seekTo(0, MediaExtractor.SEEK_TO_CLOSEST_SYNC); seekCount++; epoch += duration; size = extractor.readSampleData(buffer, 0);
                        }
                        if (size < 0) {
                            if (loopEnabled) throw new IllegalStateException();
                            inputEos = true; codec.queueInputBuffer(input, 0, 0, Math.max(0, inputPtsUs + 1), MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                        } else {
                            inputPtsUs = epoch + extractor.getSampleTime(); codec.queueInputBuffer(input, 0, size, inputPtsUs, 0);
                            inputFrames++; extractor.advance();
                        }
                    }
                    stage = "dequeue_output"; int output = codec.dequeueOutputBuffer(info, 1000);
                    if (output >= 0) {
                        boolean eos = (info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0;
                        boolean frame = !eos && (info.flags & MediaCodec.BUFFER_FLAG_CODEC_CONFIG) == 0;
                        long target = base + TimeUnit.MICROSECONDS.toNanos(info.presentationTimeUs);
                        while (running && !cancelled && System.nanoTime() < target) Thread.sleep(2);
                        stage = "render"; codec.releaseOutputBuffer(output, frame && running && !cancelled);
                        if (frame && running && !cancelled) { outputPtsUs = info.presentationTimeUs; outputFrames++; }
                        if (eos) { outputEos = true; running = false; }
                    }
                }
            } catch (Throwable error) { fail(error, stage); }
            finally {
                if (codec != null) {
                    if (started) try { stage = "stop"; codec.stop(); } catch (Throwable error) { stopFailed = true; fail(error, "stop"); }
                    try { stage = "release"; codec.release(); } catch (Throwable error) { fail(error, "release"); cleanupOK = false; }
                }
                if (extractor != null) try { stage = "extractor_release"; extractor.release(); } catch (Throwable error) { fail(error, "extractor_release"); cleanupOK = false; }
                if (consumer != null) { stage = "gl_release"; cleanupOK &= consumer.close(); }
                released = cleanupOK; running = false;
            }
        }
        void requestStop() { running = false; }
        void awaitStop() { try { join(7000); } catch (InterruptedException ignored) { Thread.currentThread().interrupt(); } if (isAlive()) released = false; }
        JSONObject snapshot() {
            JSONObject value = new JSONObject(); put(value, "id", id); put(value, "inputFrames", inputFrames);
            put(value, "outputFrames", outputFrames); put(value, "consumedFrames", consumedFrames);
            put(value, "inputPtsUs", inputPtsUs); put(value, "outputPtsUs", outputPtsUs); put(value, "consumedPtsNs", consumedPtsNs);
            put(value, "durationUs", durationUs); put(value, "seekCount", seekCount);
            put(value, "inputEos", inputEos); put(value, "outputEos", outputEos); put(value, "loopEnabled", loopEnabled);
            Consumer gl = consumer;
            put(value, "glTicks", gl == null ? 0 : gl.ticks);
            put(value, "glCallbacks", gl == null ? 0 : gl.callbacks);
            put(value, "glPolls", gl == null ? 0 : gl.polls);
            put(value, "glLastTickAgeMs", gl == null || gl.lastTickNs == 0 ? -1 : TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - gl.lastTickNs));
            put(value, "glThreadAlive", gl != null && gl.thread.isAlive());
            put(value, "glInitialized", gl != null && gl.initialized);
            put(value, "glClosed", gl != null && gl.closed);
            put(value, "glErrorType", gl == null ? "none" : gl.errorType);
            put(value, "glErrorStage", gl == null ? "none" : gl.errorStage);
            put(value, "eglError", gl == null ? 0 : gl.eglError);
            put(value, "glesError", gl == null ? 0 : gl.glesError);
            put(value, "started", started); put(value, "threadAlive", isAlive()); put(value, "released", released);
            put(value, "stopFailed", stopFailed);
            put(value, "codecStage", stage);
            put(value, "errorType", errorType); put(value, "errorStage", errorStage); put(value, "errorCode", errorCode);
            put(value, "diagnostic", diagnostic); put(value, "recoverable", recoverable); put(value, "transient", transientError); return value;
        }
    }

    /** Every player has a live EGL consumer; the surface is never left unconsumed. */
    private final class Consumer {
        final Player owner; final HandlerThread thread; Handler handler;
        volatile Surface surface; SurfaceTexture texture; int textureId;
        EGLDisplay display = EGL14.EGL_NO_DISPLAY; EGLContext context = EGL14.EGL_NO_CONTEXT; EGLSurface pbuffer = EGL14.EGL_NO_SURFACE;
        volatile boolean closed, initialized, releaseOK; boolean displayRegistered; final CountDownLatch ready = new CountDownLatch(1);
        volatile long ticks, callbacks, polls, lastTickNs;
        volatile String errorType = "none", errorStage = "none"; volatile int eglError, glesError;
        Consumer(Player owner) { this.owner = owner; thread = new HandlerThread("qa-native-gl-" + owner.id); }
        void open() throws Exception {
            thread.start(); handler = new Handler(thread.getLooper());
            handler.post(() -> {
                try {
                    display = acquireDisplay(); displayRegistered = true;
                    int[] attributes = {EGL14.EGL_RED_SIZE, 8, EGL14.EGL_GREEN_SIZE, 8, EGL14.EGL_BLUE_SIZE, 8,
                            EGL14.EGL_RENDERABLE_TYPE, EGL14.EGL_OPENGL_ES2_BIT, EGL14.EGL_SURFACE_TYPE, EGL14.EGL_PBUFFER_BIT, EGL14.EGL_NONE};
                    EGLConfig[] configs = new EGLConfig[1]; int[] count = new int[1];
                    if (!EGL14.eglChooseConfig(display, attributes, 0, configs, 0, 1, count, 0) || count[0] < 1) throw new IllegalStateException();
                    context = EGL14.eglCreateContext(display, configs[0], EGL14.EGL_NO_CONTEXT, new int[]{EGL14.EGL_CONTEXT_CLIENT_VERSION, 2, EGL14.EGL_NONE}, 0);
                    pbuffer = EGL14.eglCreatePbufferSurface(display, configs[0], new int[]{EGL14.EGL_WIDTH, 320, EGL14.EGL_HEIGHT, 180, EGL14.EGL_NONE}, 0);
                    if (context == EGL14.EGL_NO_CONTEXT || pbuffer == EGL14.EGL_NO_SURFACE || !EGL14.eglMakeCurrent(display, pbuffer, pbuffer, context)) throw new IllegalStateException();
                    int[] names = new int[1]; GLES20.glGenTextures(1, names, 0); textureId = names[0];
                    GLES20.glBindTexture(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, textureId);
                    GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MIN_FILTER, GLES20.GL_LINEAR);
                    GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_MAG_FILTER, GLES20.GL_LINEAR);
                    GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_S, GLES20.GL_CLAMP_TO_EDGE);
                    GLES20.glTexParameteri(GLES11Ext.GL_TEXTURE_EXTERNAL_OES, GLES20.GL_TEXTURE_WRAP_T, GLES20.GL_CLAMP_TO_EDGE);
                    checkGl(); if (textureId == 0) throw new IllegalStateException();
                    texture = new SurfaceTexture(textureId); texture.setDefaultBufferSize(320, 180); surface = new Surface(texture);
                    texture.setOnFrameAvailableListener(ignored -> { callbacks++; consume(); }, handler); initialized = true;
                    handler.post(new Runnable() { public void run() { if (!closed) { polls++; consume(); handler.postDelayed(this, 16); } } });
                } catch (Throwable error) { fail(error, "gl_init"); } finally { ready.countDown(); }
            });
            if (!ready.await(5, TimeUnit.SECONDS) || !initialized) throw new IllegalStateException();
        }
        void consume() {
            if (closed || !initialized) return;
            ticks++; lastTickNs = System.nanoTime();
            try {
                texture.updateTexImage(); GLES20.glFlush();
                checkGl();
                long timestamp = texture.getTimestamp();
                if (timestamp > 0 && timestamp != owner.consumedPtsNs) { owner.consumedPtsNs = timestamp; owner.consumedFrames++; }
            } catch (Throwable error) { fail(error, "gl_consume"); }
        }
        void fail(Throwable error, String where) {
            if ("none".equals(errorType)) {
                errorType = errorKind(error); errorStage = where;
                eglError = EGL14.eglGetError(); if (glesError == 0) glesError = GLES20.glGetError();
            }
            owner.fail(error, where);
        }
        void checkGl() {
            int code = GLES20.glGetError();
            if (code != GLES20.GL_NO_ERROR) { glesError = code; throw new IllegalStateException(); }
        }
        boolean releaseStep(Runnable action) {
            try { action.run(); return true; }
            catch (Throwable error) { fail(error, "gl_release"); return false; }
        }
        boolean close() {
            closed = true; if (handler == null) return true; final CountDownLatch done = new CountDownLatch(1);
            handler.post(() -> {
                boolean ok = true;
                try {
                    ok &= releaseStep(() -> handler.removeCallbacksAndMessages(null));
                    ok &= releaseStep(() -> { if (surface != null) surface.release(); });
                    ok &= releaseStep(() -> { if (texture != null) texture.release(); });
                    ok &= releaseStep(() -> {
                        if (textureId != 0) GLES20.glDeleteTextures(1, new int[]{textureId}, 0);
                        checkGl();
                    });
                    if (display != EGL14.EGL_NO_DISPLAY) {
                        ok &= releaseStep(() -> {
                            if (!EGL14.eglMakeCurrent(display, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_SURFACE, EGL14.EGL_NO_CONTEXT)) throw new IllegalStateException();
                        });
                        ok &= releaseStep(() -> {
                            if (pbuffer != EGL14.EGL_NO_SURFACE && !EGL14.eglDestroySurface(display, pbuffer)) throw new IllegalStateException();
                        });
                        ok &= releaseStep(() -> {
                            if (context != EGL14.EGL_NO_CONTEXT && !EGL14.eglDestroyContext(display, context)) throw new IllegalStateException();
                        });
                        ok &= releaseStep(() -> { if (displayRegistered) { releaseDisplay(); displayRegistered = false; } });
                    }
                    ok &= releaseStep(() -> { if (!EGL14.eglReleaseThread()) throw new IllegalStateException(); });
                } finally {
                    ok &= releaseStep(() -> { if (!thread.quitSafely()) throw new IllegalStateException(); });
                    releaseOK = ok; done.countDown();
                }
            });
            try { if (!done.await(5, TimeUnit.SECONDS)) return false; thread.join(1000); } catch (InterruptedException error) { Thread.currentThread().interrupt(); return false; }
            return releaseOK && !thread.isAlive();
        }
    }
}
