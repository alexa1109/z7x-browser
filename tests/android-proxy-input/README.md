# Temporary proxy input, network and scheduler QA

This instrumentation APK is a test tool, not part of either production APK.
It requires Android API 26 or newer and never changes the system keyboard,
third-party databases, or TLS trust settings.

Build with `python scripts/build-proxy-input-qa.py`. The signed APK stays in
the ignored `build/private/proxy-input-qa/` directory. Install only for an
explicit device test and uninstall `com.lantern.tvproxy.inputqa` afterward.
All ADB commands must name the intended device with `-s DEVICE`; never rely
on the default device while a projector and emulator are both connected.

## Explicit modes and targets

`com.lantern.tvproxy.inputqa/.TextInputInstrumentation` targets its own QA
package. Its modes are opt-in and return status fields without private text:

| Acknowledgement | Operation and guard | What a successful result means |
| --- | --- | --- |
| `exact_input_ack=true` | `name64` and `source64`; manager Add Subscription dialog only, two empty editable fields | Exact field read-back, not a downloaded or imported profile |
| `network_probe_ack=true` | HTTPS request to `source64`; optional `underlying_wifi=true` chooses the underlying Wi-Fi network | An HTTP response, not validated subscription content or client connectivity |
| `profile_menu_ack=true` | `expected_label64`; unique visible enabled FlClash Button with an exact text/content-description match; requires input focus | DPAD_CENTER down, 900 ms hold, and up were injected; the caller must inspect whether a menu opened |

The profile-menu mode has no coordinate or accessibility-long-click fallback.
It refuses failed focus and attempts key-up in `finally` after any attempted
key-down. It reports only matching, focus and injection state.

For manager input, use the private device script with
`manager-import --text-input accessibility --serial DEVICE --execute`. The
helper verifies the manager package, the exact native Add Subscription
dialog title, two editable visible fields, initially empty values, and exact
read-back. The host independently verifies both values before importing.
Private input travels over ADB shell stdin; base64 is transport encoding,
not encryption. Never put private values in a host command line or report.

The optional HTTPS probe returns only an HTTP status or exception class and
allowlisted failure markers. Instrumentation completion is not a successful
network probe: require `network_probe=http_response` and the expected
`http_status`. An HTTP response does not establish a valid Clash config,
browser rendering, video playback, or a usable proxy node. The Wi-Fi option
explicitly bypasses the VPN for a diagnostic comparison only.

## Read-only scheduled refresh snapshot

`com.lantern.tvproxy.inputqa/.ScheduledRefreshInstrumentation` instead has
the fixed target package `com.lantern.tvproxy`. The builder uses the existing
project signing identity; Android enforces that the installed manager and
instrumentation have matching signatures. The instrumentation also checks
its target and QA package names before reading anything.

Require `scheduler_snapshot_ack=true`. For example, after resolving the
correct ADB executable and substituting the intended device:

```text
adb -s DEVICE shell cmd jobscheduler get-job-state com.lantern.tvproxy 17034
adb -s DEVICE shell am instrument -w -r -e scheduler_snapshot_ack true com.lantern.tvproxy.inputqa/.ScheduledRefreshInstrumentation
```

On Android 9, launching instrumentation restarts the target manager process.
Wait until the scheduled job is no longer active before taking a snapshot,
especially after a separately requested forced job run. Otherwise the
snapshot launch itself can interrupt the job being measured. The helper
does not start activities, schedule/run jobs, edit preferences, or write
configuration files.

The snapshot returns only these aggregate observations:

- Job 17034 presence, persisted/periodic flags, interval and network type.
- Counts and maximum timestamps of historical `success_`/`error_` preference
  entries; no keys, IDs, sources or URLs. Stale entries from removed profiles
  can remain, so these are not per-current-profile success totals.
- Number of current `.yaml` files and one aggregate content SHA-256: sort
  each file's lowercase SHA-256, append a newline to each digest, then SHA-256
  their concatenation. No individual filenames or digests are returned.

Require `scheduler_snapshot_verified=true`; a refused or failed snapshot
returns only `false`. A registered job does not establish that a download
succeeded. To assess an externally run job, compare independent before/after
timestamps and content hashes, and retain failed and unverified outcomes.
An unchanged aggregate hash with a new error timestamp supports preservation
of the whole YAML set; mixed successful and failed updates require care
because one aggregate hash cannot attribute changes to individual files.

## Recorded emulator checks

On 2026-12-01, explicit-serial tests on `emulator-5584` passed:

- Ten input checks: temporary install; exact synthetic name and URL containing
  mixed case, `+`, `%` and `&`; cancel without importing; refusal on a manager
  non-add page and on another foreground application; cleanup. The QA package
  was uninstalled and no private UI dump files remained.
- Six snapshot checks: connection/install; acknowledgement refusal; verified
  read-only snapshot; aggregate hash shape and count fields. The observed job
  was persisted, periodic, network type 1 and interval 21,600,000 ms. No job
  was triggered by this test, and the QA package was uninstalled afterward.

These emulator checks do not establish profile-menu success or projector
network, subscription, VPN, browser, or scheduled-download success.

Do not publish the QA APK, private subscriptions, raw UI hierarchies, raw
device logs, screenshots containing credentials, or exported configurations.
Remove owned device XML/screenshot files after testing.
