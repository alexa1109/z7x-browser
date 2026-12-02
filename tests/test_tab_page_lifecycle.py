#!/usr/bin/env python3
"""Exercise actual MainActivity tab-page lifecycle methods with host doubles.

Adapted from the former multi-window handoff suite. Seven production methods
are extracted at runtime; this does not verify Android rendering or codecs.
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
public final class TabPageLifecycleHostTest {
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
    static class WebView extends View { String getUrl() { return null; } }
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
    static class RemoteWebView extends WebView {
        String url = "https://example.test/original";
        int destroys, saves, restores, resumes, pauses, scrolls, generation = 7, x = 12, y = 34;
        boolean failGetUrl, failSave, failRestore, failStop, failDetach;
        Runnable saveHook, restoreHook;
        final ArrayList<Runnable> tasks = new ArrayList<>();
        final Settings settings = new Settings();
        String getUrl() { if (failGetUrl) throw new IllegalStateException("url"); return url; }
        int getScrollX() { return x; }
        int getScrollY() { return y; }
        int pageGeneration() { return generation; }
        void scrollTo(int left, int top) { x = left; y = top; scrolls++; }
        void postDelayed(Runnable task, long delay) { tasks.add(task); }
        void runTasks() { ArrayList<Runnable> old = new ArrayList<>(tasks); tasks.clear(); for (Runnable task : old) task.run(); }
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
        static boolean isHttpUrl(String url) { return url != null && url.startsWith("https://"); }
    }
    static class Popup { int closes, resumes; void closeAll() { closes++; } void resume() { resumes++; } }
    static class PhoneRemoteBridge { static void active(Main owner) {} }
    static class BaseActivity { protected void onResume() {} }
    static class Main extends BaseActivity {
        BrowserTabs tabs = new BrowserTabs();
        RemoteWebView web, original, explicitNavigationResetPage, tabScrollRestorePage;
        BrowserTabs.Tab tabScrollRestoreTab;
        int tabScrollRestoreX, tabScrollRestoreY, tabScrollRestoreGeneration = -1, tabScrollRestoreTicket;
        boolean switchingTab, destroyed, homeVisible, castMode, proxyReady = true;
        boolean nextRestoreFailure, nextCreateFailure;
        String currentTitle = "Playing original", pendingUrl;
        int created, opens, loads, homeShows;
        Runnable closeHook, nextRestoreHook, nextCreateHook;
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
        void refreshTabButton() {}
        void updateStatus() {}
        void immersive() {}
        void setPageChrome() {}
        String proxyPanelStatus() { return "ready"; }
        void showHome() { homeShows++; homeVisible = true; }
        void open(String url) { opens++; pendingUrl = url; if (proxyReady) { loads++; web.url = url; } }
        /* SAVE */
        /* CANCEL */
        /* SCROLL */
        /* STASH */
        /* DISPOSE */
        /* SHOW */
        /* RESUME */
    }
    static void normalStashRestoreAndResume() {
        Main h = new Main(); BrowserTabs.Tab tab = h.tabs.current();
        h.stashTab();
        check(h.web == null && h.original.destroys == 1 && h.pageArea.children.isEmpty(), "stash retires the original owner once");
        check(h.original.saves == 1 && tab.state.url.equals(h.original.url), "stash saves actual navigation state");
        check(tab.x == 12 && tab.y == 34 && tab.title.equals("Playing original"), "stash preserves tab metadata");
        check(h.popups.closes == 1 && !h.switchingTab, "stash closes popup owners without acquiring a tab-switch guard");
        h.showTab(); RemoteWebView restored = h.web;
        check(restored != h.original && restored.restores == 1 && restored.url.equals(h.original.url), "ordinary show restores captured tab state");
        check(!restored.settings.blocked && h.pageArea.children.size() == 1 && !h.switchingTab, "show installs one proxy-gated owner and resets guard");
        h.onResume(); h.onResume();
        check(h.web == restored && h.created == 1 && restored.resumes == 2, "ordinary resume never reconstructs another tab page");
    }
    static void homepageCastAndProxyGate() {
        Main home = new Main(); home.homeVisible = true; home.stashTab(); home.showTab();
        check(home.tabs.current().home && home.homeShows == 1 && home.original.saves == 1, "homepage tab state returns through homepage UI");
        Main cast = new Main(); cast.castMode = true; String saved = cast.tabs.current().url; cast.stashTab();
        check(cast.tabs.current().state == null && cast.tabs.current().url.equals(saved), "cast document cannot overwrite browser tab state");
        check(cast.original.saves == 0 && cast.original.destroys == 1, "cast page is retired without browser saveState");
        Main gated = new Main(); gated.stashTab(); gated.proxyReady = false; gated.showTab();
        check(gated.web.settings.blocked && gated.opens == 1 && gated.loads == 0, "restored tabs retain proxy-not-ready network blocking");
    }
    static void pendingScrollSnapshotIsPreserved() {
        Main h = new Main(); BrowserTabs.Tab tab = h.tabs.current();
        tab.x = 88; tab.y = 999; h.original.x = h.original.y = 0;
        h.tabScrollRestorePage = h.web; h.tabScrollRestoreTab = tab; h.tabScrollRestoreGeneration = 7;
        int ticket = h.tabScrollRestoreTicket; h.stashTab();
        check(tab.x == 88 && tab.y == 999, "saveTab cannot replace pending restored coordinates with temporary zero");
        check(h.tabScrollRestorePage == null && h.tabScrollRestoreTab == null && h.tabScrollRestoreGeneration == -1, "stash clears pending scroll ownership");
        check(h.tabScrollRestoreTicket == ticket + 1, "stash invalidates old delayed scroll tickets");
        Main switching = new Main(); switching.switchingTab = true; int saves = switching.tabs.saves; switching.saveTab();
        check(switching.tabs.saves == saves, "saveTab skips an in-progress tab selection change");
    }
    static void providerFailuresStillDispose() {
        for (String kind : new String[] {"save", "close", "stop", "detach"}) {
            Main h = new Main();
            if (kind.equals("save")) h.original.failSave = true;
            if (kind.equals("close")) h.closeHook = () -> { throw new LinkageError("close"); };
            if (kind.equals("stop")) h.original.failStop = true;
            if (kind.equals("detach")) h.original.failDetach = true;
            final int[] cancelled = {0}; h.uploadCallback = value -> cancelled[0]++;
            boolean threw = false;
            try { h.stashTab(); } catch (RuntimeException | LinkageError expected) { threw = true; }
            check(threw, "ordinary stash preserves provider failure propagation: " + kind);
            check(h.original.destroys == 1 && h.web == null && h.pageArea.children.isEmpty(), "failed stash still retires its original page: " + kind);
            check(cancelled[0] == 1 && h.uploadCallback == null, "failed stash still cancels owned upload once: " + kind);
        }
        Main h = new Main(); h.original.failGetUrl = true; boolean threw = false;
        try { h.stashTab(); } catch (IllegalStateException expected) { threw = true; }
        check(threw && h.web == h.original && h.original.destroys == 0, "metadata failure before capture leaves the live owner intact");
    }
    static void callbacksPreserveCapturedPageAndTab() {
        Main h = new Main(); BrowserTabs.Tab originalTab = h.tabs.current();
        h.closeHook = () -> {
            check(h.web == null, "stash revokes old ownership before external callbacks");
            h.tabs.items.add(new BrowserTabs.Tab()); h.tabs.selected = 1; h.createWebView();
        };
        h.stashTab();
        check(h.original.destroys == 1 && h.web.destroys == 0 && h.pageArea.children.size() == 1, "stash disposal cannot destroy a callback replacement");
        check(originalTab.state != null && h.tabs.current().state == null, "stash saves into the captured original tab");
    }
    static void uploadCallbackIsDetachedBeforeNotification() {
        Main h = new Main(); final int[] notified = {0};
        ValueCallback<Uri[]> next = value -> {};
        h.uploadCallback = value -> {
            check(h.uploadCallback == null, "upload callback is detached before provider notification");
            notified[0]++; h.uploadCallback = next;
        };
        h.stashTab();
        check(notified[0] == 1 && h.uploadCallback == next, "stash preserves a reentrant replacement upload callback");
    }
    static void showFailuresRetirePartialPages() {
        for (boolean duringCreate : new boolean[] {false, true}) {
            Main h = new Main(); h.stashTab();
            h.nextRestoreFailure = !duringCreate; h.nextCreateFailure = duringCreate;
            boolean threw = false; try { h.showTab(); } catch (RuntimeException | LinkageError expected) { threw = true; }
            check(threw && h.web == null && h.pageArea.children.isEmpty(), "show failure propagates after releasing the partial owner");
            check(h.createdPages.get(1).destroys == 1 && !h.switchingTab && h.tabScrollRestorePage == null, "show failure clears tab-switch and stale scroll state");
        }
    }
    static void showReentryPreservesReplacement() {
        Main h = new Main(); h.stashTab(); h.nextRestoreFailure = true;
        h.nextRestoreHook = () -> h.createWebView();
        boolean threw = false; try { h.showTab(); } catch (LinkageError expected) { threw = true; }
        RemoteWebView failed = h.createdPages.get(1), live = h.createdPages.get(2);
        check(threw && failed.destroys == 1 && h.web == live && live.destroys == 0, "restore exception disposes only its captured page");
        check(h.pageArea.children.size() == 1 && !h.switchingTab && h.tabScrollRestorePage == null, "replacement UI survives failed restore with old scroll target cleared");
        Main entered = new Main(); entered.stashTab(); entered.nextCreateHook = () -> entered.showTab(); entered.showTab();
        check(entered.created == 1 && entered.web != null && !entered.switchingTab, "creation callback cannot recursively install a second live tab page");
    }
    static Main scrollOwner() {
        Main h = new Main(); h.web.x = h.web.y = 0;
        h.tabScrollRestorePage = h.web; h.tabScrollRestoreTab = h.tabs.current();
        h.tabScrollRestoreX = 80; h.tabScrollRestoreY = 900; h.tabScrollRestoreGeneration = h.web.pageGeneration();
        return h;
    }
    static void scrollCallbacksRespectOwnerTicketAndGeneration() {
        Main h = scrollOwner(); RemoteWebView page = h.web;
        h.restoreTabScroll(page, page.url, true);
        check(page.scrolls == 1 && page.x == 80 && page.y == 900 && page.tasks.size() == 1, "matching restore applies saved coordinates and schedules the guarded correction");
        page.x = page.y = 0; page.runTasks();
        check(page.scrolls == 2 && page.x == 80 && page.y == 900 && h.tabScrollRestorePage == null, "finished correction restores and releases its scroll owner");
        check(h.tabs.current().x == 80 && h.tabs.current().y == 900, "finished correction saves final restored coordinates");
        for (String stale : new String[] {"ticket", "generation", "page", "tab", "home", "destroyed"}) {
            Main old = scrollOwner(); RemoteWebView retiring = old.web;
            old.restoreTabScroll(retiring, retiring.url, true);
            if (stale.equals("ticket")) old.tabScrollRestoreTicket++;
            if (stale.equals("generation")) retiring.generation++;
            if (stale.equals("page")) old.createWebView();
            if (stale.equals("tab")) { old.tabs.items.add(new BrowserTabs.Tab()); old.tabs.selected = 1; }
            if (stale.equals("home")) old.homeVisible = true;
            if (stale.equals("destroyed")) old.destroyed = true;
            int saves = old.tabs.saves; retiring.runTasks();
            check(retiring.scrolls == 1 && old.tabs.saves == saves, "stale delayed restore has no scroll/save effect: " + stale);
        }
        Main wrong = scrollOwner(); wrong.restoreTabScroll(wrong.web, "https://example.test/other", true);
        check(wrong.web.scrolls == 0 && wrong.web.tasks.isEmpty(), "foreign URL cannot start a scroll restoration");
    }
    public static void main(String[] args) {
        normalStashRestoreAndResume(); homepageCastAndProxyGate(); pendingScrollSnapshotIsPreserved();
        providerFailuresStillDispose(); callbacksPreserveCapturedPageAndTab(); uploadCallbackIsDetachedBeforeNotification();
        showFailuresRetirePartialPages(); showReentryPreservesReplacement(); scrollCallbacksRespectOwnerTicketAndGeneration();
        System.out.println("Main tab-page lifecycle: 9 scenarios, " + checks + " checks passed");
    }
}
'''


def fragments():
    source = SOURCE.read_text(encoding='utf-8-sig')
    signatures = {
        'SAVE': 'private void saveTab()',
        'CANCEL': 'private void cancelTabScrollRestore()',
        'SCROLL': 'private void restoreTabScroll(WebView view, String url, boolean finished)',
        'STASH': 'private void stashTab()',
        'DISPOSE': 'private void disposeTabPage(RemoteWebView page)',
        'SHOW': 'private void showTab()',
        'RESUME': '@Override protected void onResume()',
    }
    return {marker: production_method(source, signature) for marker, signature in signatures.items()}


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
        print('Main tab-page lifecycle: 7 actual methods extracted; runtime not run')
        return
    output = ROOT / 'build/host-tab-page-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='tab-page-lifecycle-', dir=output) as temporary:
        folder = Path(temporary)
        def run(code):
            source = folder / 'TabPageLifecycleHostTest.java'
            source.write_text(code, encoding='utf-8')
            compiled = subprocess.run([str(args.jdk / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                                       '-Xlint:-options', '-d', str(folder), str(source)],
                                      capture_output=True, text=True, timeout=40)
            if compiled.returncode:
                raise AssertionError(compiled.stderr)
            return subprocess.run([str(args.jdk / 'java.exe'), '-cp', str(folder),
                                   'TabPageLifecycleHostTest'], capture_output=True, text=True, timeout=20)
        positive = run(java)
        if positive.returncode:
            raise AssertionError(positive.stderr)
        print(positive.stdout.strip())
        mutations = [
            ('old_owner_not_invalidated', 'STASH', 'web = null;', ''),
            ('old_page_not_disposed', 'STASH', 'finally { disposeTabPage(page); }', 'finally { }'),
            ('upload_callback_not_detached', 'STASH', 'callback = uploadCallback; uploadCallback = null;', 'callback = uploadCallback;'),
            ('scroll_ticket_not_revoked', 'CANCEL', '++tabScrollRestoreTicket;', ''),
            ('state_saved_to_callback_tab', 'STASH', 'tab.state = state;', 'tabs.current().state = state;'),
            ('failed_restore_not_disposed', 'SHOW', 'try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }', ''),
            ('stale_scroll_ticket_allowed', 'SCROLL', 'tabScrollRestoreTicket != ticket', 'false'),
            ('stale_scroll_generation_allowed', 'SCROLL', 'page.pageGeneration() != generation', 'false'),
        ]
        for label, marker, before, after in mutations:
            if parts[marker].count(before) != 1:
                raise AssertionError('Ambiguous mutation target: ' + label)
            altered = dict(parts)
            altered[marker] = altered[marker].replace(before, after, 1)
            negative = run(assemble(altered))
            if negative.returncode == 0 or 'java.lang.AssertionError:' not in negative.stderr:
                raise AssertionError('Regression mutation not rejected: ' + label + '\n' + negative.stderr)
        print('Main tab-page negative controls: ' + str(len(mutations)) + ' actual-source regressions rejected')


if __name__ == '__main__':
    main()
