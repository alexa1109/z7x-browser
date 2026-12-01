package com.lantern.tvbrowser;

import android.app.AlertDialog;
import android.graphics.Color;
import android.text.InputFilter;
import android.text.InputType;
import android.view.View;
import android.view.KeyEvent;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.SeekBar;
import android.widget.TextView;
import android.widget.Toast;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;

/** Native remote-friendly editors for controls hidden inside vendor WebViews. */
final class TvWebControls {
    private final RemoteWebView web;
    private AlertDialog dialog;
    private int page;
    TvWebControls(RemoteWebView web) { this.web = web; }

    boolean open(JSONObject control) {
        String kind = control.optString("kind");
        if (!("select".equals(kind) || "range".equals(kind) || "text".equals(kind) || "media".equals(kind))) return false;
        dismiss(); page = web.pageGeneration();
        if ("select".equals(kind)) select(control);
        else if ("range".equals(kind)) range(control);
        else if ("text".equals(kind)) edit(control);
        else media(control);
        return true;
    }

    void dismiss() {
        cancelPreparedMediaPlay();
        if (dialog != null) { AlertDialog old = dialog; dialog = null; old.dismiss(); }
    }

    private boolean live() { return page == web.pageGeneration() && web.isAttachedToWindow() && web.isShown(); }
    private void execute(String expression) {
        if (!live()) { dismiss(); return; }
        web.evaluateJavascript("window.__lanternTvFocusV1 && window.__lanternTvFocusV1." + expression, value -> {
            if (live() && "false".equals(value)) Toast.makeText(web.getContext(), "页面已变化，请重新选择控件", Toast.LENGTH_SHORT).show();
        });
    }
    private void show(AlertDialog value) {
        web.stopInput(); dialog = value;
        value.setOnDismissListener(d -> {
            if (dialog == value) { dialog = null; cancelPreparedMediaPlay(); }
            if (live()) { web.requestFocus(); web.refreshTvNavigation(); }
        });
        value.getWindow().addFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE);
        value.getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
        value.show();
        if (web.getContext() instanceof android.app.Activity) PhoneRemoteBridge.dialog((android.app.Activity) web.getContext(), value);
        value.getWindow().getDecorView().post(() -> { if (value.isShowing()) value.getWindow().clearFlags(WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE); });
    }
    private LinearLayout box() {
        LinearLayout view = new LinearLayout(web.getContext()); view.setOrientation(LinearLayout.VERTICAL);
        view.setPadding(dp(24), dp(8), dp(24), dp(16)); return view;
    }
    private int dp(float value) { return Math.round(value * web.getResources().getDisplayMetrics().density); }
    private TextView label(String value) {
        TextView text = new TextView(web.getContext()); text.setText(value); text.setTextSize(16);
        text.setTextColor(Color.rgb(218, 232, 240)); text.setPadding(0, dp(8), 0, dp(8)); return text;
    }
    private String caption(JSONObject control) { String name = control.optString("label"); return name.isEmpty() ? "" : name + "\n"; }

    private void select(JSONObject control) {
        JSONArray options = control.optJSONArray("options");
        if (options == null || options.length() == 0) {
            show(new AlertDialog.Builder(web.getContext()).setTitle("网页选项").setMessage("当前没有可选项").setPositiveButton("返回", null).create()); return;
        }
        String[] labels = new String[options.length()]; boolean[] checked = new boolean[labels.length], disabled = new boolean[labels.length];
        int selected = -1;
        for (int i = 0; i < labels.length; i++) {
            JSONObject option = options.optJSONObject(i); if (option == null) continue;
            disabled[i] = option.optBoolean("disabled"); checked[i] = option.optBoolean("selected");
            labels[i] = option.optString("label") + (disabled[i] ? "（不可用）" : ""); if (checked[i]) selected = i;
        }
        AlertDialog.Builder builder = new AlertDialog.Builder(web.getContext()).setTitle("网页选项").setNegativeButton("取消", null);
        if (control.optBoolean("multiple")) {
            builder.setMultiChoiceItems(labels, checked, (d, index, value) -> {
                if (disabled[index]) { checked[index] = !value; ((AlertDialog) d).getListView().setItemChecked(index, !value); }
                else checked[index] = value;
            }).setPositiveButton("应用", (d, which) -> {
                JSONArray values = new JSONArray(); for (int i = 0; i < checked.length; i++) if (checked[i]) values.put(i);
                execute("setSelect(" + values + ")");
            });
        } else {
            final int original = selected;
            builder.setSingleChoiceItems(labels, selected, (d, index) -> {
                if (disabled[index]) { ((AlertDialog) d).getListView().setItemChecked(original, true); return; }
                execute("setSelect([" + index + "])"); d.dismiss();
            });
        }
        show(builder.create());
    }

    private void edit(JSONObject control) {
        if (control.optBoolean("readOnly")) {
            show(new AlertDialog.Builder(web.getContext()).setTitle("网页输入").setMessage("该输入框为只读").setPositiveButton("返回", null).create()); return;
        }
        LinearLayout view = box();
        if (!caption(control).isEmpty()) view.addView(label(control.optString("label")));
        EditText field = new EditText(web.getContext());
        String type = control.optString("type"); int input = InputType.TYPE_CLASS_TEXT;
        if ("password".equals(type)) input |= InputType.TYPE_TEXT_VARIATION_PASSWORD;
        else if ("email".equals(type)) input |= InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS;
        else if ("url".equals(type)) input |= InputType.TYPE_TEXT_VARIATION_URI;
        else if ("tel".equals(type)) input = InputType.TYPE_CLASS_PHONE;
        else if ("number".equals(type)) input = InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL | InputType.TYPE_NUMBER_FLAG_SIGNED;
        boolean multiple = control.optBoolean("multiline");
        if (multiple) input |= InputType.TYPE_TEXT_FLAG_MULTI_LINE;
        field.setInputType(input); field.setSingleLine(!multiple); field.setText(control.optString("value"));
        int limit = control.optInt("maxLength", -1); if (limit >= 0) field.setFilters(new InputFilter[]{new InputFilter.LengthFilter(limit)});
        field.setSelectAllOnFocus(true); field.setTextSize(19); view.addView(field);
        AlertDialog value = new AlertDialog.Builder(web.getContext()).setTitle("网页输入").setView(view)
                .setPositiveButton("应用", (d, which) -> execute("setValue(" + JSONObject.quote(field.getText().toString()) + ")"))
                .setNegativeButton("取消", null).create();
        show(value);
        field.setId(View.generateViewId());
        field.setNextFocusDownId(android.R.id.button1);
        value.getButton(AlertDialog.BUTTON_POSITIVE).setNextFocusUpId(field.getId());
        value.getButton(AlertDialog.BUTTON_NEGATIVE).setNextFocusUpId(field.getId());
        field.setOnKeyListener((v, keyCode, event) -> {
            if (keyCode != KeyEvent.KEYCODE_DPAD_DOWN) return false;
            android.text.Layout layout = field.getLayout();
            boolean lastLine = layout == null || layout.getLineForOffset(Math.max(0, field.getSelectionEnd())) == layout.getLineCount() - 1;
            if (multiple && !lastLine) return false;
            if (event.getAction() == KeyEvent.ACTION_DOWN) value.getButton(AlertDialog.BUTTON_POSITIVE).requestFocus();
            return true;
        });
        field.requestFocus();
    }

    private void range(JSONObject control) {
        double low = number(control.optString("min"), 0), high = number(control.optString("max"), 100);
        if (high <= low) high = low + 1;
        final double min = low, max = high; double step = number(control.optString("step"), 1);
        final double increment = step > 0 ? step : (max - min) / 1000;
        double initial = Math.max(min, Math.min(max, number(control.optString("value"), min)));
        LinearLayout view = box(); TextView current = label(caption(control) + format(initial)); view.addView(current);
        SeekBar seek = new SeekBar(web.getContext()); seek.setMax((int) Math.max(1, Math.min(10000, Math.ceil((max-min)/increment))));
        seek.setProgress((int) Math.round((initial-min)/(max-min)*seek.getMax()));
        view.addView(seek, new LinearLayout.LayoutParams(-1, dp(58)));
        seek.setOnSeekBarChangeListener(new SeekBar.OnSeekBarChangeListener() {
            public void onStartTrackingTouch(SeekBar bar) {} public void onStopTrackingTouch(SeekBar bar) {}
            public void onProgressChanged(SeekBar bar, int progress, boolean user) { current.setText(caption(control) + format(rangeValue(bar, min, max, increment))); }
        });
        show(new AlertDialog.Builder(web.getContext()).setTitle("调整滑块").setView(view)
                .setPositiveButton("应用", (d, which) -> execute("setValue(" + JSONObject.quote(Double.toString(rangeValue(seek, min, max, increment))) + ")"))
                .setNegativeButton("取消", null).create());
        seek.requestFocus();
    }
    private static double rangeValue(SeekBar bar, double min, double max, double step) {
        double raw = min + (max-min)*bar.getProgress()/bar.getMax();
        return Math.max(min, Math.min(max, min + Math.round((raw-min)/step)*step));
    }
    private static double number(String value, double fallback) { try { double n = Double.parseDouble(value); return Double.isNaN(n) || Double.isInfinite(n) ? fallback : n; } catch (Exception e) { return fallback; } }
    private static String format(double value) { return String.format(Locale.ROOT, "%.2f", value).replaceAll("\\.?0+$", ""); }
    private static String time(double value) { long seconds = Math.max(0, (long) value); return String.format(Locale.ROOT, "%d:%02d", seconds/60, seconds%60); }

    private void media(JSONObject control) {
        LinearLayout view = box(); TextView state = label(""); view.addView(state);
        Button play = mediaButton(view, "播放", () -> {});
        mediaButton(view, "后退 10 秒", () -> execute("media('seek',-10)"));
        mediaButton(view, "前进 10 秒", () -> execute("media('seek',10)"));
        Button mute = mediaButton(view, "静音", () -> {});
        double duration = control.optDouble("duration");
        if (duration > 0) {
            view.addView(label("播放进度 · 方向键调整后按确认应用"));
            SeekBar seek = new SeekBar(web.getContext()); seek.setMax(1000); seek.setProgress((int) (control.optDouble("time") / duration * 1000));
            seek.setContentDescription("播放进度"); view.addView(seek, new LinearLayout.LayoutParams(-1, dp(54)));
            mediaButton(view, "跳转到所选进度", () -> execute("media('position'," + seek.getProgress()*duration/1000 + ")"));
        }
        mediaButton(view, "显示网页播放器控件", () -> { execute("media('controls',0)"); dismiss(); });
        ScrollView scroll = new ScrollView(web.getContext()); scroll.addView(view);
        AlertDialog value = new AlertDialog.Builder(web.getContext()).setTitle("视频控制").setView(scroll).setPositiveButton("返回网页", null).create();
        MediaPanel panel = new MediaPanel(value, state, play, mute);
        panel.update(control);
        play.setOnClickListener(v -> { play.setEnabled(false); if (panel.paused) playMedia(panel); else execute("media('pause',0)"); panel.schedule(350); });
        mute.setOnClickListener(v -> { mute.setEnabled(false); execute("media('mute',0)"); panel.schedule(350); });
        show(value); play.requestFocus(); panel.schedule(350);
    }
    private Button mediaButton(LinearLayout parent, String text, Runnable action) {
        Button value = new Button(web.getContext()); value.setText(text); value.setAllCaps(false); value.setTextSize(17); value.setOnClickListener(v -> action.run());
        parent.addView(value, new LinearLayout.LayoutParams(-1, dp(54))); return value;
    }
    /** Convert the native Play selection into a one-shot, trusted WebView touch. */
    private void playMedia(MediaPanel panel) {
        if (!live()) { dismiss(); return; }
        final int generation = web.pageGeneration();
        web.playMediaWithTrustedTouch(touched -> {
            if (generation != web.pageGeneration() || !live()) return;
            if (!touched) {
                Toast.makeText(web.getContext(), "播放器已变化，请重新选择", Toast.LENGTH_SHORT).show();
                return;
            }
            panel.schedule(350);
        });
    }
    private void cancelPreparedMediaPlay() {
        if (!web.isAttachedToWindow()) return;
        try { web.evaluateJavascript("window.__lanternTvFocusV1 && window.__lanternTvFocusV1.cancelMediaPlay()", null); }
        catch (RuntimeException ignored) {}
    }
    private final class MediaPanel implements Runnable {
        final AlertDialog owner;
        final int generation = page;
        final TextView state;
        final Button play, mute;
        boolean paused;
        MediaPanel(AlertDialog owner, TextView state, Button play, Button mute) {
            this.owner = owner; this.state = state; this.play = play; this.mute = mute;
        }
        boolean active() { return generation == web.pageGeneration() && live() && dialog == owner && owner.isShowing(); }
        void update(JSONObject media) {
            paused = media.optBoolean("paused"); boolean muted = media.optBoolean("muted");
            setChangedText(state, time(media.optDouble("time")) + " / " + time(media.optDouble("duration")) + " · " + (paused ? "已暂停" : "播放中") + (muted ? " · 静音" : ""));
            setChangedText(play, paused ? "播放" : "暂停"); setChangedText(mute, muted ? "取消静音" : "静音");
            play.setEnabled(true); mute.setEnabled(true);
        }
        public void run() {
            if (!active()) return;
            web.evaluateJavascript("window.__lanternTvFocusV1 && window.__lanternTvFocusV1.mediaState()", value -> {
                if (!active()) return;
                try {
                    JSONObject media = new JSONObject(value);
                    if (!"media".equals(media.optString("kind"))) throw new IllegalStateException();
                    update(media);
                    schedule(1500);
                } catch (Exception ignored) {
                    Toast.makeText(web.getContext(), "播放器已变化，请重新选择", Toast.LENGTH_SHORT).show();
                    owner.dismiss();
                }
            });
        }
        void setChangedText(TextView view, String text) {
            if (!text.contentEquals(view.getText())) view.setText(text);
        }
        void schedule(long delay) {
            web.removeCallbacks(this); web.postDelayed(this, delay);
        }
    }
}
