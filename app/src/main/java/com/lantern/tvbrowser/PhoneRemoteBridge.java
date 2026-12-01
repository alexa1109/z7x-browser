package com.lantern.tvbrowser;

import android.app.Activity;
import android.app.Dialog;
import android.os.SystemClock;
import android.view.KeyEvent;
import android.view.View;
import android.widget.EditText;
import java.lang.ref.WeakReference;
import java.util.ArrayList;

/** Routes paired phone input only to this application's foreground window. */
final class PhoneRemoteBridge {
    private static WeakReference<Activity> foreground = new WeakReference<>(null);
    private static final ArrayList<WeakReference<Dialog>> dialogs = new ArrayList<>();

    static void active(Activity value) { foreground = new WeakReference<>(value); }
    static void inactive(Activity value) { if (foreground.get() == value) foreground.clear(); }
    static void dialog(Activity owner, Dialog value) {
        value.setOwnerActivity(owner); dialogs.add(new WeakReference<>(value));
        // Dead windows are removed here as well as before every command.
        currentDialog(owner);
    }
    private static Dialog currentDialog(Activity owner) {
        Dialog current = null;
        for (int i = dialogs.size() - 1; i >= 0; i--) {
            Dialog value = dialogs.get(i).get();
            if (value == null || !value.isShowing()) { dialogs.remove(i); continue; }
            if (current == null && value.getOwnerActivity() == owner) current = value;
        }
        return current;
    }
    static boolean dispatch(String action, String text) {
        Activity owner = foreground.get();
        if (owner == null || owner.isFinishing() || owner.isDestroyed()) return false;
        Dialog dialog = currentDialog(owner);
        if ("text".equals(action)) {
            View focused = dialog != null ? dialog.getCurrentFocus() : owner.getCurrentFocus();
            if (!(focused instanceof EditText) || !focused.isEnabled() || text == null || text.length() > 4096) return false;
            EditText input = (EditText) focused; input.setText(text); input.setSelection(input.length()); return true;
        }
        if ("address".equals(action)) {
            if (text == null || text.trim().isEmpty() || text.length() > 4096) return false;
            if (!(owner instanceof MainActivity) && !(owner instanceof MultiWindowActivity)) return false;
            if (dialog != null) dialog.dismiss();
            if (owner instanceof MainActivity) ((MainActivity) owner).openFromPhone(text);
            else ((MultiWindowActivity) owner).openFromPhone(text);
            return true;
        }
        int code;
        switch (action) {
            case "up": code = KeyEvent.KEYCODE_DPAD_UP; break;
            case "down": code = KeyEvent.KEYCODE_DPAD_DOWN; break;
            case "left": code = KeyEvent.KEYCODE_DPAD_LEFT; break;
            case "right": code = KeyEvent.KEYCODE_DPAD_RIGHT; break;
            case "ok": code = KeyEvent.KEYCODE_DPAD_CENTER; break;
            case "back": code = KeyEvent.KEYCODE_BACK; break;
            case "menu": code = KeyEvent.KEYCODE_MENU; break;
            case "pageup": code = KeyEvent.KEYCODE_PAGE_UP; break;
            case "pagedown": code = KeyEvent.KEYCODE_PAGE_DOWN; break;
            default: return false;
        }
        long now = SystemClock.uptimeMillis();
        KeyEvent down = new KeyEvent(now, now, KeyEvent.ACTION_DOWN, code, 0);
        KeyEvent up = new KeyEvent(now, now + 1, KeyEvent.ACTION_UP, code, 0);
        if (dialog != null) { dialog.dispatchKeyEvent(down); dialog.dispatchKeyEvent(up); }
        else {
            if (code == KeyEvent.KEYCODE_BACK) owner.onBackPressed();
            else { owner.dispatchKeyEvent(down); owner.dispatchKeyEvent(up); }
        }
        return true;
    }
}
