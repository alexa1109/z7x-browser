package com.lantern.tvbrowser;

import android.content.SharedPreferences;
import android.os.Bundle;
import java.util.ArrayList;
import java.util.List;
import org.json.JSONArray;
import org.json.JSONObject;

/** One live WebView. Inactive tabs retain navigation state in RAM and URLs on disk. */
final class BrowserTabs {
    static final int LIMIT = 8;
    static final class Tab {
        String url = "", title = "新标签页";
        boolean home = true;
        int x, y;
        Bundle state;
    }
    final List<Tab> items = new ArrayList<>();
    int selected;
    Tab closed;
    private final SharedPreferences prefs;
    BrowserTabs(SharedPreferences prefs) {
        this.prefs = prefs;
        if (!prefs.contains("tabs_v1")) {
            items.add(new Tab());
            return;
        }
        try {
            JSONArray list = new JSONArray(prefs.getString("tabs_v1", "[]"));
            if (list.length() == 0) throw new IllegalArgumentException();
            if (list.length() > LIMIT) throw new IllegalArgumentException();
            for (int i = 0; i < list.length(); i++) {
                JSONObject data = list.getJSONObject(i);
                Tab tab = new Tab();
                tab.url = data.optString("url"); tab.title = data.optString("title", "新标签页");
                if (!tab.url.isEmpty() && !UrlUtils.isHttpUrl(tab.url)) throw new IllegalArgumentException();
                tab.home = data.optBoolean("home", tab.url.isEmpty()); items.add(tab);
            }
            selected = Math.max(0, Math.min(prefs.getInt("tab_selected", 0), items.size() - 1));
        } catch (Exception error) {
            if (!prefs.contains("tabs_recovery_v1")) prefs.edit().putString("tabs_recovery_v1", String.valueOf(prefs.getAll().get("tabs_v1"))).apply();
            items.clear(); selected = 0;
        }
        if (items.isEmpty()) items.add(new Tab());
    }
    Tab current() { return items.get(selected); }
    void save() {
        try {
            if (items.isEmpty() || items.size() > LIMIT || selected < 0 || selected >= items.size()) return;
            JSONArray list = new JSONArray();
            for (Tab tab : items) {
                if (tab.url != null && !tab.url.isEmpty() && !UrlUtils.isHttpUrl(tab.url)) return;
                list.put(new JSONObject().put("url", tab.url == null ? "" : tab.url)
                        .put("title", tab.title == null ? "新标签页" : tab.title).put("home", tab.home));
            }
            prefs.edit().putString("tabs_v1", list.toString()).putInt("tab_selected", selected).apply();
        } catch (Exception ignored) { }
    }
}
