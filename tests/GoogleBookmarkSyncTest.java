package com.lantern.tvbrowser;

import java.util.HashSet;
import java.util.Set;
import org.json.JSONArray;
import org.json.JSONObject;

public final class GoogleBookmarkSyncTest {
    private static int checks;

    public static void main(String[] args) throws Exception {
        check(GoogleBookmarkSync.fileNameFor("0123456789abcdef0123456789abcdef")
                .equals("lantern-bookmarks-v1-0123456789abcdef0123456789abcdef.json"),
                "stable per-install file name");
        check(GoogleBookmarkSync.isManagedFileName(GoogleBookmarkSync.LEGACY_FILE),
                "legacy snapshot remains readable");
        check(GoogleBookmarkSync.isManagedFileName("lantern-bookmarks-v1-0123456789abcdef0123456789abcdef.json")
                && !GoogleBookmarkSync.isManagedFileName("lantern-bookmarks-v1-personal.json"),
                "only generated snapshots are accepted");

        JSONArray merged = new JSONArray();
        Set<String> urls = new HashSet<>();
        GoogleBookmarkSync.appendRemote(merged, urls, snapshot("https://base.test/", "https://device-a.test/"));
        GoogleBookmarkSync.appendRemote(merged, urls, snapshot("https://base.test/", "https://device-b.test/"));
        check(merged.length() == 3 && urls.contains("https://device-a.test/")
                && urls.contains("https://device-b.test/"),
                "concurrent device snapshots merge without losing either update");
        int before = merged.length();
        try {
            GoogleBookmarkSync.appendRemote(merged, urls,
                    new JSONObject().put("app", "other").put("schema", BrowserStore.SCHEMA)
                            .put("bookmarks", new JSONArray().put(bookmark("https://invalid.test/"))).toString());
            throw new AssertionError("invalid app identity was accepted");
        } catch (Exception expected) {
            check(merged.length() == before, "invalid snapshot leaves accumulated data unchanged");
        }

        System.out.println("GoogleBookmarkSync: " + checks + " checks passed");
    }

    private static String snapshot(String... urls) throws Exception {
        JSONArray items = new JSONArray();
        for (String url : urls) items.put(bookmark(url));
        return new JSONObject().put("app", "com.lantern.tvbrowser")
                .put("schema", BrowserStore.SCHEMA).put("bookmarks", items).toString();
    }

    private static JSONObject bookmark(String url) throws Exception {
        return new JSONObject().put("url", url).put("title", url);
    }

    private static void check(boolean ok, String label) {
        checks++;
        if (!ok) throw new AssertionError(label);
    }
}
