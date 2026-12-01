# Independent codec lifecycle QA

This package is disposable com.lantern.codecprobe, version 1.1-qa/code 2, min SDK 26,
target SDK 35. It uses direct framework WebViews, with one cached nonnull default
video poster to avoid the observed old-provider null-poster crash. It imports no
production browser classes, injects no JavaScript and exposes no JavaScript bridge.

Build offline from the repository root:

    python scripts/build-codec-probe-qa.py

The APK and its separate temporary signing identity remain in build/private/codec-probe.
An old probe installed with a different temporary identity must be uninstalled by the
operator before installing this new package. No production signing key is read.

The operator installs the APK and runs the host driver explicitly:

    python scripts/codec-lifecycle-smoke.py --serial emulator-5584 --media build/qa/navigation-test.mp4
    python scripts/codec-lifecycle-smoke.py --serial 192.0.2.1:5555 --allow-physical --media build/qa/navigation-test.mp4 --mode multi --output-prefix physical-r1-

These examples are documentation only. The driver refuses physical targets without
--allow-physical, never installs an APK, and modifies only this disposable QA package,
its owned reverse port and its unique UI dump. --uninstall additionally removes this QA
package after testing. --mode single hosts four media elements in one WebView; default
multi uses four WebViews. Every media action is a real UI tap on owned fixture buttons.
--no-loop disables media looping for a long-fixture comparison before the first seek.
Use a fixture of at least 120 seconds for that run; short media may end mid-ladder.
No-loop progress phases fail if a seeking event, wrap or backwards time reset has
already occurred on that media element. Default runs retain looping behavior.

The ladder records single, two/three, fourth concurrent, pause-all, single resume,
remove-src/load/remove-element, fresh media in the same WebView, complete WebView
destruction, and a fresh single WebView. A failed media phase is retained while later
recovery phases continue. A UI/observation error stops with ERROR; no assertion is
weakened and a successful recovery never changes an earlier FAIL to PASS.

Reports contain bounded JSON numbers, booleans, enum labels and hashes only, including
media timelines, decoded-frame counters, promises, visibility/focus, native Activity
lifecycle, phase markers and actual HTTP bytes successfully written. A successful host
write means data reached the local socket, not that a decoder consumed or displayed it.
No raw UI, logcat, subscription URL, arbitrary exception message or header is saved.
Frame counters keep their source: quality totalFrames/droppedFrames are separate from
webkit decodedFrames/droppedFrames. A quality progress assertion requires a positive
total-frame delta minus dropped-frame delta; it never calls total frames decoded frames.
These counters and media time do not prove final display composition. Native samples
also require the original process ID throughout same-process cleanup and recovery.

The Activity accepts only a fixed owned HTTP fixture base on 127.0.0.1 with explicit
port. Native controls sample lifecycle, destroy all WebViews and rebuild one fresh pane.
File/content access and popup creation are disabled. Lifecycle delegates pause/resume
and destroys all views on exit. The keep-screen-on flag exists only while QA is active.

The tests establish measured local-fixture behavior only. They do not identify a unique
hardware/provider root cause, guarantee a particular codec count, or prove visual
composition. Global codec-resource ownership requires a separate read-only observer.
