package com.lantern.tvbrowser;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

/** Validates and merges independent Drive snapshots without overwriting another installation. */
final class GoogleBookmarkSync {
    static final String LEGACY_FILE = "lantern-bookmarks-v1.json";
    private static final String FILE_PREFIX = "lantern-bookmarks-v1-";

    private GoogleBookmarkSync() {}

    static String fileNameFor(String installationId) {
        if (installationId == null || !installationId.matches("[a-f0-9]{32}")) {
            throw new IllegalArgumentException("Invalid installation id");
        }
        return FILE_PREFIX + installationId + ".json";
    }

    static boolean isManagedFileName(String name) {
        return LEGACY_FILE.equals(name)
                || (name != null && name.matches("lantern-bookmarks-v1-[a-f0-9]{32}\\.json"));
    }

    static void appendRemote(JSONArray target, Set<String> urls, String text) throws Exception {
        JSONObject root = new JSONObject(text);
        if (!"com.lantern.tvbrowser".equals(root.optString("app"))
                || root.optInt("schema", -1) != BrowserStore.SCHEMA) {
            throw new Exception("云端收藏版本不兼容，未更改本机收藏");
        }

        JSONArray source = root.optJSONArray("bookmarks");
        if (source == null || source.length() > 200) {
            throw new Exception("云端收藏数据无效，未更改本机收藏");
        }

        List<JSONObject> additions = new ArrayList<>();
        Set<String> newUrls = new HashSet<>();
        for (int i = 0; i < source.length(); i++) {
            JSONObject entry = source.getJSONObject(i);
            String url = entry.optString("url", "");
            if (url.isEmpty()) throw new Exception("云端收藏数据无效，未更改本机收藏");
            if (!urls.contains(url) && newUrls.add(url)) additions.add(entry);
        }
        if (target.length() + additions.size() > 200) {
            throw new Exception("合并后的云端收藏超过 200 项，未更改本机收藏");
        }
        for (JSONObject entry : additions) target.put(entry);
        urls.addAll(newUrls);
    }
}
