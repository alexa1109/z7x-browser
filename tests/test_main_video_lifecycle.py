#!/usr/bin/env python3
"""Run actual Main/Popup fullscreen lifecycle Java against host view doubles.

This checks ownership, callback exceptions/reentrancy and renderer cleanup.
It does not execute Android, render video, allocate codecs or require ADB.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JAVA = ROOT / 'app/src/main/java/com/lantern/tvbrowser'


def production_method(source, signature):
    if source.count(signature) != 1:
        raise AssertionError('Production method missing or ambiguous: ' + signature)
    start = source.index(signature)
    opening = source.index('{', start)
    depth = 0
    for offset in range(opening, len(source)):
        if source[offset] == '{':
            depth += 1
        elif source[offset] == '}':
            depth -= 1
            if depth == 0:
                return source[start:offset + 1]
    raise AssertionError('Unterminated production method: ' + signature)


HARNESS = r'''import java.util.ArrayList;
import java.util.HashMap;
public final class MainVideoLifecycleHostTest {
    static int checks;
    static void check(boolean value, String message) {
        checks++; if (!value) throw new AssertionError(message);
    }
    static class View {
        static final int VISIBLE = 0, GONE = 8;
        int visibility = VISIBLE, focusCount;
        void setVisibility(int value) { visibility = value; }
        void requestFocus() { focusCount++; }
    }
    static class FrameLayout extends View {
        static class LayoutParams { LayoutParams(int width, int height) {} }
        final ArrayList<View> children = new ArrayList<>();
        boolean failRemove; int removes;
        void addView(View view, LayoutParams params) { children.add(view); }
        void removeView(View view) { removes++; children.remove(view); if (failRemove) throw new LinkageError("detach"); }
    }
    static class WebView extends View {}
    static class RemoteWebView extends WebView {
        int destroyCount, stops;
        String fail; final ArrayList<String> releases = new ArrayList<>(); Runnable destroyHook;
        void release(String step) { releases.add(step); if (step.equals(fail)) throw new LinkageError(step); }
        void stopInput() { stops++; release("input"); }
        void stopLoading() { release("loading"); }
        void onPause() { release("pause"); }
        void setWebChromeClient(Object value) { release("chrome"); }
        void setWebViewClient(Object value) { release("client"); }
        void destroy() { destroyCount++; if (destroyHook != null) destroyHook.run(); release("destroy"); }
    }
    static class WebChromeClient {
        interface CustomViewCallback { void onCustomViewHidden(); }
    }
    static class android { static class webkit { static class RenderProcessGoneDetail {} } }
    interface Host {
        void showVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback);
        void hideVideo();
        void hideVideo(RemoteWebView owner);
        void onEmpty();
        void toast(String message);
    }
    static class Main {
        RemoteWebView web, videoOwner;
        Popup popups;
        View customVideo;
        WebChromeClient.CustomViewCallback videoCallback;
        boolean destroyed, hidingVideo, homeVisible, proxyReady = true, failEmpty;
        int messages, homeShows, emptyCalls, immersiveCalls;
        final FrameLayout root = new FrameLayout(), column = new FrameLayout(), pageArea = new FrameLayout();
        void toast(String value) {}
        void message(String title, String value) { messages++; }
        void showHome() { homeShows++; homeVisible = true; }
        void immersive() { immersiveCalls++; }
        /* LIVE */
        /* FINISH */
        /* SHOW */
        /* CLOSE */
        /* DISPOSE */
        final class Chrome extends WebChromeClient {
            final RemoteWebView page;
            Chrome(RemoteWebView page) { this.page = page; }
            /* MAIN_SHOW */
            /* MAIN_HIDE */
            /* GONE */
        }
        final class PopupHost implements Host {
            /* HOST_SHOW */
            /* HOST_HIDE_ALL */
            /* HOST_HIDE */
            public void onEmpty() { emptyCalls++; if (failEmpty) throw new LinkageError("host empty"); }
            public void toast(String message) { }
        }
        RemoteWebView installMain() {
            RemoteWebView page = new RemoteWebView(); web = page; homeVisible = false;
            pageArea.addView(page, new FrameLayout.LayoutParams(-1, -1)); return page;
        }
        Popup popup() {
            if (popups == null) popups = new Popup(pageArea, new PopupHost());
            return popups;
        }
    }
    static class Popup {
        final ArrayList<RemoteWebView> children = new ArrayList<>();
        final HashMap<RemoteWebView, FrameLayout> frames = new HashMap<>();
        final HashMap<RemoteWebView, Object> captions = new HashMap<>();
        final FrameLayout area;
        final Host host;
        boolean closing, handlingRendererFailure;
        Popup(FrameLayout area, Host host) { this.area = area; this.host = host; }
        /* ACTIVE */
        /* CURRENT */
        /* IS_CURRENT */
        /* REQUEST_FOCUS */
        /* POPUP_CLOSE */
        /* POPUP_CLOSE_ALL */
        final class Chrome extends WebChromeClient {
            final RemoteWebView page;
            Chrome(RemoteWebView page) { this.page = page; }
            /* POPUP_SHOW */
            /* POPUP_HIDE */
            /* POPUP_GONE */
        }
        RemoteWebView install() {
            RemoteWebView page = new RemoteWebView(); FrameLayout frame = new FrameLayout();
            frame.addView(page, new FrameLayout.LayoutParams(-1, -1));
            children.add(page); frames.put(page, frame); captions.put(page, new Object());
            area.addView(frame, new FrameLayout.LayoutParams(-1, -1)); return page;
        }
    }
    static void ownerClosesOnceBeforeCallback() {
        Main h = new Main(); RemoteWebView a = h.installMain(); Main.Chrome c = h.new Chrome(a);
        final int[] callbacks = {0}; View fullscreen = new View();
        c.onShowCustomView(fullscreen, () -> {
            callbacks[0]++;
            check(h.customVideo == null && h.videoOwner == null && h.videoCallback == null, "state invalid before callback");
            check(!h.root.children.contains(fullscreen) && h.column.visibility == View.VISIBLE, "layout restored before callback");
        });
        check(h.videoOwner == a && h.column.visibility == View.GONE, "main page owns fullscreen");
        c.onHideCustomView(); c.onHideCustomView(); h.closeVideo();
        check(callbacks[0] == 1 && !h.hidingVideo, "owner closes once and guard resets");
    }
    static void oldMainOwnerCannotAffectReplacement() {
        Main h = new Main(); RemoteWebView a = h.installMain(); Main.Chrome old = h.new Chrome(a);
        final int[] callbacks = {0,0,0};
        old.onShowCustomView(new View(), () -> callbacks[0]++); h.closeVideo();
        RemoteWebView b = h.installMain(); Main.Chrome next = h.new Chrome(b); View fullscreen = new View();
        next.onShowCustomView(fullscreen, () -> callbacks[1]++); old.onHideCustomView();
        old.onShowCustomView(new View(), () -> callbacks[2]++);
        check(h.customVideo == fullscreen && h.videoOwner == b, "old main owner cannot dismiss replacement");
        check(callbacks[0] == 1 && callbacks[1] == 0 && callbacks[2] == 1, "stale main show rejected exactly once");
        next.onHideCustomView(); check(callbacks[1] == 1, "replacement owner can close");
    }
    static void reentrantSessionRejectedAndLaterSessionAllowed() {
        Main h = new Main(); RemoteWebView a = h.installMain(); Main.Chrome old = h.new Chrome(a);
        final int[] callbacks = {0,0}; final RemoteWebView[] replacement = {null};
        old.onShowCustomView(new View(), () -> {
            callbacks[0]++; replacement[0] = h.installMain(); h.closeVideo();
            h.showCustomVideo(replacement[0], new View(), () -> callbacks[1]++);
            old.onHideCustomView();
        });
        h.closeVideo();
        check(callbacks[0] == 1 && callbacks[1] == 1, "callback reentry is bounded");
        check(h.customVideo == null && h.videoCallback == null && !h.hidingVideo, "callback cannot install session during teardown");
        View fullscreen = new View(); h.showCustomVideo(replacement[0], fullscreen, () -> callbacks[1]++);
        old.onHideCustomView();
        check(h.customVideo == fullscreen && h.videoOwner == replacement[0], "later valid session survives old owner hide");
        h.closeVideo(); check(callbacks[1] == 2, "later callback retained");
    }
    static void callbackExceptionsDoNotLeakState() {
        for (boolean linkage : new boolean[] {false, true}) {
            Main h = new Main(); RemoteWebView a = h.installMain();
            h.showCustomVideo(a, new View(), () -> {
                if (linkage) throw new NoClassDefFoundError("provider boundary");
                throw new IllegalStateException("provider exited");
            });
            h.closeVideo();
            check(h.customVideo == null && h.videoOwner == null && h.videoCallback == null && !h.hidingVideo, "provider exception cannot retain state");
            h.showCustomVideo(a, new View(), null); check(h.customVideo != null, "valid session works after provider exception");
            h.closeVideo();
        }
    }
    static void rejectHiddenDestroyedDuplicateAndNullShows() {
        Main h = new Main(); RemoteWebView a = h.installMain(); final int[] rejected = {0};
        h.homeVisible = true; h.showCustomVideo(a, new View(), () -> rejected[0]++);
        h.homeVisible = false; h.showCustomVideo(null, new View(), () -> rejected[0]++);
        h.showCustomVideo(a, null, () -> rejected[0]++);
        h.destroyed = true; h.showCustomVideo(a, new View(), () -> rejected[0]++); h.destroyed = false;
        check(h.customVideo == null && rejected[0] == 4, "hidden destroyed and null owners rejected");
        View fullscreen = new View(); h.showCustomVideo(a, fullscreen, null);
        h.showCustomVideo(a, new View(), () -> { rejected[0]++; throw new IllegalStateException("rejected callback"); });
        check(h.customVideo == fullscreen && rejected[0] == 5, "duplicate show cannot replace current session");
        h.destroyed = true; int focus = a.focusCount; h.closeVideo();
        check(a.focusCount == focus && !h.hidingVideo, "destroyed cleanup does not restore focus");
    }
    static void popupOwnershipAndClosure() {
        Main h = new Main(); h.installMain(); Popup p = h.popup();
        RemoteWebView a = p.install(), b = p.install(); Popup.Chrome old = p.new Chrome(a), current = p.new Chrome(b);
        final int[] callbacks = {0,0}; View fullscreen = new View();
        old.onShowCustomView(new View(), () -> callbacks[0]++);
        check(callbacks[0] == 1 && h.customVideo == null, "hidden popup cannot claim fullscreen");
        current.onShowCustomView(fullscreen, () -> callbacks[1]++); old.onHideCustomView(); p.close(a);
        check(h.customVideo == fullscreen && h.videoOwner == b && callbacks[1] == 0, "closing other popup preserves owner");
        check(a.destroyCount == 1 && b.destroyCount == 0, "only requested popup destroyed");
        p.close(b);
        check(callbacks[1] == 1 && b.destroyCount == 1 && h.customVideo == null, "owner close releases fullscreen and view");
        check(h.column.visibility == View.VISIBLE && h.emptyCalls == 1, "popup close restores normal layout once");
        old.onShowCustomView(new View(), () -> callbacks[0]++); old.onHideCustomView();
        check(callbacks[0] == 2 && h.customVideo == null, "closed popup callbacks remain stale");
    }
    static void closeAllReentryDoesNotRepeatCleanup() {
        Main h = new Main(); h.installMain(); Popup p = h.popup();
        RemoteWebView a = p.install(), b = p.install(); final int[] callbacks = {0,0};
        h.showCustomVideo(b, new View(), () -> {
            callbacks[0]++; p.closeAll();
            h.showCustomVideo(a, new View(), () -> callbacks[1]++);
        });
        p.closeAll();
        check(a.destroyCount == 1 && b.destroyCount == 1 && !p.active(), "reentrant closeAll destroys each popup once");
        check(callbacks[0] == 1 && callbacks[1] == 1 && h.emptyCalls == 1, "closing stack rejects replacement and notifies once");
        check(h.customVideo == null && !h.hidingVideo && !p.closing, "all teardown guards reset");
    }
    static void rendererGoneReleasesFullscreenAndSharedPopups() {
        Main h = new Main(); RemoteWebView main = h.installMain(); Main.Chrome c = h.new Chrome(main);
        Popup p = h.popup(); RemoteWebView child = p.install(); final int[] callbacks = {0};
        h.showCustomVideo(child, new View(), () -> {
            callbacks[0]++;
            check(h.web == null && main.destroyCount == 0, "renderer owner invalidated before callbacks");
            throw new IllegalStateException("dead renderer callback");
        });
        check(c.onRenderProcessGone(main, null), "renderer gone handled");
        check(main.destroyCount == 1 && child.destroyCount == 1 && h.web == null && !p.active(), "failed main and popup resources released");
        check(callbacks[0] == 1 && h.customVideo == null && h.column.visibility == View.VISIBLE, "renderer gone removes fullscreen overlay");
        check(!h.proxyReady && h.messages == 1 && h.homeShows == 1, "renderer failure returns to recovery UI");
        c.onRenderProcessGone(main, null);
        check(main.destroyCount == 1 && h.messages == 1 && h.homeShows == 1, "duplicate renderer gone ignored");
    }
    static void staleRendererGoneCannotDestroyNewMain() {
        Main h = new Main(); RemoteWebView a = h.installMain(); Main.Chrome old = h.new Chrome(a);
        RemoteWebView b = h.installMain(); View fullscreen = new View(); h.showCustomVideo(b, fullscreen, null);
        old.onRenderProcessGone(a, null);
        check(h.web == b && b.destroyCount == 0 && h.customVideo == fullscreen && h.proxyReady, "late gone cannot destroy new page or fullscreen");
        check(h.messages == 0 && h.homeShows == 0, "late gone cannot replace new UI");
        Main.Chrome current = h.new Chrome(b); current.onRenderProcessGone(a, null);
        check(h.web == b && b.destroyCount == 0, "mismatched callback view rejected");
        h.destroyed = true; current.onRenderProcessGone(b, null);
        check(b.destroyCount == 0 && h.web == b, "destroy path owns cleanup after activity invalidation");
    }
    static void rendererCallbackCannotDestroyReentrantReplacement() {
        Main h = new Main(); RemoteWebView a = h.installMain(); Main.Chrome old = h.new Chrome(a);
        final RemoteWebView[] replacement = {null}; final int[] rejected = {0};
        h.showCustomVideo(a, new View(), () -> {
            replacement[0] = h.installMain();
            h.showCustomVideo(replacement[0], new View(), () -> rejected[0]++);
        });
        old.onRenderProcessGone(a, null);
        check(a.destroyCount == 1 && h.web == replacement[0] && replacement[0].destroyCount == 0, "renderer cleanup targets captured failed instance only");
        check(rejected[0] == 1 && h.customVideo == null && !h.hidingVideo, "renderer callback cannot reenter fullscreen");
        check(h.homeShows == 0 && h.messages == 0, "renderer recovery does not cover replacement UI");
    }
    static void failingMainReleaseStillAttemptsEveryStep() {
        for (String step : new String[] {"input", "loading", "pause", "detach", "chrome", "client", "destroy"}) {
            Main h = new Main(); RemoteWebView page = h.installMain(); page.fail = step;
            h.pageArea.failRemove = step.equals("detach");
            h.new Chrome(page).onRenderProcessGone(page, null);
            check(page.destroyCount == 1 && h.web == null, "main release attempts destroy after " + step);
            check(page.releases.size() == 6 && h.pageArea.removes == 1, "main release attempts every step after " + step);
            check(h.messages == 1 && h.homeShows == 1, "main cleanup failure still reaches recovery after " + step);
        }
    }
    static void failingPopupReleaseCannotStrandSiblings() {
        for (String step : new String[] {"input", "loading", "pause", "detach", "chrome", "client", "destroy"}) {
            Main h = new Main(); h.installMain(); Popup p = h.popup();
            RemoteWebView a = p.install(), b = p.install(); a.fail = step;
            FrameLayout frame = p.frames.get(a); frame.failRemove = step.equals("detach");
            p.closeAll();
            check(a.destroyCount == 1 && b.destroyCount == 1, "popup failure cannot strand sibling after " + step);
            check(a.releases.size() == 6 && frame.removes == 1, "popup attempts every release step after " + step);
            check(!p.active() && p.frames.isEmpty() && p.captions.isEmpty() && !p.closing, "popup registries and guard cleared after " + step);
            check(h.emptyCalls == 1, "popup stack completion notified once after " + step);
        }
        Main h = new Main(); h.installMain(); Popup p = h.popup();
        RemoteWebView a = p.install(), b = p.install();
        a.destroyHook = () -> p.close(a); p.closeAll();
        check(a.destroyCount == 1 && b.destroyCount == 1, "popup callback reentry never destroys old page twice");
        Main failingDetach = new Main(); RemoteWebView main = failingDetach.installMain();
        Popup others = failingDetach.popup(); RemoteWebView child = others.install();
        failingDetach.showCustomVideo(child, new View(), null); failingDetach.root.failRemove = true;
        failingDetach.new Chrome(main).onRenderProcessGone(main, null);
        check(main.destroyCount == 1 && child.destroyCount == 1, "fullscreen detach failure cannot skip main or popup cleanup");
    }
    static void popupRendererHostFailureResetsRecoveryGuard() {
        Main h = new Main(); h.installMain(); Popup p = h.popup();
        RemoteWebView a = p.install(), b = p.install(); h.failEmpty = true;
        Popup.Chrome old = p.new Chrome(a);
        check(old.onRenderProcessGone(a, null), "popup renderer host failure still acknowledged");
        check(a.destroyCount == 1 && b.destroyCount == 1 && !p.active(), "popup renderer releases every sibling before failing host notification");
        check(!p.handlingRendererFailure && !p.closing, "popup renderer and close guards reset even if host notification throws");
        old.onRenderProcessGone(a, null); check(h.emptyCalls == 1, "old popup renderer callback remains stale");
        h.failEmpty = false; RemoteWebView next = p.install();
        p.new Chrome(next).onRenderProcessGone(next, null);
        check(next.destroyCount == 1 && h.emptyCalls == 2, "later popup renderer recovery is not blocked by earlier host failure");
    }
    public static void main(String[] args) {
        ownerClosesOnceBeforeCallback(); oldMainOwnerCannotAffectReplacement();
        reentrantSessionRejectedAndLaterSessionAllowed(); callbackExceptionsDoNotLeakState();
        rejectHiddenDestroyedDuplicateAndNullShows(); popupOwnershipAndClosure();
        closeAllReentryDoesNotRepeatCleanup(); rendererGoneReleasesFullscreenAndSharedPopups();
        staleRendererGoneCannotDestroyNewMain(); rendererCallbackCannotDestroyReentrantReplacement();
        failingMainReleaseStillAttemptsEveryStep(); failingPopupReleaseCannotStrandSiblings();
        popupRendererHostFailureResetsRecoveryGuard();
        System.out.println("Main/Popup fullscreen lifecycle: 13 scenarios, " + checks + " checks passed");
    }
}
'''


def harness():
    main = (JAVA / 'MainActivity.java').read_text(encoding='utf-8-sig')
    popup = (JAVA / 'WebPopupController.java').read_text(encoding='utf-8-sig')
    replacements = {
        'LIVE': (main, 'private boolean isVideoOwnerLive(RemoteWebView owner)'),
        'FINISH': (main, 'private static void finishVideoCallback(WebChromeClient.CustomViewCallback callback)'),
        'SHOW': (main, 'private void showCustomVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback)'),
        'CLOSE': (main, 'private void closeVideo()'),
        'DISPOSE': (main, 'private void disposeTabPage(RemoteWebView page)'),
        'MAIN_SHOW': (main, 'public void onShowCustomView(View view, CustomViewCallback callback)'),
        'MAIN_HIDE': (main, 'public void onHideCustomView()'),
        'GONE': (main, 'public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail)'),
        'HOST_SHOW': (main, 'public void showVideo(RemoteWebView owner, View view, WebChromeClient.CustomViewCallback callback)'),
        'HOST_HIDE_ALL': (main, 'public void hideVideo()'),
        'HOST_HIDE': (main, 'public void hideVideo(RemoteWebView owner)'),
        'ACTIVE': (popup, 'boolean active()'),
        'CURRENT': (popup, 'private RemoteWebView current()'),
        'IS_CURRENT': (popup, 'boolean isCurrent(RemoteWebView page)'),
        'REQUEST_FOCUS': (popup, 'void requestFocus()'),
        'POPUP_CLOSE': (popup, 'private void close(RemoteWebView page)'),
        'POPUP_CLOSE_ALL': (popup, 'void closeAll()'),
        'POPUP_SHOW': (popup, 'public void onShowCustomView(View view, CustomViewCallback callback)'),
        'POPUP_HIDE': (popup, 'public void onHideCustomView()'),
        'POPUP_GONE': (popup, 'public boolean onRenderProcessGone(WebView view, android.webkit.RenderProcessGoneDetail detail)'),
    }
    java = HARNESS
    for marker, (source, signature) in replacements.items():
        java = java.replace('/* ' + marker + ' */', production_method(source, signature))
    create = production_method(popup, 'boolean create(boolean userGesture, Message result)')
    if not create.split('{', 1)[1].lstrip().startswith('if (closing) return false;'):
        raise AssertionError('Popup creation must reject stack teardown reentry')
    if 'final RemoteWebView page = new RemoteWebView(this);' not in main:
        raise AssertionError('Main callbacks must capture their creating WebView')
    if '/* ' in java:
        raise AssertionError('Unresolved production method marker')
    return java


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-source', action='store_true', help='Validate production extraction without claiming runtime checks')
    parser.add_argument('--jdk', type=Path, default=ROOT / '.toolchain/jdk/bin')
    args = parser.parse_args()
    java = harness()
    if args.check_source:
        print('Main/Popup lifecycle source extraction: 20 actual methods and captured-page/create guards verified; runtime not run')
        return
    output = ROOT / 'build/host-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='main-video-', dir=output) as temporary:
        folder = Path(temporary)
        source = folder / 'MainVideoLifecycleHostTest.java'
        def run(code):
            source.write_text(code, encoding='utf-8')
            compiled = subprocess.run([str(args.jdk / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                                       '-Xlint:-options', '-d', str(folder), str(source)],
                                      capture_output=True, text=True, timeout=40)
            if compiled.returncode:
                raise AssertionError(compiled.stderr)
            return subprocess.run([str(args.jdk / 'java.exe'), '-cp', str(folder),
                                   'MainVideoLifecycleHostTest'], capture_output=True, text=True, timeout=20)
        positive = run(java)
        if positive.returncode:
            raise AssertionError(positive.stderr)
        print(positive.stdout.strip())
        mutations = [
            ('main_renderer_disposal_missing', 'try { disposeTabPage(page); } catch (RuntimeException | LinkageError ignored) { }', ''),
            ('main_pause_missing', 'try { page.onPause(); } finally {', 'try { } finally {'),
            ('popup_pause_missing', 'try { page.onPause(); } catch (RuntimeException | LinkageError ignored) { }', ''),
            ('popup_destroy_missing', 'try { page.destroy(); } catch (RuntimeException | LinkageError ignored) { }', ''),
            ('popup_renderer_guard_never_reset', 'finally { handlingRendererFailure = false; }', 'finally { }'),
        ]
        for label, before, after in mutations:
            if java.count(before) != 1:
                raise AssertionError('Ambiguous mutation target: ' + label)
            negative = run(java.replace(before, after, 1))
            if negative.returncode == 0 or 'java.lang.AssertionError:' not in negative.stderr:
                raise AssertionError('Regression mutation not rejected: ' + label + '\n' + negative.stderr)
        print('Main/Popup lifecycle negative controls: ' + str(len(mutations)) + ' actual-source regressions rejected')


if __name__ == '__main__':
    main()
