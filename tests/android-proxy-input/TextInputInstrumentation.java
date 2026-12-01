package com.lantern.tvproxy.inputqa;

import android.app.Instrumentation;
import android.app.Activity;
import android.app.UiAutomation;
import android.os.Bundle;
import android.os.SystemClock;
import android.util.Base64;
import android.view.InputDevice;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.accessibility.AccessibilityNodeInfo;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

/** Temporary, self-targeted QA helper: uses real accessibility text actions. */
public final class TextInputInstrumentation extends Instrumentation {
    private Bundle args;
    @Override public void onCreate(Bundle arguments) {
        args = arguments;
        super.onCreate(arguments);
        start();
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            if (args != null && "true".equals(args.getString("profile_menu_ack"))) {
                profileMenu(result);
                return;
            }
            if (args != null && "true".equals(args.getString("network_probe_ack"))) {
                probe(result);
                return;
            }
            if (args == null || !"true".equals(args.getString("exact_input_ack"))) throw new Exception();
            String name = decode("name64"), source = decode("source64");
            if (!name.matches("Private-Subscription-[1-9][0-9]*")) throw new Exception();
            java.net.URI uri = new java.net.URI(source);
            if (!("https".equals(uri.getScheme()) || "http".equals(uri.getScheme()))
                    || uri.getHost() == null || uri.getUserInfo() != null) throw new Exception();
            List<AccessibilityNodeInfo> fields = fields();
            for (AccessibilityNodeInfo field : fields) {
                CharSequence value = field.getText();
                if (value != null && value.length() > 0 && !field.isShowingHintText()) throw new Exception();
            }
            if (!set(fields.get(0), name) || !set(fields.get(1), source)) throw new Exception();
            awaitExactFields(name, source);
            result.putString("exact_fields_verified", "true");
            finish(Activity.RESULT_OK, result);
        } catch (Exception ignored) {
            result.putString("exact_fields_verified", "false");
            finish(Activity.RESULT_CANCELED, result);
        }
    }
    private String decode(String key) {
        return new String(Base64.decode(args.getString(key, ""), Base64.NO_WRAP), StandardCharsets.UTF_8);
    }
    private void profileMenu(Bundle result) {
        boolean downAttempted = false, downInjected = false, upInjected = false;
        long downTime = 0;
        UiAutomation automation = null;
        result.putBoolean("profile_menu_matched", false);
        result.putBoolean("profile_menu_focused", false);
        try {
            String expected = decode("expected_label64");
            if (expected.isEmpty() || expected.length() > 4096) throw new IllegalArgumentException();
            AccessibilityNodeInfo target = profileButton(expected);
            result.putBoolean("profile_menu_matched", true);
            if (!target.performAction(AccessibilityNodeInfo.ACTION_FOCUS)) throw new IllegalStateException();
            long deadline = SystemClock.uptimeMillis() + 1500;
            do {
                target = profileButton(expected);
                if (target.refresh() && target.isFocused()) break;
                SystemClock.sleep(100);
            } while (SystemClock.uptimeMillis() < deadline);
            // Read the active root and unique exact card once more immediately
            // before injecting a real remote-select key. Focus failure never
            // falls back to a coordinate or another input action.
            target = profileButton(expected);
            if (!target.refresh() || !target.isFocused()) throw new IllegalStateException();
            result.putBoolean("profile_menu_focused", true);
            automation = getUiAutomation();
            downTime = SystemClock.uptimeMillis();
            downAttempted = true;
            downInjected = automation.injectInputEvent(new KeyEvent(downTime, downTime,
                    KeyEvent.ACTION_DOWN, KeyEvent.KEYCODE_DPAD_CENTER, 0, 0,
                    KeyCharacterMap.VIRTUAL_KEYBOARD, 0, KeyEvent.FLAG_FROM_SYSTEM,
                    InputDevice.SOURCE_DPAD), true);
            if (!downInjected) throw new IllegalStateException();
            SystemClock.sleep(900);
        } catch (Exception ignored) {
            // Private card text, UI trees and exception messages never leave
            // this helper. The caller must verify the observed menu separately.
        } finally {
            if (downAttempted && automation != null) {
                try {
                    upInjected = automation.injectInputEvent(new KeyEvent(downTime, SystemClock.uptimeMillis(),
                            KeyEvent.ACTION_UP, KeyEvent.KEYCODE_DPAD_CENTER, 0, 0,
                            KeyCharacterMap.VIRTUAL_KEYBOARD, 0, KeyEvent.FLAG_FROM_SYSTEM,
                            InputDevice.SOURCE_DPAD), true);
                } catch (Exception ignored) {}
            }
            result.putBoolean("profile_menu_key_down_injected", downInjected);
            result.putBoolean("profile_menu_key_up_injected", upInjected);
            result.putString("profile_menu_gesture", downInjected && upInjected ? "sent" : "not_completed");
            finish(downInjected && upInjected ? Activity.RESULT_OK : Activity.RESULT_CANCELED, result);
        }
    }
    private AccessibilityNodeInfo profileButton(String expected) {
        AccessibilityNodeInfo root = getUiAutomation().getRootInActiveWindow();
        if (root == null || !root.refresh()
                || !"com.follow.clash".contentEquals(root.getPackageName())) throw new SecurityException();
        List<AccessibilityNodeInfo> matches = new ArrayList<>();
        collectProfileButtons(root, expected, matches);
        if (matches.size() != 1) throw new SecurityException();
        return matches.get(0);
    }
    private void collectProfileButtons(AccessibilityNodeInfo node, String expected, List<AccessibilityNodeInfo> matches) {
        if ("android.widget.Button".contentEquals(node.getClassName()) && node.isEnabled()
                && node.isVisibleToUser() && "com.follow.clash".contentEquals(node.getPackageName())
                && (expected.equals(String.valueOf(node.getText()))
                    || expected.equals(String.valueOf(node.getContentDescription())))) matches.add(node);
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            if (child != null) collectProfileButtons(child, expected, matches);
        }
    }
    private void probe(Bundle result) {
        java.net.HttpURLConnection connection = null;
        try {
            java.net.URI uri = new java.net.URI(decode("source64"));
            if (!"https".equals(uri.getScheme()) || uri.getHost() == null || uri.getUserInfo() != null) throw new IllegalArgumentException();
            if ("true".equals(args.getString("underlying_wifi"))) {
                android.net.ConnectivityManager manager = (android.net.ConnectivityManager) getTargetContext().getSystemService(android.content.Context.CONNECTIVITY_SERVICE);
                android.net.Network wifi = null;
                for (android.net.Network network : manager.getAllNetworks()) {
                    android.net.NetworkCapabilities caps = manager.getNetworkCapabilities(network);
                    if (caps != null && caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)
                            && !caps.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)) { wifi = network; break; }
                }
                if (wifi == null) throw new IllegalStateException();
                connection = (java.net.HttpURLConnection) wifi.openConnection(uri.toURL());
            } else {
                connection = (java.net.HttpURLConnection) uri.toURL().openConnection();
            }
            connection.setConnectTimeout(15000);
            connection.setReadTimeout(20000);
            connection.setInstanceFollowRedirects(false);
            connection.setRequestProperty("User-Agent", "ClashMeta/1.18");
            result.putInt("http_status", connection.getResponseCode());
            result.putString("network_probe", "http_response");
        } catch (Exception error) {
            StringBuilder types = new StringBuilder();
            for (Throwable current = error; current != null && types.length() < 400; current = current.getCause()) {
                if (types.length() > 0) types.append("/");
                types.append(current.getClass().getSimpleName());
            }
            result.putString("failure_types", types.toString());
            String message = String.valueOf(error.getMessage()).toUpperCase(java.util.Locale.ROOT);
            for (String marker : new String[]{"CERTIFICATE", "TRUST", "CONNECTION CLOSED", "RESET", "WRONG_VERSION_NUMBER", "HANDSHAKE_FAILURE", "HANDSHAKE ABORTED", "READ ERROR", "EOF"})
                if (message.contains(marker)) result.putString("failure_" + marker.toLowerCase(java.util.Locale.ROOT).replace(' ', '_'), "true");
            result.putString("network_probe", "failed");
        } finally {
            if (connection != null) connection.disconnect();
            finish(Activity.RESULT_OK, result);
        }
    }
    private boolean set(AccessibilityNodeInfo field, String value) {
        if (!field.refresh() || !field.isEnabled() || !field.isVisibleToUser()
                || !field.isEditable() || !"com.lantern.tvproxy".contentEquals(field.getPackageName())) return false;
        Bundle extras = new Bundle();
        extras.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE, value);
        return field.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT, extras);
    }
    private void awaitExactFields(String name, String source) throws Exception {
        long deadline = SystemClock.uptimeMillis() + 3000;
        do {
            try {
                List<AccessibilityNodeInfo> current = fields();
                if (current.get(0).refresh() && current.get(1).refresh()
                        && name.equals(String.valueOf(current.get(0).getText()))
                        && source.equals(String.valueOf(current.get(1).getText()))) return;
            } catch (IllegalStateException transientUi) {
                // Read-only retries tolerate accessibility cache updates;
                // wrong-package/title checks still fail immediately.
            }
            SystemClock.sleep(100);
        } while (SystemClock.uptimeMillis() < deadline);
        throw new IllegalStateException();
    }
    private List<AccessibilityNodeInfo> fields() throws Exception {
        AccessibilityNodeInfo root = getUiAutomation().getRootInActiveWindow();
        if (root == null || !root.refresh()) throw new IllegalStateException();
        if (!"com.lantern.tvproxy".contentEquals(root.getPackageName())) throw new SecurityException();
        boolean titled = false;
        for (AccessibilityNodeInfo title : root.findAccessibilityNodeInfosByViewId("android:id/alertTitle")) {
            if (title.isVisibleToUser() && "添加订阅".contentEquals(title.getText())) titled = true;
        }
        if (!titled) throw new SecurityException();
        List<AccessibilityNodeInfo> found = new ArrayList<>();
        collect(root, found);
        if (found.size() != 2) throw new IllegalStateException();
        return found;
    }
    private void collect(AccessibilityNodeInfo node, List<AccessibilityNodeInfo> found) {
        if ("android.widget.EditText".contentEquals(node.getClassName()) && node.isEnabled()
                && node.isVisibleToUser() && node.isEditable()
                && "com.lantern.tvproxy".contentEquals(node.getPackageName())) found.add(node);
        for (int i = 0; i < node.getChildCount(); i++) {
            AccessibilityNodeInfo child = node.getChild(i);
            if (child != null) collect(child, found);
        }
    }
}
