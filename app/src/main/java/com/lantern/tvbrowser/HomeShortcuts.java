package com.lantern.tvbrowser;

import android.content.SharedPreferences;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** User-managed homepage entries with bounded, validated preference storage. */
final class HomeShortcuts {
    static final int LIMIT = 8;

    static final class Entry {
        final String title;
        final String url;
        Entry(String title, String url) { this.title = title; this.url = url; }
    }

    private static final String KEY = "home_shortcuts_v1";
    private static final String RECOVERY_KEY = "home_shortcuts_recovery_v1";
    private final SharedPreferences prefs;
    private final List<Entry> entries = new ArrayList<>();

    HomeShortcuts(SharedPreferences prefs) {
        this.prefs = prefs;
        if (!prefs.contains(KEY)) {
            entries.add(new Entry("百度", "https://www.baidu.com/"));
            entries.add(new Entry("必应", "https://cn.bing.com/"));
            entries.add(new Entry("哔哩哔哩", "https://www.bilibili.com/"));
            entries.add(new Entry("GitHub", "https://github.com/"));
            return;
        }
        Object stored = prefs.getAll().get(KEY);
        String raw = stored instanceof String ? (String) stored : String.valueOf(stored);
        try {
            if (!(stored instanceof String)) throw new IllegalArgumentException();
            JSONArray array = new JSONArray(raw);
            if (array.length() > LIMIT) throw new IllegalArgumentException();
            for (int i = 0; i < array.length(); i++) {
                JSONObject item = array.getJSONObject(i);
                String title = item.getString("title").trim();
                String url = item.getString("url").trim();
                if (!valid(title, url)) throw new IllegalArgumentException();
                entries.add(new Entry(title, url));
            }
        } catch (Exception invalid) {
            if (!prefs.contains(RECOVERY_KEY)) prefs.edit().putString(RECOVERY_KEY, raw).apply();
            entries.clear();
            entries.add(new Entry("百度", "https://www.baidu.com/"));
            entries.add(new Entry("必应", "https://cn.bing.com/"));
            entries.add(new Entry("哔哩哔哩", "https://www.bilibili.com/"));
            entries.add(new Entry("GitHub", "https://github.com/"));
        }
    }

    List<Entry> entries() { return Collections.unmodifiableList(new ArrayList<>(entries)); }

    static String suggestedTitle(String title, String url) {
        String value = normalizeTitle(title);
        if (value.isEmpty()) value = normalizeTitle(UrlUtils.displayHost(url));
        return value.isEmpty() ? "网页" : value;
    }

    private static String normalizeTitle(String value) {
        if (value == null) return "";
        StringBuilder normalized = new StringBuilder();
        boolean pendingSpace = false;
        for (int offset = 0; offset < value.length();) {
            int codePoint = value.codePointAt(offset);
            offset += Character.charCount(codePoint);
            if (Character.isISOControl(codePoint) || Character.isWhitespace(codePoint)) {
                pendingSpace = normalized.length() > 0;
                continue;
            }
            int extra = Character.charCount(codePoint) + (pendingSpace ? 1 : 0);
            if (normalized.length() + extra > 48) break;
            if (pendingSpace) normalized.append(' ');
            normalized.appendCodePoint(codePoint);
            pendingSpace = false;
        }
        return normalized.toString();
    }

    boolean add(String title, String url) {
        if (entries.size() >= LIMIT || !valid(title, url)) return false;
        entries.add(new Entry(title.trim(), url.trim()));
        if (save()) return true;
        entries.remove(entries.size() - 1);
        return false;
    }

    boolean update(int index, String title, String url) {
        if (!validIndex(index) || !valid(title, url)) return false;
        Entry old = entries.set(index, new Entry(title.trim(), url.trim()));
        if (save()) return true;
        entries.set(index, old);
        return false;
    }

    boolean remove(int index) {
        if (!validIndex(index)) return false;
        Entry old = entries.remove(index);
        if (save()) return true;
        entries.add(index, old);
        return false;
    }

    boolean move(int index, int delta) {
        int target = index + delta;
        if (!validIndex(index) || target < 0 || target >= entries.size()) return false;
        Collections.swap(entries, index, target);
        if (save()) return true;
        Collections.swap(entries, index, target);
        return false;
    }

    private boolean validIndex(int index) { return index >= 0 && index < entries.size(); }
    private static boolean valid(String title, String url) {
        if (title == null || title.trim().isEmpty() || title.trim().length() > 48
                || url == null || url.trim().length() > 8192 || !UrlUtils.isHttpUrl(url.trim())) return false;
        for (int i = 0; i < title.length(); i++) if (Character.isISOControl(title.charAt(i))) return false;
        return true;
    }

    private boolean save() {
        try {
            JSONArray array = new JSONArray();
            for (Entry entry : entries) array.put(new JSONObject().put("title", entry.title).put("url", entry.url));
            return prefs.edit().putString(KEY, array.toString()).commit();
        } catch (Exception error) { return false; }
    }
}
