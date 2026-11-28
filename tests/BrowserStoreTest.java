import android.content.Context;
import android.content.SharedPreferences;
import com.lantern.tvbrowser.BrowserStore;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import org.json.JSONArray;
import org.json.JSONObject;

/** Host-side data integrity checks; no Android device, test framework, or network at runtime. */
public final class BrowserStoreTest {
    private static int checks;

    public static void main(String[] args) throws Exception {
        normalMutations();
        collectionCapacity();
        atomicImport();
        corruptDataProtection();
        futureSchemaProtection();
        concurrentMutations();
        System.out.println("BrowserStore: " + checks + " checks passed");
    }

    private static void normalMutations() throws Exception {
        Fixture f = new Fixture();
        same(1, f.prefs.getAll().get("schema"));
        truth(!f.store.isReadOnly());
        truth(f.store.add("bookmarks", "Example", "https://example.com"));
        same(1, f.store.entries("bookmarks").size());
        truth(f.store.add("bookmarks", "Renamed", "https://example.com"));
        same(1, f.store.entries("bookmarks").size());
        same("Renamed", f.store.entries("bookmarks").get(0).title);
        String before = f.raw();
        truth(!f.store.add("bookmarks", "Bad", "javascript:alert(1)"));
        truth(!f.store.add("unexpected", "Bad", "https://example.com"));
        same(before, f.raw());
        StringBuilder longTitle = new StringBuilder();
        for (int i = 0; i < 511; i++) longTitle.append('a');
        longTitle.append("\uD83D\uDE00");
        truth(f.store.add("bookmarks", longTitle.toString(), "https://long.example"));
        same(511, f.store.entries("bookmarks").get(0).title.length());
        truth(f.store.remove("bookmarks", "https://example.com"));
        same(1, f.store.entries("bookmarks").size());
        truth(f.store.remove("bookmarks", "https://missing.example"));
        JSONObject backup = new JSONObject(f.store.exportBookmarks());
        same(1, backup.getInt("schema"));
        same(1, backup.getJSONArray("bookmarks").length());
    }

    private static void collectionCapacity() throws Exception {
        Fixture f = new Fixture();
        for (int i = 0; i < 200; i++) truth(f.store.add("bookmarks", "B" + i, url(i)));
        String original = f.raw();
        truth(!f.store.add("bookmarks", "Must not evict", url(201)));
        same(original, f.raw());
        truth(f.store.add("bookmarks", "Changed", url(100)));
        same(200, f.store.entries("bookmarks").size());
        same("Changed", f.store.entries("bookmarks").get(0).title);
        for (int i = 0; i < 170; i++) truth(f.store.add("history", "H" + i, url(i)));
        same(150, f.store.entries("history").size());
        same(url(169), f.store.entries("history").get(0).url);
        same(url(20), f.store.entries("history").get(149).url);
    }

    private static void atomicImport() throws Exception {
        Fixture f = new Fixture();
        for (int i = 0; i < 199; i++) f.store.add("bookmarks", "B" + i, url(i));
        String before = f.raw();
        int writes = f.prefs.writes;
        rejects(() -> f.store.importBookmarks(backup(entry("One", url(300)), entry("Two", url(301)))));
        same(before, f.raw());
        same(writes, f.prefs.writes);
        same(1, f.store.importBookmarks(backup(entry("One", url(300)))));
        same(writes + 1, f.prefs.writes);
        same(200, f.store.entries("bookmarks").size());
        before = f.raw();
        rejects(() -> f.store.importBookmarks("{\"app\":\"com.lantern.tvbrowser\",\"schema\":2,\"bookmarks\":[]}"));
        same(before, f.raw());
        rejects(() -> f.store.importBookmarks(backup(entry("Bad", "file:///sdcard/private"))));
        same(before, f.raw());
        same(1, f.store.importBookmarks(backup(entry("Duplicate A", url(300)), entry("Duplicate B", url(300)))));
        same(200, f.store.entries("bookmarks").size());
        same("Duplicate B", f.store.entries("bookmarks").get(0).title);
        Fixture roundTrip = new Fixture();
        same(200, roundTrip.store.importBookmarks(f.store.exportBookmarks()));
        same(200, roundTrip.store.entries("bookmarks").size());
    }

    private static void corruptDataProtection() throws Exception {
        Fixture f = new Fixture();
        String corrupted = "[{\"title\":\"Must survive\",\"url\":\"https://survive.example\"}, broken]";
        f.prefs.data.put("bookmarks", corrupted);
        same(0, f.store.entries("bookmarks").size());
        same(corrupted, f.raw());
        same(corrupted, f.prefs.getAll().get("recovery_bookmarks_raw_v1"));
        truth(!f.store.add("bookmarks", "New", url(1)));
        truth(!f.store.remove("bookmarks", "https://survive.example"));
        rejects(() -> f.store.importBookmarks(backup(entry("New", url(1)))));
        rejects(() -> f.store.exportBookmarks());
        same(corrupted, f.raw());
        f.prefs.data.put("bookmarks", "another damaged value");
        truth(!f.store.add("bookmarks", "New", url(1)));
        same("another damaged value", f.raw());
        same(corrupted, f.prefs.getAll().get("recovery_bookmarks_raw_v1"));
        Fixture wrongType = new Fixture();
        wrongType.prefs.data.put("bookmarks", 42);
        truth(!wrongType.store.add("bookmarks", "New", url(1)));
        same(42, wrongType.prefs.getAll().get("bookmarks"));
        same("42", wrongType.prefs.getAll().get("recovery_bookmarks_raw_v1"));
    }

    private static void futureSchemaProtection() throws Exception {
        MemoryContext context = new MemoryContext();
        context.prefs.data.put("schema", 2);
        context.prefs.data.put("bookmarks", "unknown future structure");
        BrowserStore store = new BrowserStore(context);
        truth(store.isReadOnly());
        Map<String, ?> original = context.prefs.getAll();
        same(0, store.entries("bookmarks").size());
        truth(!store.add("bookmarks", "New", url(1)));
        truth(!store.remove("bookmarks", url(1)));
        rejects(() -> store.importBookmarks(backup(entry("New", url(1)))));
        rejects(() -> store.exportBookmarks());
        same(original, context.prefs.getAll());
        same(0, context.prefs.writes);
        context.prefs.data.put("schema", "invalid version");
        truth(new BrowserStore(context).isReadOnly());
    }

    private static void concurrentMutations() throws Exception {
        Fixture f = new Fixture();
        ExecutorService executor = Executors.newFixedThreadPool(4);
        List<Future<?>> tasks = new ArrayList<>();
        try {
            for (int thread = 0; thread < 4; thread++) {
                final int start = thread * 30;
                tasks.add(executor.submit(() -> {
                    for (int i = start; i < start + 30; i++) {
                        if (!f.store.add("bookmarks", "B" + i, url(i))) throw new AssertionError();
                    }
                }));
            }
            for (Future<?> task : tasks) task.get();
            same(120, f.store.entries("bookmarks").size());
            tasks.clear();
            tasks.add(executor.submit(() -> {
                try { f.store.importBookmarks(backup(entry("Imported", url(500)))); }
                catch (Exception error) { throw new AssertionError(error); }
            }));
            tasks.add(executor.submit(() -> {
                if (!f.store.add("bookmarks", "Manual", url(501))) throw new AssertionError();
            }));
            for (Future<?> task : tasks) task.get();
            same(122, f.store.entries("bookmarks").size());
        } finally {
            executor.shutdownNow();
        }
    }

    private static String url(int number) { return "https://b" + number + ".example/"; }

    private static JSONObject entry(String title, String url) throws Exception {
        return new JSONObject().put("title", title).put("url", url);
    }

    private static String backup(JSONObject... entries) throws Exception {
        JSONArray array = new JSONArray();
        for (JSONObject entry : entries) array.put(entry);
        return new JSONObject().put("app", "com.lantern.tvbrowser").put("schema", 1)
                .put("bookmarks", array).toString();
    }

    private interface Work { void run() throws Exception; }

    private static void rejects(Work work) throws Exception {
        checks++;
        try { work.run(); }
        catch (Exception expected) { return; }
        throw new AssertionError("Expected the operation to be refused");
    }

    private static void same(Object expected, Object actual) {
        checks++;
        if (!expected.equals(actual)) throw new AssertionError("Expected <" + expected + "> but was <" + actual + ">");
    }

    private static void truth(boolean value) {
        checks++;
        if (!value) throw new AssertionError("Check " + checks + " failed");
    }

    private static final class Fixture {
        final MemoryContext context = new MemoryContext();
        final MemoryPreferences prefs = context.prefs;
        final BrowserStore store = new BrowserStore(context);
        String raw() { return (String) prefs.getAll().get("bookmarks"); }
    }

    private static final class MemoryContext extends Context {
        final MemoryPreferences prefs = new MemoryPreferences();
        @Override public SharedPreferences getSharedPreferences(String name, int mode) { return prefs; }
    }

    private static final class MemoryPreferences implements SharedPreferences {
        final Map<String, Object> data = new HashMap<>();
        int writes;
        @Override public synchronized Map<String, ?> getAll() { return new HashMap<>(data); }
        @Override public synchronized boolean contains(String key) { return data.containsKey(key); }
        @Override public synchronized String getString(String key, String fallback) { Object value=data.get(key); return value instanceof String ? (String)value : fallback; }
        @Override public synchronized int getInt(String key, int fallback) { Object value=data.get(key); return value instanceof Integer ? (Integer)value : fallback; }
        @Override public Editor edit() {
            return new Editor() {
                private final Map<String, Object> pending = new HashMap<>();
                @Override public Editor putInt(String key, int value) { pending.put(key, value); return this; }
                @Override public Editor putLong(String key, long value) { pending.put(key, value); return this; }
                @Override public Editor putString(String key, String value) { pending.put(key, value); return this; }
                @Override public void apply() {
                    synchronized (MemoryPreferences.this) {
                        data.putAll(pending);
                        writes++;
                    }
                }
                @Override public boolean commit() { apply(); return true; }
            };
        }
    }
}
