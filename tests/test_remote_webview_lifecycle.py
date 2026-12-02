#!/usr/bin/env python3
"""Run actual RemoteWebView pause/detach methods with host fault injection.

This tests cleanup ordering, synchronous reentry and exception propagation.
Android lifecycle delivery, rendering and native codec release are not tested.
No ADB, networking, APK build, or private configuration is required.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from test_multiwindow_video_lifecycle import production_method

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/RemoteWebView.java'

HARNESS = r'''import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
public final class RemoteWebViewLifecycleHostTest {
    static int checks;
    static void check(boolean value, String message) {
        checks++; if (!value) throw new AssertionError(message);
    }
    static class Faults {
        final ArrayList<String> calls = new ArrayList<>();
        final HashMap<String, Throwable> errors = new HashMap<>();
        final HashMap<String, Runnable> hooks = new HashMap<>();
        void step(String name) {
            calls.add(name);
            Runnable hook = hooks.get(name); if (hook != null) hook.run();
            Throwable error = errors.get(name);
            if (error instanceof RuntimeException) throw (RuntimeException) error;
            if (error instanceof Error) throw (Error) error;
        }
        int count(String name) {
            int count = 0; for (String value : calls) if (name.equals(value)) count++; return count;
        }
    }
    static class WebView {
        final Faults faults;
        WebView(Faults faults) { this.faults = faults; }
        public void onPause() { faults.step("superPause"); }
        protected void onDetachedFromWindow() { faults.step("superDetach"); }
    }
    static class Controls {
        final Faults faults; Controls(Faults faults) { this.faults = faults; }
        void dismiss() { faults.step("dismiss"); }
    }
    static class RemotePage extends WebView {
        final Controls nativeControls;
        /* FIELDS */
        RemotePage(Faults faults) { super(faults); nativeControls = new Controls(faults); }
        void stopInput() { faults.step("input"); }
        void detachNavigationOverlayHost() { faults.step("overlay"); }
        /* PAUSE */
        /* DETACH */
    }
    static String[] steps(boolean detach) {
        return detach ? new String[] {"overlay", "dismiss", "input", "superDetach"}
                      : new String[] {"dismiss", "input", "superPause"};
    }
    static Throwable error(int kind, String step) {
        if (kind == 0) return new IllegalStateException(step);
        if (kind == 1) return new NoClassDefFoundError(step);
        return new AssertionError(step);
    }
    static Throwable invoke(RemotePage page, boolean detach) {
        try {
            if (detach) page.onDetachedFromWindow(); else page.onPause();
            return null;
        } catch (RuntimeException | Error failure) { return failure; }
    }
    static void completed(RemotePage page, boolean detach, int count) {
        for (String step : steps(detach))
            check(page.faults.count(step) == count, step + " must be attempted once per independent lifecycle invocation");
        check(!page.pausingLifecycle && !page.detachingLifecycle, "every lifecycle guard resets");
    }
    static void normalOrderAndLaterInvocations() {
        for (boolean detach : new boolean[] {false, true}) {
            Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
            check(invoke(page, detach) == null, "normal lifecycle succeeds");
            check(faults.calls.equals(Arrays.asList(steps(detach))), "normal cleanup order retained");
            completed(page, detach, 1);
            check(invoke(page, detach) == null, "later independent lifecycle invocation remains allowed");
            completed(page, detach, 2);
        }
    }
    static void eachFailureReachesRemainingCleanupAndSuper() {
        for (boolean detach : new boolean[] {false, true}) {
            for (String step : steps(detach)) {
                for (int kind = 0; kind < 3; kind++) {
                    Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
                    Throwable expected = error(kind, step); faults.errors.put(step, expected);
                    check(invoke(page, detach) == expected, "original RuntimeException, LinkageError or other Error must propagate unchanged");
                    check(faults.calls.equals(Arrays.asList(steps(detach))), "an exception cannot skip later cleanup or superclass");
                    completed(page, detach, 1);
                    faults.errors.clear();
                    check(invoke(page, detach) == null, "failure cannot permanently block later lifecycle delivery");
                    completed(page, detach, 2);
                }
            }
        }
    }
    static void sameLifecycleReentryIsBoundedAtEveryStep() {
        for (boolean detach : new boolean[] {false, true}) {
            for (String step : steps(detach)) {
                Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
                final int[] entered = {0};
                faults.hooks.put(step, () -> {
                    if (entered[0]++ == 0) {
                        if (detach) page.onDetachedFromWindow(); else page.onPause();
                    }
                });
                check(invoke(page, detach) == null, "same-callback reentry returns without another cleanup");
                completed(page, detach, 1);
                check(entered[0] == 1, "reentrant lifecycle never reaches an already-running cleanup step");
            }
        }
    }
    static void reentryWithFailureRetainsErrorAndResetsGuard() {
        for (boolean detach : new boolean[] {false, true}) {
            for (int kind = 0; kind < 3; kind++) {
                Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
                Throwable expected = error(kind, "dismiss"); faults.errors.put("dismiss", expected);
                final boolean[] entered = {false};
                faults.hooks.put("dismiss", () -> {
                    if (!entered[0]) { entered[0] = true; invoke(page, detach); }
                });
                check(invoke(page, detach) == expected, "reentry cannot consume or replace the provider error");
                completed(page, detach, 1);
            }
        }
    }
    static void differentLifecycleCallbacksRemainIndependent() {
        for (boolean detach : new boolean[] {false, true}) {
            Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
            final boolean[] entered = {false};
            faults.hooks.put(detach ? "overlay" : "dismiss", () -> {
                if (!entered[0]) {
                    entered[0] = true;
                    if (detach) page.onPause(); else page.onDetachedFromWindow();
                }
            });
            faults.hooks.put(detach ? "superPause" : "superDetach", () -> invoke(page, detach));
            check(invoke(page, detach) == null, "cross-lifecycle callbacks finish without recursion");
            check(faults.count("superPause") == 1 && faults.count("superDetach") == 1, "each distinct native lifecycle is attempted once");
            check(faults.count("overlay") == 1 && faults.count("dismiss") == 2 && faults.count("input") == 2,
                    "cross-lifecycle cleanup preserves each callback's own work");
            check(!page.pausingLifecycle && !page.detachingLifecycle, "cross-lifecycle guards both reset");
        }
    }
    static void nestedLifecycleFailureStillReachesBothSupers() {
        for (boolean detach : new boolean[] {false, true}) {
            for (int kind = 0; kind < 3; kind++) {
                Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
                String failureStep = detach ? "superPause" : "superDetach";
                Throwable expected = error(kind, failureStep); faults.errors.put(failureStep, expected);
                final boolean[] entered = {false};
                faults.hooks.put(detach ? "overlay" : "dismiss", () -> {
                    if (!entered[0]) {
                        entered[0] = true;
                        if (detach) page.onPause(); else page.onDetachedFromWindow();
                    }
                });
                check(invoke(page, detach) == expected, "nested lifecycle failure retains its identity");
                check(faults.count("superPause") == 1 && faults.count("superDetach") == 1, "nested failure cannot skip either native lifecycle");
                check(faults.count("input") == 2 && faults.count("dismiss") == 2, "nested failure cannot skip outer remaining cleanup");
                check(!page.pausingLifecycle && !page.detachingLifecycle, "nested failing lifecycle guards reset");
            }
        }
    }
    static void guardIsPerViewInstance() {
        for (boolean detach : new boolean[] {false, true}) {
            RemotePage first = new RemotePage(new Faults()), second = new RemotePage(new Faults());
            first.faults.hooks.put("dismiss", () -> invoke(second, detach));
            check(invoke(first, detach) == null, "another view can receive lifecycle during this callback");
            completed(first, detach, 1); completed(second, detach, 1);
        }
    }
    static void multipleFailuresUseJavaFinallyPrecedence() {
        for (boolean detach : new boolean[] {false, true}) {
            Faults faults = new Faults(); RemotePage page = new RemotePage(faults);
            String[] order = steps(detach);
            faults.errors.put(order[0], new AssertionError("first failure"));
            faults.errors.put("input", new IllegalStateException("later local failure"));
            Throwable expected = new NoClassDefFoundError("native lifecycle failure");
            faults.errors.put(order[order.length - 1], expected);
            check(invoke(page, detach) == expected, "later failing finally retains Java's normal exception precedence");
            check(faults.calls.equals(Arrays.asList(order)), "even multiple failures attempt every cleanup in order");
            completed(page, detach, 1);
        }
    }
    public static void main(String[] args) {
        normalOrderAndLaterInvocations(); eachFailureReachesRemainingCleanupAndSuper();
        sameLifecycleReentryIsBoundedAtEveryStep(); reentryWithFailureRetainsErrorAndResetsGuard();
        differentLifecycleCallbacksRemainIndependent(); nestedLifecycleFailureStillReachesBothSupers();
        guardIsPerViewInstance(); multipleFailuresUseJavaFinallyPrecedence();
        System.out.println("RemoteWebView lifecycle: 8 scenario groups, " + checks + " checks passed");
    }
}
'''


def fragments():
    source = SOURCE.read_text(encoding='utf-8-sig')
    fields = 'private boolean pausingLifecycle, detachingLifecycle;'
    if source.count(fields) != 1:
        raise AssertionError('Missing or ambiguous per-view lifecycle guard fields')
    return {
        'FIELDS': fields,
        'PAUSE': production_method(source, '@Override public void onPause()'),
        'DETACH': production_method(source, '@Override protected void onDetachedFromWindow()'),
    }


def assemble(parts):
    java = HARNESS
    for marker, method in parts.items():
        java = java.replace('/* ' + marker + ' */', method)
    if '/* ' in java:
        raise AssertionError('Unresolved production marker')
    return java


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jdk', type=Path, default=ROOT / '.toolchain/jdk/bin')
    parser.add_argument('--check-source', action='store_true')
    args = parser.parse_args()
    parts = fragments()
    if args.check_source:
        print('RemoteWebView lifecycle: 2 exact production methods and actual guard fields extracted; runtime not run')
        return
    output = ROOT / 'build/host-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='remote-lifecycle-', dir=output) as temporary:
        folder = Path(temporary)
        def run(code):
            source = folder / 'RemoteWebViewLifecycleHostTest.java'
            source.write_text(code, encoding='utf-8')
            compiled = subprocess.run([str(args.jdk / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                                       '-Xlint:-options', '-d', str(folder), str(source)],
                                      capture_output=True, text=True, timeout=40)
            if compiled.returncode:
                raise AssertionError(compiled.stderr)
            return subprocess.run([str(args.jdk / 'java.exe'), '-cp', str(folder),
                                   'RemoteWebViewLifecycleHostTest'], capture_output=True, text=True, timeout=20)
        positive = run(assemble(parts))
        if positive.returncode:
            raise AssertionError(positive.stderr)
        print(positive.stdout.strip())
        mutations = [
            ('pause_dismiss_finally_missing', 'PAUSE',
             'try { nativeControls.dismiss(); }\n            finally {', 'nativeControls.dismiss();\n            {'),
            ('pause_super_finally_missing', 'PAUSE',
             'try { stopInput(); } finally { super.onPause(); }', 'stopInput(); super.onPause();'),
            ('detach_overlay_finally_missing', 'DETACH',
             'try { detachNavigationOverlayHost(); }\n            finally {', 'detachNavigationOverlayHost();\n            {'),
            ('detach_dismiss_finally_missing', 'DETACH',
             'try { nativeControls.dismiss(); }\n                finally {', 'nativeControls.dismiss();\n                {'),
            ('detach_super_finally_missing', 'DETACH',
             'try { stopInput(); } finally { super.onDetachedFromWindow(); }', 'stopInput(); super.onDetachedFromWindow();'),
            ('pause_reentry_guard_missing', 'PAUSE', 'if (pausingLifecycle) return;', ''),
            ('detach_reentry_guard_missing', 'DETACH', 'if (detachingLifecycle) return;', ''),
            ('pause_guard_not_reset', 'PAUSE', 'finally { pausingLifecycle = false; }', 'finally { }'),
            ('detach_guard_not_reset', 'DETACH', 'finally { detachingLifecycle = false; }', 'finally { }'),
            ('pause_super_missing', 'PAUSE', 'super.onPause();', ''),
            ('detach_super_missing', 'DETACH', 'super.onDetachedFromWindow();', ''),
            ('pause_error_swallowed', 'PAUSE', 'try { nativeControls.dismiss(); }',
             'try { nativeControls.dismiss(); } catch (Throwable ignored) { }'),
            ('detach_error_swallowed', 'DETACH', 'try { detachNavigationOverlayHost(); }',
             'try { detachNavigationOverlayHost(); } catch (Throwable ignored) { }'),
            ('guard_shared_across_views', 'FIELDS', 'private boolean', 'private static boolean'),
        ]
        for label, marker, before, after in mutations:
            if parts[marker].count(before) != 1:
                raise AssertionError('Ambiguous mutation target: ' + label)
            altered = dict(parts)
            altered[marker] = altered[marker].replace(before, after, 1)
            negative = run(assemble(altered))
            if negative.returncode == 0 or 'java.lang.AssertionError:' not in negative.stderr:
                raise AssertionError('Regression mutation not rejected: ' + label + '\n' + negative.stderr)
        print('RemoteWebView lifecycle negative controls: ' + str(len(mutations)) + ' actual-source regressions rejected')


if __name__ == '__main__':
    main()
