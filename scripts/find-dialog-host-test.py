#!/usr/bin/env python3
"""Execute the actual MainActivity.findDialog body with minimal host UI doubles.

This checks callback/key-routing contracts, not Android focus/rendering behavior.
The production method is extracted unchanged, rather than copying its navigation
logic into a test. No Android build, ADB, network or device access is performed.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/MainActivity.java'
JDK = ROOT / '.toolchain/jdk/bin'

HARNESS = r'''
import java.util.ArrayList;
import java.util.List;

public final class FindDialogHostHarness {
    static int assertions;
    static void check(boolean condition, String message) {
        assertions++;
        if (!condition) throw new AssertionError(message);
    }
    static class KeyEvent {
        static final int ACTION_DOWN = 0, ACTION_UP = 1;
        static final int KEYCODE_DPAD_UP = 19, KEYCODE_DPAD_DOWN = 20;
        final int action, repeat;
        KeyEvent(int action, int repeat) { this.action = action; this.repeat = repeat; }
        int getAction() { return action; }
        int getRepeatCount() { return repeat; }
    }
    static class View {
        interface OnKeyListener { boolean onKey(View view, int code, KeyEvent event); }
        interface OnClickListener { void onClick(View view); }
        static View focused;
        OnKeyListener onKey;
        OnClickListener onClick;
        LinearLayout.LayoutParams layout;
        void setOnKeyListener(OnKeyListener listener) { onKey = listener; }
        boolean requestFocus() { focused = this; return true; }
        boolean key(int code, int action, int repeat) {
            return onKey != null && onKey.onKey(this, code, new KeyEvent(action, repeat));
        }
        void click() { if (onClick != null) onClick.onClick(this); }
    }
    static class TextView extends View {
        String text = "";
        void setText(String value) { text = value; }
    }
    interface Editable extends CharSequence { }
    interface TextWatcher {
        void beforeTextChanged(CharSequence s, int start, int count, int after);
        void onTextChanged(CharSequence s, int start, int before, int count);
        void afterTextChanged(Editable e);
    }
    static class EditText extends TextView {
        final List<TextWatcher> watchers = new ArrayList<TextWatcher>();
        boolean singleLine;
        void setSingleLine(boolean single) { singleLine = single; }
        void addTextChangedListener(TextWatcher watcher) { watchers.add(watcher); }
        @Override void setText(String value) {
            String old = text; super.setText(value);
            for (TextWatcher watcher : watchers) watcher.onTextChanged(value, 0, old.length(), value.length());
        }
    }
    static class Button extends TextView { }
    static class LinearLayout extends View {
        static final int VERTICAL = 1;
        static class LayoutParams {
            final int width, height;
            LayoutParams(int width, int height) { this.width = width; this.height = height; }
        }
        final List<View> children = new ArrayList<View>();
        int orientation;
        LinearLayout(Object ignored) { }
        void setOrientation(int value) { orientation = value; }
        void addView(View child) { children.add(child); }
        void addView(View child, LayoutParams layout) { child.layout = layout; children.add(child); }
    }
    interface FindListener { void found(int index, int total, boolean finished); }
    static class RemoteWebView {
        FindListener listener;
        String query;
        final List<Boolean> directions = new ArrayList<Boolean>();
        int clearCalls;
        void setFindListener(FindListener value) { listener = value; }
        void findAllAsync(String value) { query = value; }
        void findNext(boolean forward) { directions.add(forward); }
        void clearMatches() { clearCalls++; }
    }
    static class AlertDialog {
        static final int BUTTON_NEGATIVE = -2;
        interface OnDismissListener { void dismissed(AlertDialog dialog); }
        static AlertDialog last;
        LinearLayout content;
        String title, negativeText;
        Button negative;
        boolean shown;
        OnDismissListener onDismiss;
        void show() {
            shown = true;
            negative = new Button(); negative.text = negativeText;
            negative.onClick = view -> dismiss();
        }
        Button getButton(int which) {
            check(shown && which == BUTTON_NEGATIVE, "footer must resolve after native dialog show");
            return negative;
        }
        void setOnDismissListener(OnDismissListener listener) { onDismiss = listener; }
        void dismiss() { shown = false; if (onDismiss != null) onDismiss.dismissed(this); }
    }
    static class TvDialogBuilder {
        final AlertDialog dialog = new AlertDialog();
        TvDialogBuilder setTitle(String title) { dialog.title = title; return this; }
        TvDialogBuilder setView(View content) { dialog.content = (LinearLayout)content; return this; }
        TvDialogBuilder setNegativeButton(String title, Object ignored) { dialog.negativeText = title; return this; }
        AlertDialog create() { AlertDialog.last = dialog; return dialog; }
    }
    static class Subject {
        static final int MUTED = 0;
        RemoteWebView web = new RemoteWebView();
        boolean homeVisible;
        int keyboardHides;
        String toast;
        void toast(String value) { toast = value; }
        int dp(int value) { return value; }
        EditText input(String hint, String value) { EditText field = new EditText(); field.text = value; return field; }
        TextView label(String text, int size, int color) { TextView label = new TextView(); label.text = text; return label; }
        Button button(String title, View.OnClickListener action) { Button button = new Button(); button.text = title; button.onClick = action; return button; }
        View padded(View view) { return view; }
        void hideKeyboard() { keyboardHides++; }
        void showTvDialog(AlertDialog dialog) { dialog.show(); }
__ACTUAL_FIND_DIALOG_METHOD__
    }

    public static void main(String[] args) {
        Subject noWeb = new Subject(); noWeb.web = null; noWeb.findDialog();
        check(AlertDialog.last == null && noWeb.toast != null, "no WebView must leave dialog unopened");
        Subject home = new Subject(); home.homeVisible = true; home.findDialog();
        check(AlertDialog.last == null && home.toast != null, "homepage must leave dialog unopened");
        Subject app = new Subject(); app.findDialog();
        AlertDialog dialog = AlertDialog.last;
        check(dialog != null && dialog.shown && dialog.content.orientation == LinearLayout.VERTICAL, "native find dialog attached vertically");
        check(dialog.content.children.size() == 4, "only query, counter, Previous and Next are in custom content");
        EditText query = (EditText)dialog.content.children.get(0);
        TextView counter = (TextView)dialog.content.children.get(1);
        Button previous = (Button)dialog.content.children.get(2);
        Button next = (Button)dialog.content.children.get(3);
        Button complete = dialog.negative;
        check(query.singleLine && View.focused == query, "query starts focused and stays single-line");
        check(previous.layout != null && previous.layout.width == -1 && previous.layout.height == 48, "Previous has local full-width 48dp layout");
        check(next.layout != null && next.layout.width == -1 && next.layout.height == 48, "Next has local full-width 48dp layout");
        check(previous.text.equals("上一个") && next.text.equals("下一个") && complete.text.equals("完成"), "existing action labels preserved");

        View[] controls = {query, previous, next, complete};
        for (int i = 0; i < controls.length - 1; i++) {
            check(View.focused == controls[i], "forward path begins on expected control");
            check(controls[i].key(20, 0, 0) && View.focused == controls[i + 1], "Down reaches the next actual control");
            check(controls[i + 1].key(20, 0, 1) && View.focused == controls[i + 1], "held Down repeat does not skip another control");
            check(controls[i + 1].key(20, 1, 0) && View.focused == controls[i + 1], "Down key-up cannot move focus twice");
        }
        check(complete.key(20, 0, 0) && View.focused == complete, "Down stays at final action");
        for (int i = controls.length - 1; i > 0; i--) {
            check(controls[i].key(19, 0, 0) && View.focused == controls[i - 1], "Up returns to the preceding actual control");
            check(controls[i - 1].key(19, 0, 1) && View.focused == controls[i - 1], "held Up repeat cannot skip a control");
            check(controls[i - 1].key(19, 1, 0) && View.focused == controls[i - 1], "Up key-up cannot move focus twice");
        }
        check(query.key(19, 0, 0) && View.focused == query, "Up stays at first query");
        for (View control : controls) {
            control.requestFocus();
            for (int key : new int[] {21, 22, 23, 66, 4}) {
                check(!control.key(key, 0, 0) && View.focused == control, "Left/Right, activation and Back retain platform handling");
                check(!control.key(key, 1, 0), "unrelated key-up retains platform handling");
            }
        }
        query.setText("Owned query");
        check(app.web.query.equals("Owned query"), "query watcher still invokes actual WebView findAllAsync");
        String initial = counter.text;
        app.web.listener.found(0, 3, false);
        check(counter.text.equals(initial), "unfinished match callback leaves counter unchanged");
        app.web.listener.found(0, 3, true);
        check(counter.text.equals("1 / 3"), "finished callback renders match count");
        app.web.listener.found(0, 0, true);
        check(counter.text.equals("没有匹配"), "zero result callback retains no-match text");
        previous.click(); next.click();
        check(app.web.directions.size() == 2 && !app.web.directions.get(0) && app.web.directions.get(1), "Previous/Next invoke unchanged WebView actions");
        check(app.keyboardHides >= 2, "find actions continue hiding keyboard");
        complete.click();
        check(!dialog.shown && app.web.clearCalls == 1 && app.web.listener == null, "native Complete dismisses, clears matches and removes listener");
        System.out.println("PASS: " + assertions + " actual-method host assertions; no Android rendering/device claim");
    }
}
'''


def main():
    source = SOURCE.read_text(encoding='utf-8')
    start = source.index('    private void findDialog() {')
    end = source.index('    private void searchEngineDialog()', start)
    method = source[start:end].rstrip()
    assert method.count('private void ') == 1, 'Extraction escaped the intended method'
    temporary_root = ROOT / 'build/qa'
    temporary_root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='find-dialog-host-', dir=temporary_root) as directory:
        directory = Path(directory)
        java = directory / 'FindDialogHostHarness.java'
        java.write_text(HARNESS.replace('__ACTUAL_FIND_DIALOG_METHOD__', method), encoding='utf-8')
        for command in (
            [str(JDK / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8', '-d', str(directory), str(java)],
            [str(JDK / 'java.exe'), '-cp', str(directory), 'FindDialogHostHarness'],
        ):
            completed = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                       encoding='utf-8', errors='replace', timeout=45)
            if completed.stdout:
                print(completed.stdout, end='')
            if completed.returncode:
                print(completed.stderr)
                raise SystemExit(completed.returncode)


if __name__ == '__main__':
    main()
