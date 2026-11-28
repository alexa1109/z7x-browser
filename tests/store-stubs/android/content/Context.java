package android.content;

/** Minimal host-test stub; excluded from the Android application source tree. */
public abstract class Context {
    public static final int MODE_PRIVATE = 0;
    public abstract SharedPreferences getSharedPreferences(String name, int mode);
}
