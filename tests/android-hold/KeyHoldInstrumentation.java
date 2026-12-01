package com.lantern.tvbrowser.keyholdqa;

import android.app.Activity;
import android.app.Instrumentation;
import android.accessibilityservice.AccessibilityServiceInfo;
import android.content.Intent;
import android.graphics.Bitmap;
import android.net.Uri;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.accessibility.AccessibilityWindowInfo;
import android.webkit.WebView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

/** Fixture-only QA: same-signature instrumentation, no production test hooks. */
public final class KeyHoldInstrumentation extends Instrumentation {
    private Bundle args;
    private Activity activity;
    private WebView web;
    private File output;
    private volatile long downTime;
    private volatile int heldKey = -1;
    private HoldObserver holdObserver;
    private final JSONObject report = new JSONObject();

    @Override public void onCreate(Bundle arguments) {
        args = arguments == null ? new Bundle() : arguments;
        super.onCreate(arguments); start();
    }

    @Override public void onStart() {
        Bundle result = new Bundle(); boolean passed = false;
        try {
            if (!"true".equals(args.getString("fixture_ack"))) throw new Exception("fixture_ack=true required; instrumentation restarts target process");
            Uri uri = Uri.parse(args.getString("fixture_url", ""));
            if (!("http".equals(uri.getScheme()) || "https".equals(uri.getScheme())) || uri.getHost() == null
                    || !"/key-hold-fixture.html".equals(uri.getPath()) || uri.getQuery() != null || uri.getFragment() != null || uri.getUserInfo() != null)
                throw new Exception("fixture_url must be a controlled /key-hold-fixture.html URL without credentials, query or fragment");
            int hold = number("hold_ms", 600, 550, 900);
            int settle = number("settle_ms", 350, 200, 3000);
            int wait = number("load_timeout_ms", 20000, 3000, 60000);
            String centerOption=args.getString("center_hold","false");
            if(!"true".equals(centerOption) && !"false".equals(centerOption))throw new Exception("center_hold must be true or false");
            boolean centerEnabled="true".equals(centerOption);
            String id = args.getString("run_id", "hold-" + System.currentTimeMillis());
            if (!id.matches("[a-zA-Z0-9_-]{1,64}")) throw new Exception("run_id must contain only ASCII letters, digits, underscore or hyphen");
            File base = getTargetContext().getExternalFilesDir("key-hold-qa");
            if (base == null) throw new Exception("Target externalFilesDir unavailable");
            output = new File(base, id);
            if (output.exists() || !output.mkdirs()) throw new Exception("Output run directory already exists or cannot be created");
            report.put("runner", "real-key-hold-v4").put("hold_ms", hold).put("settle_ms", settle)
                    .put("center_hold_enabled",centerEnabled);
            Intent intent = new Intent(Intent.ACTION_VIEW, uri).setClassName("com.lantern.tvbrowser", "com.lantern.tvbrowser.MainActivity")
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
            activity = startActivitySync(intent);
            long deadline = SystemClock.uptimeMillis() + wait;
            while (SystemClock.uptimeMillis() < deadline) {
                runOnMainSync(() -> web = findWeb(activity.getWindow().getDecorView()));
                if (web != null && "true".equals(js("window.__lanternKeyHoldFixture===true && document.readyState==='complete'"))) break;
                SystemClock.sleep(150);
            }
            if (web == null || !"true".equals(js("window.__lanternKeyHoldFixture===true && document.readyState==='complete'")))
                throw new Exception("Controlled fixture did not load; no input or screenshot performed");
            if (!"cursor".equals(readField("navigationMode"))) throw new Exception("Switch target to cursor mode before running; runner does not alter preferences");
            runOnMainSync(() -> web.requestFocus());
            waitForIdleSync();
            positionStart();
            JSONObject before = snapshot(); capture("before.png");
            sendDown(KeyEvent.KEYCODE_DPAD_RIGHT);
            SystemClock.sleep(35); sendUp();
            JSONObject after = snapshot(); capture("after.png");
            SystemClock.sleep(settle);
            JSONObject settled = snapshot(); capture("settled.png");
            double shortDx = after.getDouble("x") - before.getDouble("x");
            boolean precise = Math.abs(shortDx - 2.0) <= 0.05 && unchangedY(before, after);
            boolean shortStop = stable(after, settled);
            report.put("short_press", new JSONObject().put("before", before).put("after", after).put("settled", settled)
                    .put("delta_x_px", shortDx).put("precise_2px", precise).put("release_stops", shortStop));
            positionStart();
            JSONObject longBefore = snapshot(); capture("hold-before.png");
            holdObserver = new HoldObserver();
            runOnMainSync(() -> holdObserver.arm());
            sendDown(KeyEvent.KEYCODE_DPAD_RIGHT);
            long downInjectedAt=downTime, downSendReturnedAt=SystemClock.uptimeMillis();
            // sendKeySync/runOnMainSync may wait for idle. Sampling must already
            // be running on the UI thread before injecting DOWN, independently
            // of when the instrumentation thread resumes.
            long startDeadline = SystemClock.uptimeMillis() + 1000;
            while (holdObserver.startedAt < 0 && holdObserver.error == null
                    && SystemClock.uptimeMillis() < startDeadline) SystemClock.sleep(1);
            if (holdObserver.startedAt >= 0) sleepUntil(holdObserver.startedAt + hold);
            long upInjectedAt=SystemClock.uptimeMillis();
            sendUp();
            long releaseDeadline = SystemClock.uptimeMillis() + 1000;
            while (holdObserver.releasedAt < 0 && holdObserver.error == null
                    && SystemClock.uptimeMillis() < releaseDeadline) SystemClock.sleep(1);
            runOnMainSync(() -> holdObserver.stop());
            if (holdObserver.error != null) throw holdObserver.error;
            JSONObject longAfter = snapshot(); capture("hold-after.png");
            SystemClock.sleep(settle);
            JSONObject longSettled = snapshot(); capture("hold-settled.png");
            HoldTiming.Result timing = HoldTiming.analyze(holdObserver.startedAt, holdObserver.releasedAt,
                    hold, longBefore.getDouble("x"), longBefore.getDouble("y"), holdObserver.positions);
            double early=timing.earlyVelocity, late=timing.lateVelocity;
            boolean clear = longAfter.getDouble("x") < longAfter.getInt("width") - 3;
            boolean faster = clear && timing.valid && timing.lowPhasePrecise && early > 0 && late > early * 1.08;
            boolean release = stable(longAfter,longSettled);
            report.put("long_press", new JSONObject().put("before",longBefore).put("samples",holdObserver.samples).put("after",longAfter)
                    .put("settled",longSettled).put("early_px_per_ms",early).put("late_px_per_ms",late)
                    .put("actual_down_uptime_ms",holdObserver.startedAt).put("release_observed_uptime_ms",holdObserver.releasedAt)
                    .put("down_injected_uptime_ms",downInjectedAt).put("down_send_returned_uptime_ms",downSendReturnedAt)
                    .put("up_injected_uptime_ms",upInjectedAt).put("observed_hold_ms",holdObserver.releasedAt-holdObserver.startedAt)
                    .put("timing_valid",timing.valid).put("timing_status",timing.valid ? "valid" : "invalid")
                    .put("timing_issues",new JSONArray(timing.issues)).put("max_sample_gap_ms",timing.maxGap)
                    .put("low_phase_samples",timing.lowCount).put("pre_220ms_precise_2px",timing.lowPhasePrecise)
                    .put("early_window_ms",new JSONArray(timing.earlyWindow)).put("late_window_ms",new JSONArray(timing.lateWindow))
                    .put("not_clamped",clear).put("accelerated",faster).put("release_stops",release));
            boolean directionsPassed=precise && shortStop && faster && release;
            if (!timing.valid) report.put("limitation","UI scheduling missed required hold observations; timing invalid, acceleration not proved. Inspect timing_issues; do not relax speed assertions.");
            else if (!clear) report.put("limitation","Cursor reached boundary; acceleration is inconclusive, not passed. Reduce hold_ms or use a wider viewport.");
            if(centerEnabled) {
                AccessibilityServiceInfo info=getUiAutomation().getServiceInfo();
                info.flags|=AccessibilityServiceInfo.FLAG_REPORT_VIEW_IDS
                        |AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS;
                getUiAutomation().setServiceInfo(info);
                JSONArray centerCases=new JSONArray();report.put("center_hold",centerCases);
                boolean plainCenter=runCenterCase("center-held",false,centerCases);
                boolean repeatedCenter=runCenterCase("center-repeats",true,centerCases);
                passed=directionsPassed && plainCenter && repeatedCenter;
            } else passed=directionsPassed;
        } catch (Throwable error) {
            // Keep target URLs and page contents out of instrumentation status.
            try { report.put("error_type", error.getClass().getSimpleName()); report.put("error", safeError(error)); } catch (Exception ignored) { }
        } finally {
            try { sendUp(); } catch (Throwable ignored) { }
            if (holdObserver != null) try {runOnMainSync(() -> holdObserver.stop());} catch (Throwable ignored) { }
            try {
                report.put("passed",passed);
                if (output != null) {
                    try (FileOutputStream stream=new FileOutputStream(new File(output,"result.json"))) { stream.write(report.toString(2).getBytes(StandardCharsets.UTF_8)); }
                    result.putString("output_dir", output.getAbsolutePath());
                }
                result.putString("summary",report.toString());
            } catch (Exception ignored) { result.putString("write_error","Could not write QA report"); passed=false; }
            result.putString("passed",Boolean.toString(passed)); finish(passed ? Activity.RESULT_OK : Activity.RESULT_CANCELED,result);
        }
    }

    private int number(String key,int fallback,int min,int max) throws Exception {
        int value=Integer.parseInt(args.getString(key,Integer.toString(fallback)));
        if(value<min || value>max) throw new Exception(key+" outside permitted bounds"); return value;
    }
    private final class CenterSequence implements Runnable {
        final boolean repeats;
        final JSONArray events=new JSONArray();
        volatile long beganAt=-1, upAt=-1;
        volatile Throwable error;
        CenterSequence(boolean repeats) {this.repeats=repeats;}
        @Override public void run() {
            try {
                beganAt=SystemClock.uptimeMillis();
                sendDown(KeyEvent.KEYCODE_DPAD_CENTER);
                beganAt=downTime;
                record("DOWN",0,0,beganAt);
                if(repeats) {
                    repeat(1,KeyEvent.FLAG_LONG_PRESS,500);
                    repeat(2,0,1000);
                    repeat(3,0,1250);
                }
                sleepUntil(beganAt+1500);
            } catch(Throwable failure) {error=failure;}
            finally {
                try {upAt=SystemClock.uptimeMillis();sendUp();record("UP",0,0,upAt);}
                catch(Throwable failure) {if(error==null)error=failure;}
            }
        }
        private void repeat(int count,int flags,int elapsed)throws Exception {
            sleepUntil(beganAt+elapsed);
            long now=SystemClock.uptimeMillis();
            sendKeySync(new KeyEvent(downTime,now,KeyEvent.ACTION_DOWN,KeyEvent.KEYCODE_DPAD_CENTER,
                    count,0,KeyEvent.KEYCODE_UNKNOWN,0,flags,InputDevice.SOURCE_DPAD));
            record("DOWN",count,flags,now);
        }
        private void record(String action,int count,int flags,long injected)throws Exception {
            events.put(new JSONObject().put("action",action).put("repeat",count).put("flags",flags)
                    .put("injected_uptime_ms",injected).put("elapsed_ms",injected-beganAt)
                    .put("send_returned_uptime_ms",SystemClock.uptimeMillis()));
        }
    }
    private boolean runCenterCase(String label,boolean repeats,JSONArray cases)throws Exception {
        JSONObject stage=new JSONObject().put("case",label).put("passed",false);
        JSONArray observations=new JSONArray();stage.put("observations",observations);cases.put(stage);
        CenterSequence sequence=new CenterSequence(repeats);
        Thread injector=new Thread(sequence,"key-hold-qa-"+label);
        boolean began=false,pass=false;
        try {
            runOnMainSync(() -> web.requestFocus());
            int clicksBefore=fixtureClicks();stage.put("fixture_clicks_before",clicksBefore);
            JSONObject initial;
            long readyDeadline=SystemClock.uptimeMillis()+3000;
            do {
                initial=centerUi();observations.put(initial.put("phase","before"));
                if(initial.getBoolean("any_own_dialog"))break;
                if(initial.getBoolean("own_package") && initial.getBoolean("window_focused")
                        && initial.getBoolean("webview_focused"))break;
                SystemClock.sleep(80);
            } while(SystemClock.uptimeMillis()<readyDeadline);
            if(initial.getBoolean("any_own_dialog") || !initial.getBoolean("own_package")
                    || !initial.getBoolean("window_focused") || !initial.getBoolean("webview_focused"))
                throw new Exception("Center fixture must start with a focused WebView window and no tools dialog");
            injector.start();began=true;
            long deadline=SystemClock.uptimeMillis()+8000, firstStable=-1, lastStable=-1;
            int stableCount=0;boolean observedBeforeUp=false, wrongMenu=false;
            while(SystemClock.uptimeMillis()<deadline) {
                JSONObject item=centerUi();long observed=item.getLong("uptime_ms");
                item.put("phase",sequence.upAt<0 ? "held" : "after_up");observations.put(item);
                if(item.getBoolean("subgroup"))wrongMenu=true;
                if(item.getBoolean("root_tools") && item.getBoolean("input_focused")) {
                    if(sequence.upAt<0 || observed<sequence.upAt)observedBeforeUp=true;
                    if(!injector.isAlive()) {
                        if(firstStable<0)firstStable=observed;
                        lastStable=observed;
                        stableCount++;
                        if(stableCount>=4 && observed-firstStable>=400)break;
                    }
                } else if(!injector.isAlive()) {firstStable=-1;lastStable=-1;stableCount=0;}
                SystemClock.sleep(80);
            }
            injector.join(2000);
            if(injector.isAlive())throw new Exception("Center input injector did not finish; fixture timing invalid");
            stage.put("input_events",sequence.events).put("down_uptime_ms",sequence.beganAt)
                    .put("up_uptime_ms",sequence.upAt).put("actual_hold_ms",sequence.upAt-sequence.beganAt);
            int clicksAfter=fixtureClicks();
            boolean timingValid=sequence.upAt-sequence.beganAt>=1480 && sequence.upAt-sequence.beganAt<=1600;
            if(repeats) {
                int[] targets={0,500,1000,1250,1500};
                if(sequence.events.length()!=targets.length)timingValid=false;
                else for(int i=0;i<targets.length;i++)if(Math.abs(sequence.events.getJSONObject(i).getLong("elapsed_ms")-targets[i])>60)timingValid=false;
            }
            long stableDuration=firstStable<0 ? 0 : lastStable-firstStable;
            stage.put("fixture_clicks_after",clicksAfter).put("root_seen_before_up",observedBeforeUp)
                    .put("subgroup_seen",wrongMenu).put("stable_root_observations_after_up",stableCount)
                    .put("stable_root_duration_ms",stableDuration)
                    .put("timing_valid",timingValid);
            capture(label+"-after-up.png");
            pass=sequence.error==null && timingValid && observedBeforeUp && !wrongMenu
                    && stableCount>=4 && stableDuration>=400 && clicksBefore==clicksAfter;
            if(sequence.error!=null)stage.put("input_error_type",sequence.error.getClass().getSimpleName());
            if(!pass)stage.put("failure","Expected root tools before UP and stable focused root after UP, no webpage click or subgroup, and valid injection timing");
        } catch(Throwable error) {
            stage.put("error_type",error.getClass().getSimpleName()).put("error",safeError(error));
            try {capture(label+"-failure.png");}catch(Throwable ignored) { }
        } finally {
            if(began && injector.isAlive())injector.join(2500);
            if(injector.isAlive())throw new Exception("Center input still running; stop further QA input");
            // Only close a dialog owned by this app. Never send BACK to the
            // fixture page or another app if no tools dialog was observed.
            try {
                JSONObject last=centerUi();observations.put(last.put("phase","before_cleanup"));
                if(last.getBoolean("own_dialog")) {
                    sendKeyDownUpSync(KeyEvent.KEYCODE_BACK);
                    JSONObject closed;long cleanupDeadline=SystemClock.uptimeMillis()+3000;
                    do {
                        SystemClock.sleep(100);closed=centerUi();observations.put(closed.put("phase","after_cleanup"));
                        if(!closed.getBoolean("any_own_dialog") && closed.getBoolean("own_package")
                                && closed.getBoolean("window_focused"))break;
                    } while(SystemClock.uptimeMillis()<cleanupDeadline);
                    if(closed.getBoolean("any_own_dialog")) {pass=false;stage.put("cleanup_error","One BACK did not close the tools dialog; further input stopped");}
                }
            } catch(Throwable cleanup) {pass=false;stage.put("cleanup_error_type",cleanup.getClass().getSimpleName());}
            stage.put("passed",pass);
        }
        // A subgroup needs additional BACK presses to reach the page. Do not
        // run the next case with an unknown window/input target.
        if(centerUi().getBoolean("any_own_dialog"))throw new Exception("Center QA left a dialog open; further cases not run");
        return pass;
    }
    private int fixtureClicks()throws Exception {
        String count=js("window.__lanternKeyHoldFixture===true && Number.isInteger(window.__lanternKeyHoldClicks) ? window.__lanternKeyHoldClicks : -1");
        int value=Integer.parseInt(count);
        if(value<0)throw new Exception("Fixture click marker unavailable; use current controlled fixture");
        return value;
    }
    private JSONObject centerUi()throws Exception {
        long began=SystemClock.uptimeMillis();
        // getRootInActiveWindow may keep returning the old Activity root from
        // Accessibility's active-window cache after a Dialog has taken focus.
        // Retrieve actual interactive windows, then query each window's root
        // by its own ID. A visible screenshot is never a focus substitute.
        List<AccessibilityWindowInfo> windows=getUiAutomation().getWindows();
        JSONArray windowStates=new JSONArray();
        JSONArray titles=new JSONArray(),focused=new JSONArray();
        boolean own=false,tools=false,subgroup=false,windowFocused=false,anyOwnDialog=false;
        int selectedId=-1,selectedLayer=-1;
        for(AccessibilityWindowInfo window:windows) {
            try {
                AccessibilityNodeInfo root=window.getRoot();
                JSONArray candidateTitles=new JSONArray(),candidateFocused=new JSONArray();
                boolean candidateOwn=false,refreshed=false;
                if(root!=null)try {
                    refreshed=root.refresh();
                    candidateOwn=refreshed && "com.lantern.tvbrowser".contentEquals(root.getPackageName()==null ? "" : root.getPackageName());
                    if(candidateOwn)scanCenterUi(root,candidateTitles,candidateFocused,new int[]{0});
                } finally {root.recycle();}
                JSONObject state=new JSONObject().put("id",window.getId()).put("layer",window.getLayer())
                        .put("type",window.getType()).put("active",window.isActive()).put("focused",window.isFocused())
                        .put("root_refreshed",refreshed).put("own_package",candidateOwn)
                        .put("dialog_titles",candidateTitles).put("focused_classes",candidateFocused);
                windowStates.put(state);
                if(candidateOwn && candidateTitles.length()>0)anyOwnDialog=true;
                if(window.isFocused() && window.getLayer()>selectedLayer) {
                    selectedId=window.getId();selectedLayer=window.getLayer();windowFocused=true;
                    own=candidateOwn;titles=candidateTitles;focused=candidateFocused;
                }
            } finally {window.recycle();}
        }
        for(int i=0;i<titles.length();i++) {
            String title=titles.getString(i);
            if("浏览工具".equals(title))tools=true;
            if(title.startsWith("浏览工具 · "))subgroup=true;
        }
        return new JSONObject().put("observation_started_uptime_ms",began).put("uptime_ms",SystemClock.uptimeMillis())
                .put("window_source","interactive_windows_by_id").put("windows",windowStates)
                .put("selected_window_id",selectedId).put("window_focused",windowFocused)
                .put("own_package",own).put("dialog_titles",titles).put("focused_classes",focused)
                .put("input_focused",windowFocused && own && focused.length()>0)
                .put("webview_focused",focused.toString().contains("android.webkit.WebView"))
                .put("root_tools",tools).put("subgroup",subgroup)
                .put("own_dialog",own && titles.length()>0).put("any_own_dialog",anyOwnDialog);
    }
    private void scanCenterUi(AccessibilityNodeInfo node,JSONArray titles,JSONArray focused,int[] count)throws Exception {
        if(++count[0]>600)throw new Exception("Controlled accessibility tree exceeded scan limit");
        String resource=node.getViewIdResourceName();
        if(resource!=null && resource.endsWith("/alertTitle") && node.getText()!=null)titles.put(node.getText().toString());
        if(node.isFocused())focused.put(node.getClassName()==null ? "unknown" : node.getClassName().toString());
        for(int i=0;i<node.getChildCount();i++) {
            AccessibilityNodeInfo child=node.getChild(i);
            if(child!=null)try {scanCenterUi(child,titles,focused,count);}finally {child.recycle();}
        }
    }
    private String safeError(Throwable error) {
        if (error.getClass()==Exception.class) return error.getMessage();
        return "QA operation failed; inspect implementation and controlled fixture setup";
    }
    private WebView findWeb(View view) {
        if (view instanceof WebView && view.getClass().getName().equals("com.lantern.tvbrowser.RemoteWebView")) return (WebView)view;
        if (view instanceof ViewGroup) { ViewGroup group=(ViewGroup)view; for(int i=0;i<group.getChildCount();i++){ WebView found=findWeb(group.getChildAt(i)); if(found!=null)return found; } }
        return null;
    }
    private Object readField(String name) throws Exception {
        AtomicReference<Object> value=new AtomicReference<>(); AtomicReference<Exception> error=new AtomicReference<>();
        runOnMainSync(() -> {try {Field field=web.getClass().getDeclaredField(name);field.setAccessible(true);value.set(field.get(web));} catch(Exception e){error.set(e);}});
        if(error.get()!=null)throw error.get();return value.get();
    }
    private JSONObject snapshot() throws Exception {
        AtomicReference<JSONObject> value=new AtomicReference<>(); AtomicReference<Exception> error=new AtomicReference<>();
        runOnMainSync(() -> { try {value.set(snapshotOnMain());} catch(Exception e){error.set(e);} });
        if(error.get()!=null)throw error.get();return value.get();
    }
    private JSONObject snapshotOnMain() throws Exception {
        JSONObject item=new JSONObject().put("uptime_ms",SystemClock.uptimeMillis()).put("width",web.getWidth()).put("height",web.getHeight());
        for(String name:new String[]{"cursorX","cursorY","heldDirections","movementPosted"}) { Field f=web.getClass().getDeclaredField(name); f.setAccessible(true); item.put(name.equals("cursorX")?"x":name.equals("cursorY")?"y":name,f.get(web)); }
        return item.put("scroll_x",web.getScrollX()).put("scroll_y",web.getScrollY());
    }
    private final class HoldObserver implements Runnable {
        private final Handler handler=new Handler(Looper.getMainLooper());
        private final JSONArray samples=new JSONArray();
        private final ArrayList<HoldTiming.Sample> positions=new ArrayList<>();
        private volatile long startedAt=-1, releasedAt=-1;
        private volatile Exception error;
        private boolean stopped;
        void arm() {handler.post(this);}
        void stop() {stopped=true;handler.removeCallbacks(this);}
        @Override public void run() {
            if(stopped)return;
            try {
                JSONObject item=snapshotOnMain();
                long now=item.getLong("uptime_ms");
                if(startedAt<0 && item.getInt("heldDirections")!=0) {
                    Field field=web.getClass().getDeclaredField("moveStartedAt");field.setAccessible(true);
                    startedAt=field.getLong(web);
                }
                if(startedAt>=0) {
                    item.put("elapsed_ms",now-startedAt);
                    samples.put(item);
                    positions.add(new HoldTiming.Sample(now-startedAt,item.getDouble("x"),item.getDouble("y"),item.getInt("heldDirections")!=0));
                    if(item.getInt("heldDirections")==0) {releasedAt=now;stop();return;}
                }
                handler.postDelayed(this,16);
            } catch(Exception failure) {error=failure;stop();}
        }
    }
    private String js(String script) throws Exception {
        CountDownLatch done=new CountDownLatch(1); AtomicReference<String> value=new AtomicReference<>();
        runOnMainSync(() -> web.evaluateJavascript(script,s -> {value.set(s);done.countDown();}));
        if(!done.await(3,TimeUnit.SECONDS))throw new Exception("Fixture JavaScript timed out");return value.get();
    }
    private void positionStart() {
        runOnMainSync(() -> {long time=SystemClock.uptimeMillis();MotionEvent hover=MotionEvent.obtain(time,time,MotionEvent.ACTION_HOVER_MOVE,2f,web.getHeight()/2f,0);hover.setSource(InputDevice.SOURCE_MOUSE);web.dispatchGenericMotionEvent(hover);hover.recycle();web.requestFocus();});
        waitForIdleSync();
    }
    private void sendDown(int key) {
        downTime=SystemClock.uptimeMillis();heldKey=key;
        sendKeySync(new KeyEvent(downTime,downTime,KeyEvent.ACTION_DOWN,key,0,0,KeyEvent.KEYCODE_UNKNOWN,0,0,InputDevice.SOURCE_DPAD));
    }
    private void sendUp() {
        if(heldKey<0)return;int key=heldKey;heldKey=-1;
        sendKeySync(new KeyEvent(downTime,SystemClock.uptimeMillis(),KeyEvent.ACTION_UP,key,0,0,KeyEvent.KEYCODE_UNKNOWN,0,0,InputDevice.SOURCE_DPAD));
    }
    private void sleepUntil(long time) {long delay=time-SystemClock.uptimeMillis();if(delay>0)SystemClock.sleep(delay);}
    private boolean unchangedY(JSONObject a,JSONObject b)throws Exception{return Math.abs(a.getDouble("y")-b.getDouble("y"))<0.05;}
    private boolean stable(JSONObject a,JSONObject b)throws Exception{return Math.abs(a.getDouble("x")-b.getDouble("x"))<0.05 && unchangedY(a,b) && a.getInt("scroll_x")==b.getInt("scroll_x") && a.getInt("scroll_y")==b.getInt("scroll_y") && b.getInt("heldDirections")==0 && !b.getBoolean("movementPosted");}
    private void capture(String name)throws Exception {
        Bitmap bitmap=getUiAutomation().takeScreenshot();if(bitmap==null)throw new Exception("Screenshot unavailable");
        try(FileOutputStream stream=new FileOutputStream(new File(output,name))){if(!bitmap.compress(Bitmap.CompressFormat.PNG,100,stream))throw new Exception("Screenshot compression failed");}finally{bitmap.recycle();}
    }
}
