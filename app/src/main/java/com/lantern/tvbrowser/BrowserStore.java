package com.lantern.tvbrowser;

import android.content.Context;
import android.content.SharedPreferences;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;

/** Versioned local data. Incompatible or damaged source data is never overwritten. */
public final class BrowserStore {
    public static final int SCHEMA = 1;
    private static final int MAX_BOOKMARKS = 200;
    private static final int MAX_HISTORY = 150;
    private static final int MAX_URL = 8192;
    private static final int MAX_TITLE = 512;
    private final SharedPreferences prefs;
    private final boolean readOnly;

    public BrowserStore(Context context) {
        prefs = context.getSharedPreferences("lantern_browser_v1", Context.MODE_PRIVATE);
        if (!prefs.contains("schema")) {
            prefs.edit().putInt("schema", SCHEMA).apply();
            readOnly = false;
        } else {
            Object version = prefs.getAll().get("schema");
            // There is no older schema migration in version 1. Never guess its format.
            readOnly = !(version instanceof Integer) || ((Integer) version) != SCHEMA;
        }
    }

    public SharedPreferences preferences() { return prefs; }

    public synchronized boolean isReadOnly() { return readOnly; }

    public static final class Entry {
        public final String title, url;
        public Entry(String title, String url) { this.title = title; this.url = url; }
    }

    public synchronized List<Entry> entries(String key) {
        if (readOnly || !isCollection(key)) return new ArrayList<>();
        try {
            return readEntries(key);
        } catch (Exception error) {
            preserveCorruptSource(key);
            return new ArrayList<>();
        }
    }

    /** False means no change was made: unsupported data, corruption, bad input, or capacity. */
    public synchronized boolean add(String key, String title, String url) {
        if (readOnly || !isCollection(key) || !validUrl(url)) return false;
        final List<Entry> list;
        try {
            list = readEntries(key);
        } catch (Exception error) {
            preserveCorruptSource(key);
            return false;
        }
        for (int i = list.size() - 1; i >= 0; i--) {
            if (list.get(i).url.equals(url)) list.remove(i);
        }
        // Bookmarks are user-owned data. A full collection must not silently evict one.
        if ("bookmarks".equals(key) && list.size() >= MAX_BOOKMARKS) return false;
        list.add(0, new Entry(cleanTitle(title, url), url));
        if ("history".equals(key)) {
            while (list.size() > MAX_HISTORY) list.remove(list.size() - 1);
        }
        try {
            save(key, list);
            return true;
        } catch (Exception error) {
            return false;
        }
    }

    public synchronized boolean remove(String key, String url) {
        if (readOnly || !isCollection(key) || url == null) return false;
        final List<Entry> list;
        try {
            list = readEntries(key);
        } catch (Exception error) {
            preserveCorruptSource(key);
            return false;
        }
        boolean changed = false;
        for (int i = list.size() - 1; i >= 0; i--) {
            if (list.get(i).url.equals(url)) {
                list.remove(i);
                changed = true;
            }
        }
        if (!changed) return true;
        try {
            save(key, list);
            return true;
        } catch (Exception error) {
            return false;
        }
    }

    public synchronized String exportBookmarks() throws Exception {
        requireWritableSchema();
        try {
            readEntries("bookmarks");
            return new JSONObject().put("app", "com.lantern.tvbrowser").put("schema", SCHEMA)
                    .put("bookmarks", new JSONArray(rawCollection("bookmarks"))).toString(2);
        } catch (Exception error) {
            preserveCorruptSource("bookmarks");
            throw new IllegalStateException("收藏数据损坏；原始数据及恢复副本均已保留，未导出不完整备份", error);
        }
    }

    /** Validates and merges the complete collection before making one preferences write. */
    public synchronized int importBookmarks(String json) throws Exception {
        requireWritableSchema();
        JSONObject root = new JSONObject(json);
        if (!"com.lantern.tvbrowser".equals(root.optString("app"))
                || root.optInt("schema", -1) != SCHEMA) {
            throw new IllegalArgumentException("备份版本不兼容");
        }
        JSONArray array = root.getJSONArray("bookmarks");
        if (array.length() > MAX_BOOKMARKS) throw new IllegalArgumentException("收藏最多 200 项");
        List<Entry> imported = decodeEntries(array);
        final List<Entry> existing;
        try {
            existing = readEntries("bookmarks");
        } catch (Exception error) {
            preserveCorruptSource("bookmarks");
            throw new IllegalStateException("现有收藏数据损坏；原始数据及恢复副本均已保留，导入没有更改收藏", error);
        }
        LinkedHashMap<String, Entry> merged = new LinkedHashMap<>();
        for (Entry entry : imported) {
            merged.put(entry.url, new Entry(cleanTitle(entry.title, entry.url), entry.url));
        }
        int importedCount = merged.size();
        for (Entry entry : existing) {
            if (!merged.containsKey(entry.url)) merged.put(entry.url, entry);
        }
        if (merged.size() > MAX_BOOKMARKS) {
            throw new IllegalArgumentException("合并后超过 200 项；现有收藏未更改，请先整理收藏再导入");
        }
        save("bookmarks", new ArrayList<>(merged.values()));
        return importedCount;
    }

    private void requireWritableSchema() {
        if (readOnly) throw new IllegalStateException("本机数据版本不兼容；请使用创建这些数据的较新版本，原始数据未更改");
    }

    private static boolean isCollection(String key) {
        return "bookmarks".equals(key) || "history".equals(key);
    }

    private static boolean validUrl(String url) {
        return url != null && url.length() <= MAX_URL && UrlUtils.isHttpUrl(url);
    }

    private static String cleanTitle(String title, String url) {
        if (title == null || title.trim().isEmpty()) return url;
        if (title.length() <= MAX_TITLE) return title;
        int end = MAX_TITLE;
        if (Character.isHighSurrogate(title.charAt(end - 1))) end--;
        return title.substring(0, end);
    }

    private String rawCollection(String key) {
        Object value = prefs.getAll().get(key);
        if (value == null) return "[]";
        if (!(value instanceof String)) throw new IllegalStateException("Invalid collection value type");
        return (String) value;
    }

    private List<Entry> readEntries(String key) throws Exception {
        return decodeEntries(new JSONArray(rawCollection(key)));
    }

    private static List<Entry> decodeEntries(JSONArray array) throws Exception {
        List<Entry> result = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) {
            JSONObject item = array.getJSONObject(i);
            String url = item.getString("url");
            if (!validUrl(url)) throw new IllegalArgumentException("包含无效网址");
            result.add(new Entry(cleanTitle(item.optString("title", url), url), url));
        }
        return result;
    }

    private void save(String key, List<Entry> list) throws Exception {
        JSONArray array = new JSONArray();
        for (Entry entry : list) {
            array.put(new JSONObject().put("title", entry.title).put("url", entry.url));
        }
        prefs.edit().putString(key, array.toString()).apply();
    }

    private void preserveCorruptSource(String key) {
        if (readOnly) return;
        String recoveryKey = "recovery_" + key + "_raw_v1";
        if (prefs.contains(recoveryKey)) return;
        Object raw = prefs.getAll().get(key);
        if (raw == null) return;
        // Keep both the source and the first recovery copy. Never replace either here.
        prefs.edit().putString(recoveryKey, String.valueOf(raw))
                .putString(recoveryKey + "_type", raw.getClass().getSimpleName())
                .putLong(recoveryKey + "_time", System.currentTimeMillis()).apply();
    }
}
