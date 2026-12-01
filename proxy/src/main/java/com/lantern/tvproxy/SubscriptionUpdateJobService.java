package com.lantern.tvproxy;

import android.app.job.JobParameters;
import android.app.job.JobService;
import android.content.Context;
import android.content.SharedPreferences;
import com.lantern.net.SafeHttp;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** Refreshes every saved HTTP(S) subscription without requiring the manager UI to stay open. */
public final class SubscriptionUpdateJobService extends JobService {
    private static final int MAX_CONFIG = 16 * 1024 * 1024;
    private static final ExecutorService IO = Executors.newSingleThreadExecutor();
    private volatile Thread worker;
    private volatile boolean stopped;

    @Override public boolean onStartJob(final JobParameters params) {
        stopped = false;
        IO.execute(() -> {
            worker = Thread.currentThread();
            try {
                updateAll();
            } finally {
                worker = null;
                jobFinished(params, stopped);
            }
        });
        return true;
    }

    @Override public boolean onStopJob(JobParameters params) {
        stopped = true;
        Thread current = worker;
        if (current != null) current.interrupt();
        return true;
    }

    private void updateAll() {
        ProxyProfileStore store = new ProxyProfileStore(new java.io.File(getFilesDir(), "profiles"));
        final SharedPreferences state = getSharedPreferences("subscription-updates", MODE_PRIVATE);
        ProxyProfileStore.LoadResult loaded;
        try {
            loaded = store.load();
        } catch (Exception ignored) {
            return;
        }
        Map<String, String> headers = Collections.singletonMap("User-Agent", "ClashMeta/1.18");
        List<ProxyProfileStore.Profile> profiles = loaded.profiles;
        for (ProxyProfileStore.Profile profile : profiles) {
            if (stopped || Thread.currentThread().isInterrupted()) return;
            if (profile.source == null || profile.source.trim().isEmpty()) continue;
            try {
                String source = SubscriptionLink.normalize(profile.source);
                SafeHttp.Response response = SafeHttp.request(source, "GET", null, headers, MAX_CONFIG);
                response.requireSuccess();
                ClashConfig.validate(response.body);
                store.replaceConfig(profile, response.body);
                state.edit().putLong("success_" + profile.id, System.currentTimeMillis())
                        .remove("error_" + profile.id).apply();
            } catch (Exception ignored) {
                state.edit().putLong("error_" + profile.id, System.currentTimeMillis()).apply();
            }
        }
    }
}
