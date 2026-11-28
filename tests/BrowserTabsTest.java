package com.lantern.tvbrowser;

import android.content.SharedPreferences;
import java.util.HashMap;
import java.util.Map;

/** Persistence and recovery checks for the browser's bounded tab list. */
public final class BrowserTabsTest {
    private static int checks;

    public static void main(String[] args) {
        restoresAndClampsSelection();
        startsCleanWithoutRecoveryBackup();
        rejectsCorruptionWithoutOverwritingIt();
        validatesWritesAndLimit();
        System.out.println("BrowserTabs: " + checks + " checks passed");
    }

    private static void startsCleanWithoutRecoveryBackup() {
        Memory prefs = new Memory();
        BrowserTabs tabs = new BrowserTabs(prefs);
        equal(1, tabs.items.size()); equal(true, tabs.current().home);
        equal(false, prefs.contains("tabs_recovery_v1"));
        equal(false, prefs.contains("tabs_v1"));
        tabs.save(); equal(1, new BrowserTabs(prefs).items.size());
    }

    private static void restoresAndClampsSelection() {
        Memory prefs = new Memory();
        prefs.edit().putString("tabs_v1", "[{\"url\":\"https://one.example\",\"title\":\"One\"},{\"url\":\"\",\"home\":true}]")
                .putInt("tab_selected", 9).apply();
        BrowserTabs tabs = new BrowserTabs(prefs);
        equal(2, tabs.items.size()); equal(1, tabs.selected); equal("One", tabs.items.get(0).title);
        tabs.selected = 0; tabs.save();
        BrowserTabs restored = new BrowserTabs(prefs);
        equal(0, restored.selected); equal("https://one.example", restored.current().url);
    }

    private static void rejectsCorruptionWithoutOverwritingIt() {
        Memory prefs = new Memory(); String broken = "[{broken";
        prefs.edit().putString("tabs_v1", broken).apply();
        BrowserTabs tabs = new BrowserTabs(prefs);
        equal(1, tabs.items.size()); equal(broken, prefs.getString("tabs_v1", ""));
        equal(broken, prefs.getString("tabs_recovery_v1", ""));
    }

    private static void validatesWritesAndLimit() {
        Memory prefs = new Memory(); BrowserTabs tabs = new BrowserTabs(prefs);
        for (int i=1;i<BrowserTabs.LIMIT;i++) tabs.items.add(new BrowserTabs.Tab());
        tabs.selected = BrowserTabs.LIMIT - 1; tabs.save();
        equal(BrowserTabs.LIMIT, new BrowserTabs(prefs).items.size());
        String before = prefs.getString("tabs_v1", "");
        tabs.items.add(new BrowserTabs.Tab()); tabs.save(); equal(before, prefs.getString("tabs_v1", ""));
        tabs.items.remove(tabs.items.size()-1); tabs.current().url="javascript:alert(1)"; tabs.save();
        equal(before, prefs.getString("tabs_v1", ""));
    }

    private static void equal(Object expected, Object actual) {
        checks++; if (!expected.equals(actual)) throw new AssertionError("Expected <"+expected+"> but was <"+actual+">");
    }

    private static final class Memory implements SharedPreferences {
        private final Map<String,Object> data=new HashMap<>();
        public synchronized Map<String,?> getAll(){ return new HashMap<>(data); }
        public synchronized boolean contains(String key){ return data.containsKey(key); }
        public synchronized String getString(String key,String fallback){ Object v=data.get(key); return v instanceof String?(String)v:fallback; }
        public synchronized int getInt(String key,int fallback){ Object v=data.get(key); return v instanceof Integer?(Integer)v:fallback; }
        public Editor edit(){ return new Editor(){
            private final Map<String,Object> pending=new HashMap<>();
            public Editor putInt(String key,int value){pending.put(key,value);return this;}
            public Editor putLong(String key,long value){pending.put(key,value);return this;}
            public Editor putString(String key,String value){pending.put(key,value);return this;}
            public void apply(){synchronized(Memory.this){data.putAll(pending);}}
            public boolean commit(){apply();return true;}
        };}
    }
}
