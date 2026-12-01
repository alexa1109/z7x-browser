package com.lantern.tvproxy.inputqa;

import android.app.Activity;
import android.app.Instrumentation;
import android.app.job.JobInfo;
import android.app.job.JobScheduler;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.io.FileInputStream;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;

/** Same-signature, read-only manager snapshot; never starts jobs or edits state. */
public final class ScheduledRefreshInstrumentation extends Instrumentation {
    private Bundle args;
    @Override public void onCreate(Bundle arguments) {
        args = arguments;
        super.onCreate(arguments);
        start();
    }
    @Override public void onStart() {
        Bundle result = new Bundle();
        try {
            if (args == null || !"true".equals(args.getString("scheduler_snapshot_ack"))) throw new SecurityException();
            Context target = getTargetContext();
            if (!"com.lantern.tvproxy".equals(target.getPackageName())
                    || !"com.lantern.tvproxy.inputqa".equals(getContext().getPackageName())) throw new SecurityException();
            JobScheduler scheduler = (JobScheduler) target.getSystemService(Context.JOB_SCHEDULER_SERVICE);
            if (scheduler == null) throw new IllegalStateException();
            JobInfo job = scheduler.getPendingJob(17034);
            result.putBoolean("job_present", job != null);
            if (job != null) {
                if (!"com.lantern.tvproxy".equals(job.getService().getPackageName())) throw new SecurityException();
                result.putBoolean("job_persisted", job.isPersisted());
                result.putBoolean("job_periodic", job.isPeriodic());
                result.putLong("job_interval_ms", job.getIntervalMillis());
                result.putInt("job_network_type", job.getNetworkType());
            }
            int successCount = 0, errorCount = 0;
            long latestSuccess = 0, latestError = 0;
            Map<String, ?> state = target.getSharedPreferences("subscription-updates", Context.MODE_PRIVATE).getAll();
            for (Map.Entry<String, ?> entry : state.entrySet()) {
                if (!(entry.getValue() instanceof Long)) continue;
                long timestamp = (Long) entry.getValue();
                if (entry.getKey().startsWith("success_")) {
                    successCount++; latestSuccess = Math.max(latestSuccess, timestamp);
                } else if (entry.getKey().startsWith("error_")) {
                    errorCount++; latestError = Math.max(latestError, timestamp);
                }
            }
            result.putInt("success_entry_count", successCount);
            result.putInt("error_entry_count", errorCount);
            result.putLong("latest_success_ms", latestSuccess);
            result.putLong("latest_error_ms", latestError);
            File profiles = new File(target.getFilesDir(), "profiles").getCanonicalFile();
            List<String> contentDigests = new ArrayList<>();
            if (profiles.exists()) {
                File[] files = profiles.listFiles();
                if (files == null) throw new IllegalStateException();
                for (File file : files) {
                    if (!file.getName().endsWith(".yaml") || !file.isFile()) continue;
                    if (!profiles.equals(file.getCanonicalFile().getParentFile())) throw new SecurityException();
                    MessageDigest digest = MessageDigest.getInstance("SHA-256");
                    try (FileInputStream input = new FileInputStream(file)) {
                        byte[] buffer = new byte[8192];
                        int count;
                        while ((count = input.read(buffer)) != -1) digest.update(buffer, 0, count);
                    }
                    contentDigests.add(hex(digest.digest()));
                }
            }
            Collections.sort(contentDigests);
            MessageDigest aggregate = MessageDigest.getInstance("SHA-256");
            for (String digest : contentDigests) aggregate.update((digest + "\n").getBytes(StandardCharsets.US_ASCII));
            result.putInt("profile_yaml_count", contentDigests.size());
            result.putString("profiles_content_sha256", hex(aggregate.digest()));
            result.putBoolean("scheduler_snapshot_verified", true);
            finish(Activity.RESULT_OK, result);
        } catch (Exception ignored) {
            // Never return preference keys, filenames, URIs, contents or errors.
            result.clear();
            result.putBoolean("scheduler_snapshot_verified", false);
            finish(Activity.RESULT_CANCELED, result);
        }
    }
    private static String hex(byte[] bytes) {
        char[] digits = "0123456789abcdef".toCharArray();
        char[] text = new char[bytes.length * 2];
        for (int i = 0; i < bytes.length; i++) {
            int value = bytes[i] & 255;
            text[i * 2] = digits[value >>> 4];
            text[i * 2 + 1] = digits[value & 15];
        }
        return new String(text);
    }
}
