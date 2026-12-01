#!/usr/bin/env python3
"""Exercise actual MainActivity handoff methods against host lifecycle doubles.

This verifies resource ownership and recovery, not Android rendering or codecs.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/MainActivity.java'


def production_method(source, signature):
    if source.count(signature) != 1:
        raise AssertionError('Production method missing or ambiguous: ' + signature)
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 0
    for offset in range(opening, len(source)):
        depth += (source[offset] == '{') - (source[offset] == '}')
        if depth == 0:
            return source[start:offset + 1]
    raise AssertionError('Unterminated production method: ' + signature)


HARNESS = r'''import java.util.ArrayList;
public final class MultiWindowHandoffHostTest {
    static int checks;
    static void check(boolean value, String message) {
        checks++; if (!value) throw new AssertionError(message);
    }
    interface ValueCallback<T> { void onReceiveValue(T value); }
    static class Uri {}
    static class Bundle { String url; }
    static class View {
        static final int VISIBLE = 0, GONE = 8;
        void setVisibility(int value) {}
        void requestFocus() {}
    }
    static class TextView extends View {
        String text = "";
        void setText(String value) { text = value; }
    }
    static class Area {
        final ArrayList<RemoteWebView> children = new ArrayList<>();
        void removeView(RemoteWebView page) { children.remove(page); }
    }
    static class Settings {
        boolean blocked = true;
        void setBlockNetworkLoads(boolean value) { blocked = value; }
    }
    static class RemoteWebView extends View {
        String url = "https://example.test/original";
        int destroys, saves, restores, resumes, pauses, x = 12, y = 34;
        boolean failGetUrl, failSave, failRestore, failStop, failDetach;
        Runnable saveHook, restoreHook;
        final Settings settings = new Settings();
        String getUrl() { if (failGetUrl) throw new IllegalStateException("url"); return url; }
        int getScrollX() { return x; }
        int getScrollY() { return y; }
        void saveState(Bundle state) {
            saves++; if (saveHook != null) saveHook.run();
            if (failSave) throw new IllegalStateException("save"); state.url = url;
        }
        Object restoreState(Bundle state) {
            restores++; if (restoreHook != null) restoreHook.run();
            if (failRestore) throw new LinkageError("restore");
            url = state.url; return state;
        }
        Settings getSettings() { return settings; }
        void stopInput() { if (failStop) throw new IllegalStateException("stop"); }
        void stopLoading() {}
        void onPause() { pauses++; }
        void onResume() { resumes++; }
        void setWebChromeClient(Object value) { if (failDetach) throw new LinkageError("detach"); }
        void setWebViewClient(Object value) {}
        void destroy() { destroys++; }
    }
    static class BrowserTabs {
        static class Tab {
            String url = "https://example.test/saved", title = "Saved";
            boolean home; int x, y; Bundle state;
        }
        final ArrayList<Tab> items = new ArrayList<>();
        int selected, saves;
        BrowserTabs() { items.add(new Tab()); }
        Tab current() { return items.get(selected); }
        void save() { saves++; }
    }
    static class UrlUtils {
        static final String DEFAULT_HOME = "https://example.test/home";
        static boolean isHttpUrl(String url) { return url != null && url.startsWith("https://"); }
    }
    static class Popup { int closes, resumes; void closeAll() { closes++; } void resume() { resumes++; } }
    static class PhoneRemoteBridge { static void active(Main owner) {} }
    static class BaseActivity { protected void onResume() {} }
    static class MultiWindowActivity {
        static void launch(Main owner, String url) {
            owner.launchCalls++; owner.launchUrl = url; owner.launchSawPage = owner.web;
            owner.launchSawDestroyed = owner.original.destroys;
            owner.launchSawFlag = owner.multiWindowStashed;
            if (owner.launchHook != null) owner.launchHook.run();
            if (owner.failLaunch) throw new IllegalStateException("launch");
        }
    }
    static class Main extends BaseActivity {
        BrowserTabs tabs = new BrowserTabs();
        RemoteWebView web, original, explicitNavigationResetPage, tabScrollRestorePage, launchSawPage;
        BrowserTabs.Tab tabScrollRestoreTab;
        int tabScrollRestoreX, tabScrollRestoreY, tabScrollRestoreGeneration = -1, tabScrollRestoreTicket;
        boolean switchingTab, multiWindowStashed, multiWindowTransition;
        boolean destroyed, homeVisible, castMode, proxyReady = true, proxyBusy;
        boolean failLaunch, nextRestoreFailure, nextCreateFailure, launchSawFlag;
        String currentTitle = "Playing original", launchUrl, pendingUrl;
        int created, launchCalls, launchSawDestroyed, toasts, errors, opens, loads, homeShows;
        Runnable closeHook, launchHook, nextRestoreHook, nextCreateHook;
        final ArrayList<RemoteWebView> createdPages = new ArrayList<>();
        final Area pageArea = new Area();
        final View home = new View();
        final TextView address = new TextView(), proxyStatus = new TextView();
        final Object prefs = new Object();
        Popup popups = new Popup();
        ValueCallback<Uri[]> uploadCallback;
        Main() { createWebView(); original = web; created = 0; }
        RemoteWebView createWebView() {
            final RemoteWebView page = new RemoteWebView(); web = page;
            pageArea.children.add(page); createdPages.add(page); created++;
            page.failRestore = nextRestoreFailure; nextRestoreFailure = false;
            page.restoreHook = nextRestoreHook; nextRestoreHook = null;
            Runnable hook = nextCreateHook; nextCreateHook = null; if (hook != null) hook.run();
            if (nextCreateFailure) {
                nextCreateFailure = false; if (web == page) web = null;
                disposeTabPage(page); throw new LinkageError("create");
            }
            return page;
        }
        void closeVideo() { Runnable hook = closeHook; closeHook = null; if (hook != null) hook.run(); }
        void toast(String text) { toasts++; }
        void showNoWebView(Throwable error) { errors++; }
        void refreshTabButton() {}
        void updateStatus() {}
        void immersive() {}
        void setPageChrome() {}
        String proxyPanelStatus() { return "ready"; }
        void showHome() { homeShows++; homeVisible = true; }
        void open(String url) { opens++; pendingUrl = url; if (proxyReady) { loads++; web.url = url; } }
        /* SAVE */
        /* CANCEL */
        /* STASH */
        /* DISPOSE */
        /* LAUNCH */
        /* RESTORE */
        /* SHOW */
        /* RESUME */
    }
    static void normalLaunchAndReturn() {
        Main h = new Main(); h.launchMultiWindow();
        check(h.launchCalls == 1 && h.launchSawPage == null, "launch has no live Main WebView");
        check(h.launchSawDestroyed == 1 && h.launchSawFlag, "destroy completes and dedicated flag is set before launch");
        check(h.launchUrl.equals(h.original.url), "initial URL captured before disposal");
        check(h.original.saves == 1 && h.tabs.current().state.url.equals(h.original.url), "navigation state saved");
        check(h.tabs.current().x == 12 && h.tabs.current().y == 34 && h.tabs.current().title.equals("Playing original"), "tab metadata preserved");
        check(h.popups.closes == 1 && h.pageArea.children.isEmpty(), "all old browser owners released");
        h.onResume(); RemoteWebView restored = h.web;
        check(restored != null, "return reinstalls a single-window page");
        check(restored != h.original && restored.url.equals(h.original.url) && restored.restores == 1, "return restores original tab state");
        check(!h.multiWindowStashed && !h.multiWindowTransition && !h.switchingTab, "return consumes flags and clears guards");
        check(!restored.settings.blocked && restored.resumes == 1, "normal resume follows proxy-gated restoration");
        h.onResume();
        check(h.web == restored && h.created == 1, "subsequent ordinary resume creates no second page");
    }
    static void ordinaryResumeAndProxyGate() {
        Main h = new Main(); h.onResume();
        check(h.web == h.original && h.created == 0, "ordinary resume cannot restore a tab");
        for (boolean busy : new boolean[] {false, true}) {
            h = new Main(); h.proxyReady = busy; h.proxyBusy = busy; h.launchMultiWindow();
            check(h.launchCalls == 0 && h.original.destroys == 0 && h.toasts == 1, "proxy gate blocks before stash");
        }
        h = new Main(); h.launchMultiWindow(); h.proxyReady = false; h.onResume();
        check(h.web.settings.blocked && h.opens == 1 && h.loads == 0, "restoration never bypasses proxyReady network block");
    }
    static void launchFailureRestoresOnce() {
        Main h = new Main(); h.failLaunch = true; h.launchMultiWindow();
        check(h.launchCalls == 1 && h.original.destroys == 1 && h.created == 1, "failed launch restores released original once");
        check(h.web.url.equals(h.original.url) && h.toasts == 1 && h.errors == 0, "failed launch reports and retains saved tab");
        check(!h.multiWindowStashed && !h.multiWindowTransition, "launch failure clears flags");
        h.onResume(); check(h.created == 1, "failed launch cannot restore twice");
    }
    static void providerFailuresStillDispose() {
        for (String kind : new String[] {"save", "close", "stop", "detach"}) {
            Main h = new Main();
            if (kind.equals("save")) h.original.failSave = true;
            if (kind.equals("close")) h.closeHook = () -> { throw new LinkageError("close"); };
            if (kind.equals("stop")) h.original.failStop = true;
            if (kind.equals("detach")) h.original.failDetach = true;
            final int[] canceled = {0}; h.uploadCallback = value -> canceled[0]++;
            h.launchMultiWindow();
            check(h.original.destroys == 1 && h.launchCalls == 0, "failed stash disposes old page without launching: " + kind);
            check(h.created == 1 && h.toasts == 1 && canceled[0] == 1 && h.uploadCallback == null, "failed stash recovers and cancels upload: " + kind);
            check(!h.multiWindowTransition && !h.multiWindowStashed && !h.switchingTab, "failed stash clears guards: " + kind);
        }
        Main h = new Main(); h.original.failGetUrl = true; h.launchMultiWindow();
        check(h.launchCalls == 0 && h.original.destroys == 0 && h.web == h.original && h.toasts == 1, "URL failure leaves original owner intact and reports");
    }
    static void restoreFailureIsContained() {
        for (boolean duringCreate : new boolean[] {false, true}) {
            Main h = new Main(); h.launchMultiWindow();
            h.nextRestoreFailure = !duringCreate; h.nextCreateFailure = duringCreate; h.onResume();
            check(h.web == null && h.pageArea.children.isEmpty() && h.errors == 1, "failed restoration releases partial page and reports");
            check(!h.switchingTab && !h.multiWindowStashed && !h.multiWindowTransition, "failed restoration resets guards");
            h.onResume(); check(h.created == 1 && h.errors == 1, "failed restore does not repeat on ordinary resume");
        }
    }
    static void callbackReentryCannotLaunchOrRestoreEarly() {
        Main h = new Main();
        h.closeHook = () -> {
            check(h.web == null, "stash invalidates old owner before provider callback");
            h.launchMultiWindow(); h.onResume();
            check(h.launchCalls == 0 && h.created == 0, "provider callback cannot launch or restore during stash");
        };
        h.launchHook = () -> { h.onResume(); h.launchMultiWindow(); };
        h.launchMultiWindow();
        check(h.launchCalls == 1 && h.created == 0 && h.multiWindowStashed, "launch reentry retains one deferred restoration");
        h.launchHook = null; h.onResume();
        check(h.created == 1 && h.original.destroys == 1, "real return restores after handoff ends");
        Main returned = new Main(); returned.launchMultiWindow();
        returned.nextCreateHook = () -> {
            check(!returned.multiWindowStashed && returned.multiWindowTransition, "restore consumes grant before provider creation callback");
            returned.onResume(); returned.launchMultiWindow();
        };
        returned.onResume();
        check(returned.created == 1 && returned.launchCalls == 1, "restore callback cannot recursively create or launch");
    }
    static void callbacksCannotDestroyReplacementOrMisfileState() {
        Main h = new Main(); BrowserTabs.Tab originalTab = h.tabs.current();
        h.closeHook = () -> { h.tabs.items.add(new BrowserTabs.Tab()); h.tabs.selected = 1; h.createWebView(); };
        h.launchMultiWindow();
        check(h.original.destroys == 1 && h.web.destroys == 0 && h.pageArea.children.size() == 1, "stash targets captured old page only");
        check(originalTab.state != null && h.tabs.current().state == null, "stash saves state into captured original tab");
        check(h.launchCalls == 0 && h.toasts == 1 && !h.multiWindowStashed, "unexpected live replacement prevents fifth-context launch");
        Main replacement = new Main(); replacement.launchMultiWindow(); replacement.createWebView();
        RemoteWebView page = replacement.web; replacement.onResume();
        check(replacement.web == page && replacement.created == 1 && !replacement.multiWindowStashed, "return preserves an already installed replacement");
        Main recovering = new Main(); recovering.launchMultiWindow(); recovering.nextRestoreFailure = true;
        recovering.nextRestoreHook = () -> recovering.createWebView();
        recovering.onResume();
        RemoteWebView failed = recovering.createdPages.get(1), live = recovering.createdPages.get(2);
        check(failed.destroys == 1 && recovering.web == live && live.destroys == 0, "restore exception disposes its captured owner and preserves callback replacement");
        check(recovering.errors == 0 && recovering.tabScrollRestorePage == null, "restore error does not cover replacement UI or retain stale scroll target");
    }
    static void destroyedDuringHandoffNeverRebuilds() {
        for (boolean throwsAfterDestroy : new boolean[] {false, true}) {
            Main h = new Main();
            h.closeHook = () -> {
                h.destroyed = true; h.onResume(); h.launchMultiWindow();
                if (throwsAfterDestroy) throw new LinkageError("destroy");
            };
            h.launchMultiWindow(); h.onResume();
            check(h.original.destroys == 1 && h.launchCalls == 0 && h.created == 0, "destroyed handoff cannot launch or rebuild");
            check(!h.multiWindowTransition && !h.multiWindowStashed, "destroyed handoff leaves no restoration grant");
        }
    }
    static void homepageCastAndExistingTabSwitchStayLocal() {
        for (boolean casting : new boolean[] {false, true}) {
            Main h = new Main(); h.homeVisible = !casting; h.castMode = casting; h.launchMultiWindow();
            check(h.launchUrl.equals(UrlUtils.DEFAULT_HOME), "home/cast entry uses default initial URL");
            check(h.original.saves == (casting ? 0 : 1), "cast view is not saved as browser navigation state");
        }
        Main h = new Main(); h.stashTab(); h.showTab(); h.onResume();
        check(h.created == 1 && h.original.destroys == 1 && !h.multiWindowStashed, "existing tab switch does not acquire handoff restoration");
    }
    static void uploadCallbackIsDetachedBeforeNotification() {
        Main h = new Main(); final int[] notified = {0};
        ValueCallback<Uri[]> next = value -> {};
        h.uploadCallback = value -> {
            check(h.uploadCallback == null, "upload callback detached before provider notification");
            notified[0]++; h.uploadCallback = next;
        };
        h.stashTab();
        check(notified[0] == 1 && h.uploadCallback == next, "stash cannot erase a reentrant replacement upload callback");
    }
    public static void main(String[] args) {
        normalLaunchAndReturn(); ordinaryResumeAndProxyGate(); launchFailureRestoresOnce();
        providerFailuresStillDispose(); restoreFailureIsContained();
        callbackReentryCannotLaunchOrRestoreEarly(); callbacksCannotDestroyReplacementOrMisfileState();
        destroyedDuringHandoffNeverRebuilds(); homepageCastAndExistingTabSwitchStayLocal();
        uploadCallbackIsDetachedBeforeNotification();
        System.out.println("Main four-window handoff: 10 scenarios, " + checks + " checks passed");
    }
}
'''


def fragments():
    source = SOURCE.read_text(encoding='utf-8-sig')
    signatures = {
        'SAVE': 'private void saveTab()',
        'CANCEL': 'private void cancelTabScrollRestore()',
        'STASH': 'private void stashTab()',
        'DISPOSE': 'private void disposeTabPage(RemoteWebView page)',
        'LAUNCH': 'private void launchMultiWindow()',
        'RESTORE': 'private void restoreMultiWindowTab()',
        'SHOW': 'private void showTab()',
        'RESUME': '@Override protected void onResume()',
    }
    result = {marker: production_method(source, signature) for marker, signature in signatures.items()}
    if 'launchMultiWindow();' not in source[source.index('case 24:'):source.index('case 25:')]:
        raise AssertionError('Four-window menu must use the guarded handoff')
    destroy = production_method(source, '@Override protected void onDestroy()')
    if 'multiWindowStashed = false;' not in destroy:
        raise AssertionError('Activity destruction must revoke the restoration grant')
    return result


def assemble(parts):
    java = HARNESS
    for marker, code in parts.items():
        java = java.replace('/* ' + marker + ' */', code)
    if '/* ' in java:
        raise AssertionError('Unresolved production marker')
    return java


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-source', action='store_true')
    parser.add_argument('--jdk', type=Path, default=ROOT / '.toolchain/jdk/bin')
    args = parser.parse_args()
    parts = fragments()
    java = assemble(parts)
    if args.check_source:
        print('Main handoff: 8 actual methods extracted; runtime not run')
        return
    output = ROOT / 'build/host-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='multiwindow-handoff-', dir=output) as temporary:
        folder = Path(temporary)
        def run(code):
            source = folder / 'MultiWindowHandoffHostTest.java'
            source.write_text(code, encoding='utf-8')
            compiled = subprocess.run([str(args.jdk / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                                       '-Xlint:-options', '-d', str(folder), str(source)],
                                      capture_output=True, text=True, timeout=40)
            if compiled.returncode:
                raise AssertionError(compiled.stderr)
            return subprocess.run([str(args.jdk / 'java.exe'), '-cp', str(folder),
                                   'MultiWindowHandoffHostTest'], capture_output=True, text=True, timeout=20)
        positive = run(java)
        if positive.returncode:
            raise AssertionError(positive.stderr)
        print(positive.stdout.strip())
        mutations = [
            ('old_owner_not_invalidated', 'STASH', 'web = null;', ''),
            ('old_page_not_disposed', 'STASH', 'finally { disposeTabPage(page); }', 'finally { }'),
            ('launch_transition_guard_missing', 'LAUNCH', 'multiWindowTransition || ', ''),
            ('restoration_grant_not_consumed', 'RESTORE', 'multiWindowStashed = false;', ''),
            ('resume_restoration_missing', 'RESUME', 'restoreMultiWindowTab();', ''),
        ]
        for label, marker, before, after in mutations:
            if parts[marker].count(before) != 1:
                raise AssertionError('Ambiguous mutation target: ' + label)
            altered = dict(parts)
            altered[marker] = altered[marker].replace(before, after, 1)
            negative = run(assemble(altered))
            if negative.returncode == 0 or 'java.lang.AssertionError:' not in negative.stderr:
                raise AssertionError('Regression mutation not rejected: ' + label + '\n' + negative.stderr)
        print('Main handoff negative controls: ' + str(len(mutations)) + ' actual-source regressions rejected')


if __name__ == '__main__':
    main()
