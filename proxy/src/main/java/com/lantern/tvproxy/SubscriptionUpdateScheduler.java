package com.lantern.tvproxy;

import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.ComponentName;
import android.content.Context;
import android.os.Build;

/** Installs the durable periodic refresh for saved remote subscriptions. */
public final class SubscriptionUpdateScheduler {
    public static final int JOB_ID = 17034;
    public static final long INTERVAL_MILLIS = 6L * 60L * 60L * 1000L;

    private SubscriptionUpdateScheduler() {}

    public static void ensureScheduled(Context context) {
        if (context == null || Build.VERSION.SDK_INT < 21) return;
        try {
            JobScheduler scheduler = (JobScheduler) context.getSystemService(Context.JOB_SCHEDULER_SERVICE);
            if (scheduler == null) return;
            JobInfo job = new JobInfo.Builder(JOB_ID,
                    new ComponentName(context, SubscriptionUpdateJobService.class))
                    .setRequiredNetworkType(JobInfo.NETWORK_TYPE_ANY)
                    .setPersisted(true)
                    .setPeriodic(INTERVAL_MILLIS)
                    .build();
            scheduler.schedule(job);
        } catch (RuntimeException ignored) {
            // The UI remains usable; the next activity launch retries scheduling.
        }
    }
}
