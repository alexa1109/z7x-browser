package com.lantern.tvbrowser;

import android.content.SharedPreferences;
import java.util.HashMap;
import java.util.Map;

/** Persistence and validation coverage for the editable home shortcuts. */
public final class HomeShortcutsTest {
    private static int checks;

    public static void main(String[] args) {
        defaultsAndCrud();
        orderAndLimits();
        suggestedTitles();
        damagedDataRecovery();
        System.out.println("HomeShortcuts: " + checks + " checks passed");
    }

    private static void defaultsAndCrud() {
        Memory prefs = new Memory(); HomeShortcuts links = new HomeShortcuts(prefs);
        equal(4, links.entries().size()); equal(false, prefs.contains("home_shortcuts_v1"));
        truth(links.add("Example", "https://example.com/path"));
        equal(5, new HomeShortcuts(prefs).entries().size());
        truth(links.update(4, "Example Home", "http://example.org"));
        equal("Example Home", new HomeShortcuts(prefs).entries().get(4).title);
        truth(!links.update(4, "", "javascript:alert(1)"));
        truth(!links.add("Multi\nline", "https://invalid.example"));
        equal("http://example.org", links.entries().get(4).url);
        truth(links.remove(4)); equal(4, new HomeShortcuts(prefs).entries().size());
        truth(!links.remove(-1));
    }

    private static void orderAndLimits() {
        Memory prefs = new Memory(); HomeShortcuts links = new HomeShortcuts(prefs);
        truth(links.move(3, -3)); equal("GitHub", new HomeShortcuts(prefs).entries().get(0).title);
        truth(!links.move(0, -1)); truth(!links.move(1, 5));
        truth(links.add("Five", "https://five.example"));
        truth(links.add("Six", "https://six.example"));
        truth(links.add("Seven", "https://seven.example"));
        truth(links.add("Eight", "https://eight.example"));
        equal(HomeShortcuts.LIMIT, links.entries().size());
        truth(!links.add("Nine", "https://nine.example"));
        truth(links.remove(0)); truth(links.add("Nine", "https://nine.example"));
        for (int i = 0; i < HomeShortcuts.LIMIT; i++) truth(links.remove(0));
        equal(0, links.entries().size());
        equal(0, new HomeShortcuts(prefs).entries().size());
    }

    private static void damagedDataRecovery() {
        Memory prefs = new Memory(); String raw = "[{broken";
        prefs.edit().putString("home_shortcuts_v1", raw).apply();
        HomeShortcuts links = new HomeShortcuts(prefs);
        equal(4, links.entries().size()); equal(raw, prefs.getString("home_shortcuts_recovery_v1", ""));
        equal(raw, prefs.getString("home_shortcuts_v1", ""));
        Memory wrongType = new Memory(); wrongType.data.put("home_shortcuts_v1", 7);
        HomeShortcuts fallback = new HomeShortcuts(wrongType);
        equal(4, fallback.entries().size()); equal(7, wrongType.data.get("home_shortcuts_v1"));
        equal("7", wrongType.getString("home_shortcuts_recovery_v1", ""));
    }

    private static void suggestedTitles() {
        equal("Example page", HomeShortcuts.suggestedTitle(" Example\n page ", "https://example.com/path"));
        equal("example.com", HomeShortcuts.suggestedTitle("   ", "https://example.com/path"));
        String longTitle = new String(new char[47]).replace('\0', 'x') + "😀tail";
        String clipped = HomeShortcuts.suggestedTitle(longTitle, "https://example.com/");
        equal(47, clipped.length());
        truth(!Character.isHighSurrogate(clipped.charAt(clipped.length() - 1)));
    }

    private static void truth(boolean value) { checks++; if (!value) throw new AssertionError("Check " + checks + " failed"); }
    private static void equal(Object expected, Object actual) { checks++; if (!expected.equals(actual)) throw new AssertionError("Expected <"+expected+"> but was <"+actual+">"); }

    private static final class Memory implements SharedPreferences {
        private final Map<String,Object> data = new HashMap<>();
        public synchronized Map<String,?> getAll() { return new HashMap<>(data); }
        public synchronized boolean contains(String key) { return data.containsKey(key); }
        public synchronized String getString(String key, String fallback) { Object value=data.get(key); return value instanceof String?(String)value:fallback; }
        public synchronized int getInt(String key, int fallback) { Object value=data.get(key); return value instanceof Integer?(Integer)value:fallback; }
        public Editor edit() { return new Editor() {
            private final Map<String,Object> pending = new HashMap<>();
            public Editor putInt(String key,int value) { pending.put(key,value); return this; }
            public Editor putLong(String key,long value) { pending.put(key,value); return this; }
            public Editor putString(String key,String value) { pending.put(key,value); return this; }
            public void apply() { synchronized(Memory.this) { data.putAll(pending); } }
            public boolean commit() { apply(); return true; }
        }; }
    }
}
