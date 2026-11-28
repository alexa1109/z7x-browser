package android.content;

import java.util.Map;

/** Only the Android API surface used by BrowserStore, for local JVM tests. */
public interface SharedPreferences {
    Map<String, ?> getAll();
    boolean contains(String key);
    String getString(String key, String fallback);
    int getInt(String key, int fallback);
    Editor edit();
    interface Editor {
        Editor putInt(String key, int value);
        Editor putLong(String key, long value);
        Editor putString(String key, String value);
        void apply();
        boolean commit();
    }
}
