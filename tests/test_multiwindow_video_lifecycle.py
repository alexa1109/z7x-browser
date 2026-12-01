#!/usr/bin/env python3
"""Run exact production fullscreen lifecycle methods against host view doubles.

This regression checks ownership, callback ordering and reentrancy without
ADB, an APK build, Android execution, networking or private configuration.
It does not test rendering, codecs or the Android WebView implementation.
"""
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/MultiWindowActivity.java'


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
public final class MultiWindowVideoLifecycleHostTest {
    static int checks;
    static void check(boolean value, String message) {
        checks++; if (!value) throw new AssertionError(message);
    }
    static class View {
        static final int VISIBLE = 0, GONE = 8;
        int visibility = VISIBLE;
        void setVisibility(int value) { visibility = value; }
    }
    static class FrameLayout extends View {
        static class LayoutParams { LayoutParams(int width, int height) {} }
        final ArrayList<View> children = new ArrayList<>();
        void addView(View view, LayoutParams params) { children.add(view); }
        void removeView(View view) { children.remove(view); }
    }
    static class WebChromeClient {
        interface CustomViewCallback { void onCustomViewHidden(); }
    }
    static class RemoteWebView extends View {
        int destroyCount;
        void stopInput() {}
        void stopLoading() {}
        void onPause() {}
        void setWebChromeClient(Object value) {}
        void setWebViewClient(Object value) {}
        void destroy() { destroyCount++; }
    }
    final RemoteWebView[] pages = new RemoteWebView[4];
    final java.util.Set<RemoteWebView> ownedPages = java.util.Collections.newSetFromMap(
        new java.util.IdentityHashMap<RemoteWebView, Boolean>());
    final int[] paneFocusTicket = new int[4], emptyCount = new int[4];
    final boolean[] paneScrollSaved = new boolean[4];
    final FrameLayout[] contents = { new FrameLayout(), new FrameLayout(), new FrameLayout(), new FrameLayout() };
    final FrameLayout root = new FrameLayout(), layout = new FrameLayout();
    boolean destroyed, hidingVideo;
    View video;
    RemoteWebView videoOwner;
    WebChromeClient.CustomViewCallback videoCallback;
    void empty(int slot) { emptyCount[slot]++; }
    void caption(int slot) {}
    void toast(String message) {}
    final class Chrome extends WebChromeClient {
        final int slot; final RemoteWebView page;
        Chrome(int slot) { this.slot = slot; this.page = pages[slot]; }
        /* SHOW */
        /* HIDE */
    }
    /* FINISH */
    /* CLEANUP */
    /* CLOSE */
    /* DISPOSE */
    RemoteWebView install(int slot) {
        RemoteWebView page = new RemoteWebView(); pages[slot] = page; ownedPages.add(page);
        contents[slot].addView(page, new FrameLayout.LayoutParams(-1, -1)); return page;
    }
    static void closeOwnerBeforeDestroy() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        RemoteWebView a = h.install(0); Chrome c = h.new Chrome(0); final int[] callbacks = {0};
        View fullscreen = new View();
        c.onShowCustomView(fullscreen, () -> {
            callbacks[0]++; check(a.destroyCount == 0, "owner callback must precede destroy");
            check(h.video == null && h.videoOwner == null && h.videoCallback == null, "invalidate before callback");
            check(h.pages[0] == null, "closing owner cannot be reaccepted");
        });
        h.close(0);
        check(callbacks[0] == 1 && a.destroyCount == 1, "owner closes exactly once");
        check(!h.root.children.contains(fullscreen) && h.layout.visibility == View.VISIBLE, "restore normal layout");
        h.hideVideo(); c.onHideCustomView();
        check(callbacks[0] == 1, "duplicate hide is idempotent");
    }
    static void closingOtherOwnerPreservesFullscreen() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        RemoteWebView a = h.install(0), b = h.install(1); Chrome c = h.new Chrome(0);
        final int[] callbacks = {0}; View fullscreen = new View();
        c.onShowCustomView(fullscreen, () -> callbacks[0]++); h.close(1);
        check(h.videoOwner == a && h.video == fullscreen, "closing another pane preserves owner");
        check(callbacks[0] == 0 && b.destroyCount == 1 && a.destroyCount == 0, "only target pane destroyed");
        check(h.layout.visibility == View.GONE && h.root.children.contains(fullscreen), "fullscreen stays attached");
    }
    static void staleOwnerCannotDismissReplacement() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        h.install(0); RemoteWebView b = h.install(1); Chrome old = h.new Chrome(0), current = h.new Chrome(1);
        final int[] callbacks = {0,0,0};
        old.onShowCustomView(new View(), () -> callbacks[0]++); h.close(0);
        View fullscreen = new View(); current.onShowCustomView(fullscreen, () -> callbacks[1]++);
        old.onHideCustomView(); old.onShowCustomView(new View(), () -> callbacks[2]++);
        check(h.video == fullscreen && h.videoOwner == b, "old callbacks cannot clear new fullscreen");
        check(callbacks[0] == 1 && callbacks[1] == 0 && callbacks[2] == 1, "stale show rejected once");
        current.onHideCustomView(); check(callbacks[1] == 1, "current owner can hide");
    }
    static void rejectReentrantShowAndAllowLaterShow() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        h.install(0); RemoteWebView b = h.install(1); Chrome old = h.new Chrome(0), next = h.new Chrome(1);
        final int[] callbacks = {0,0};
        old.onShowCustomView(new View(), () -> {
            callbacks[0]++; h.hideVideo();
            next.onShowCustomView(new View(), () -> callbacks[1]++); old.onHideCustomView();
        });
        h.hideVideo();
        check(callbacks[0] == 1 && callbacks[1] == 1, "reentrant show rejected and callbacks bounded");
        check(h.video == null && h.videoOwner == null && !h.hidingVideo, "cleanup leaves no session or guard");
        View fullscreen = new View(); next.onShowCustomView(fullscreen, () -> {}); old.onHideCustomView();
        check(h.video == fullscreen && h.videoOwner == b, "later legitimate session survives old hide");
    }
    static void callbackFailureCannotPreventDestroy() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        RemoteWebView a = h.install(0); Chrome c = h.new Chrome(0);
        c.onShowCustomView(new View(), () -> { throw new IllegalStateException("provider exited"); });
        h.close(0);
        check(a.destroyCount == 1 && h.video == null && !h.hidingVideo, "provider failure does not leak owner");
        h.install(1); Chrome next = h.new Chrome(1);
        next.onShowCustomView(new View(), () -> { throw new NoClassDefFoundError("renderer boundary"); });
        h.hideVideo(); check(h.video == null && !h.hidingVideo, "linkage failure clears guard");
    }
    static void rejectDestroyedAndDuplicateShows() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        h.install(0); h.install(1); Chrome a = h.new Chrome(0), b = h.new Chrome(1);
        final int[] callbacks = {0,0}; View fullscreen = new View();
        a.onShowCustomView(fullscreen, () -> callbacks[0]++);
        b.onShowCustomView(new View(), () -> callbacks[1]++);
        check(h.video == fullscreen && callbacks[0] == 0 && callbacks[1] == 1, "duplicate show cannot replace owner");
        h.hideVideo(); h.destroyed = true;
        b.onShowCustomView(new View(), () -> callbacks[1]++);
        check(h.video == null && callbacks[1] == 2, "destroyed activity rejects show");
    }
    static void reentrantReplacementPaneIsNotErased() {
        MultiWindowVideoLifecycleHostTest h = new MultiWindowVideoLifecycleHostTest();
        RemoteWebView a = h.install(0); Chrome c = h.new Chrome(0);
        c.onShowCustomView(new View(), () -> h.install(0)); h.close(0);
        check(h.pages[0] != null && h.pages[0] != a && h.pages[0].destroyCount == 0, "replacement pane remains installed");
        check(h.emptyCount[0] == 0 && a.destroyCount == 1, "old close cannot erase replacement");
    }
    public static void main(String[] args) {
        closeOwnerBeforeDestroy(); closingOtherOwnerPreservesFullscreen();
        staleOwnerCannotDismissReplacement(); rejectReentrantShowAndAllowLaterShow();
        callbackFailureCannotPreventDestroy(); rejectDestroyedAndDuplicateShows();
        reentrantReplacementPaneIsNotErased();
        System.out.println("MultiWindow fullscreen lifecycle: 7 scenarios, " + checks + " checks passed");
    }
}
'''


def main():
    source = SOURCE.read_text(encoding='utf-8-sig')
    replacements = {
        '/* SHOW */': 'public void onShowCustomView(View view, CustomViewCallback callback)',
        '/* HIDE */': 'public void onHideCustomView()',
        '/* FINISH */': 'private static void finishVideoCallback(WebChromeClient.CustomViewCallback callback)',
        '/* CLEANUP */': 'private void hideVideo()',
        '/* CLOSE */': 'private void close(int slot)',
        '/* DISPOSE */': 'private void disposePage(int slot, RemoteWebView page)',
    }
    java = HARNESS
    for marker, signature in replacements.items():
        java = java.replace(marker, production_method(source, signature))
    output = ROOT / 'build/host-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='multiwindow-video-', dir=output) as temporary:
        folder = Path(temporary)
        test_source = folder / 'MultiWindowVideoLifecycleHostTest.java'
        test_source.write_text(java, encoding='utf-8')
        subprocess.run([str(ROOT / '.toolchain/jdk/bin/javac.exe'), '-encoding', 'UTF-8',
                        '--release', '8', '-Xlint:-options', '-d', str(folder), str(test_source)], check=True)
        subprocess.run([str(ROOT / '.toolchain/jdk/bin/java.exe'), '-cp', str(folder),
                        'MultiWindowVideoLifecycleHostTest'], check=True)


if __name__ == '__main__':
    main()
