#!/usr/bin/env python3
"""Exercise exact MultiWindow ownership methods with fault-injection view doubles.

Offline host logic only: no Android, ADB, codecs, networking or private inputs.
Android settings configuration is a deliberate double; the real factory, open,
popup callback, release, renderer recovery, phone entry and destruction run.
"""
import argparse
from pathlib import Path
import subprocess
import tempfile

from test_multiwindow_video_lifecycle import production_method

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/MultiWindowActivity.java'

HARNESS = r'''import java.util.ArrayList;
public final class MultiFailureHostTest extends MultiFailureBase {
    static int checks;
    static void check(boolean yes, String message) { checks++; if (!yes) throw new AssertionError(message); }
    static class View {
        static final int VISIBLE=0, GONE=8; int visibility=VISIBLE;
        void setVisibility(int value) { visibility=value; }
    }
    static class FrameLayout extends View {
        static class LayoutParams { LayoutParams(int x,int y) {} }
        final ArrayList<View> children=new ArrayList<>();
        boolean failRemove; int removes; Runnable removeHook;
        void addView(View page, LayoutParams params) { children.add(page); }
        void removeAllViews() { children.clear(); }
        void removeView(View page) {
            removes++; children.remove(page); if(removeHook!=null) removeHook.run();
            if(failRemove) throw new LinkageError("detach");
        }
    }
    static class WebView extends View {
        static class WebViewTransport { WebView page; void setWebView(WebView value) { page=value; } }
    }
    static class WebChromeClient { interface CustomViewCallback { void onCustomViewHidden(); } }
    static class android { static class os { static class Message {
        Object obj=new WebView.WebViewTransport(); Runnable hook; boolean fail; int sends;
        void sendToTarget() { sends++; if(hook!=null)hook.run(); if(fail)throw new LinkageError("transport"); }
    } } }
    static class Prefs { int calls; String getString(String key,String fallback) { calls++; return fallback; } }
    static class UrlUtils { static String normalizeInput(String raw,String engine) { return raw; } }
    static class RemoteWebView extends WebView {
        final MultiFailureHostTest owner; final ArrayList<String> releases=new ArrayList<>();
        int destroyCount, loads; String fail; Runnable loadHook,destroyHook,stopHook; Chrome chrome;
        RemoteWebView(MultiFailureHostTest owner) { this.owner=owner; owner.allocated.add(this); }
        void release(String step) { releases.add(step); if(step.equals(fail))throw new LinkageError(step); }
        void stopInput() { if(stopHook!=null)stopHook.run(); release("input"); }
        void stopLoading() { release("loading"); }
        void onPause() { release("pause"); }
        void setWebChromeClient(Object ignored) { release("chrome"); }
        void setWebViewClient(Object ignored) { release("client"); }
        void destroy() { destroyCount++; if(destroyHook!=null)destroyHook.run(); release("destroy"); }
        void loadUrl(String url) { loads++; if(loadHook!=null)loadHook.run(); if("load".equals(fail))throw new LinkageError("load"); }
    }
    final RemoteWebView[] pages=new RemoteWebView[4];
    final boolean[] creatingPages=new boolean[4],paneScrollSaved=new boolean[4];
    final int[] paneFocusTicket=new int[4],emptyCount=new int[4],captionCount=new int[4];
    final java.util.Set<RemoteWebView> ownedPages=java.util.Collections.newSetFromMap(
        new java.util.IdentityHashMap<RemoteWebView,Boolean>());
    final FrameLayout[] contents={new FrameLayout(),new FrameLayout(),new FrameLayout(),new FrameLayout()};
    final FrameLayout root=new FrameLayout(),layout=new FrameLayout(); final Prefs prefs=new Prefs();
    final ArrayList<RemoteWebView> allocated=new ArrayList<>();
    int selected,enters,selections,toasts; boolean destroyed,handlingRendererFailure,hidingVideo;
    boolean failConfigure,linkageConfigure; Runnable configureHook;
    View video; RemoteWebView videoOwner; WebChromeClient.CustomViewCallback videoCallback;
    void empty(int slot) { emptyCount[slot]++; contents[slot].removeAllViews(); }
    void caption(int slot) { captionCount[slot]++; }
    void select(int slot) { selected=slot; selections++; }
    void enter() { if(!destroyed && !handlingRendererFailure)enters++; }
    void toast(String message) { toasts++; }
    void configure(int slot,RemoteWebView page) {
        page.chrome=new Chrome(slot,page); if(configureHook!=null)configureHook.run();
        if(failConfigure) { if(linkageConfigure)throw new LinkageError("configure"); throw new IllegalStateException("configure"); }
    }
    final class Chrome extends WebChromeClient {
        final int slot; final RemoteWebView page;
        Chrome(int slot,RemoteWebView page) { this.slot=slot; this.page=page; }
        /* POPUP */
        /* SHOW */
        /* HIDE */
    }
    /* CREATE */
    /* OPEN */
    /* DISPOSE */
    /* CLOSE */
    /* GONE */
    /* PHONE */
    /* FINISH */
    /* HIDE_VIDEO */
    /* DESTROY */
    RemoteWebView install(int slot) {
        RemoteWebView page=new RemoteWebView(this); pages[slot]=page; ownedPages.add(page);
        page.chrome=new Chrome(slot,page); contents[slot].addView(page,new FrameLayout.LayoutParams(-1,-1)); return page;
    }
    static void partialConfigurationFailuresReleaseAndReset() {
        for(boolean linkage:new boolean[]{false,true}) {
            MultiFailureHostTest h=new MultiFailureHostTest(); h.failConfigure=true; h.linkageConfigure=linkage;
            boolean failed=false; try { h.create(0); }catch(RuntimeException|LinkageError expected){failed=true;}
            RemoteWebView partial=h.allocated.get(0);
            check(failed && partial.destroyCount==1 && h.ownedPages.isEmpty(),"partial configure failure releases its exact allocation");
            check(!h.creatingPages[0] && h.pages[0]==null,"factory failure resets creation guard");
            h.failConfigure=false; h.open(0,"next");
            check(h.pages[0]!=null && h.pages[0].loads==1,"later normal open still works");
        }
    }
    static void fourOwnersAndCreationReentry() {
        MultiFailureHostTest h=new MultiFailureHostTest();
        h.configureHook=()->{ int count=h.allocated.size(),ticket=h.paneFocusTicket[0]; h.open(0,"reentry");
            check(h.allocated.size()==count && h.paneFocusTicket[0]==ticket && h.emptyCount[0]==0,"same-slot creation reentry cannot allocate or change pending pane state"); };
        h.open(0,"first"); h.configureHook=null; for(int i=1;i<4;i++)h.open(i,"next");
        check(h.allocated.size()==4 && h.ownedPages.size()==4,"all four valid live owners remain owned");
        check(h.pages[0].loads==1,"reentrant open cannot load the unpublished page");
        RemoteWebView occupied=h.pages[0]; boolean rejected=false;
        try{h.create(0);}catch(IllegalStateException expected){rejected=true;}
        check(rejected && h.pages[0]==occupied && h.allocated.size()==4,"factory cannot replace occupied pane");
    }
    static void factoryReplacementPreserved() {
        MultiFailureHostTest h=new MultiFailureHostTest(); final RemoteWebView[] replacement={null};
        h.configureHook=()->replacement[0]=h.install(0); h.open(0,"first");
        RemoteWebView old=h.allocated.get(0);
        check(old.destroyCount==1 && h.pages[0]==replacement[0] && replacement[0].destroyCount==0,"factory cannot overwrite callback replacement");
        check(h.ownedPages.size()==1 && h.ownedPages.contains(replacement[0]),"ownership retains only replacement after configure callback");
    }
    static void loadFailurePreservesReplacement() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView old=h.install(0); final RemoteWebView[] replacement={null};
        old.fail="load"; old.loadHook=()->replacement[0]=h.install(0); h.open(0,"bad");
        check(old.destroyCount==1 && h.pages[0]==replacement[0] && replacement[0].destroyCount==0,"load failure disposes captured owner only");
        check(h.emptyCount[0]==0 && h.ownedPages.size()==1,"load failure cannot clear replacement UI or ownership");
    }
    static void eachReleaseFailureStillDestroys() {
        for(String step:new String[]{"input","loading","pause","detach","chrome","client","destroy"}) {
            MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView old=h.install(0); old.fail=step;
            h.contents[0].failRemove=step.equals("detach"); h.close(0); h.disposePage(0,old);
            check(old.destroyCount==1 && old.releases.size()==6 && h.contents[0].removes==1,"every cleanup operation attempted exactly once after "+step);
            check(h.pages[0]==null && h.ownedPages.isEmpty(),"failed release drops old ownership after "+step);
        }
    }
    static void closeCallbackReplacementAndReentry() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView old=h.install(0); final RemoteWebView[] replacement={null};
        old.chrome.onShowCustomView(new View(),()->{
            check(h.pages[0]==null && !h.ownedPages.contains(old),"old ownership revoked before provider callback");
            h.disposePage(0,old); replacement[0]=h.install(0);
        }); old.destroyHook=()->h.disposePage(0,old); h.close(0);
        check(old.destroyCount==1 && h.pages[0]==replacement[0] && replacement[0].destroyCount==0,"reentrant close targets old page exactly once");
        check(h.emptyCount[0]==0 && h.video==null && !h.hidingVideo,"old close preserves replacement layout and restores fullscreen guard");
    }
    static void rendererSnapshotsOwnersBeforeCallbacks() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView[] old=new RemoteWebView[4];
        for(int i=0;i<4;i++)old[i]=h.install(i); final RemoteWebView[] replacement={null};
        old[0].chrome.onShowCustomView(new View(),()->{
            for(int i=0;i<4;i++)check(h.pages[i]==null,"all renderer owners invalidated before callback");
            int allocated=h.allocated.size(); h.open(2,"blocked"); h.openFromPhone("blocked");
            check(h.allocated.size()==allocated && h.enters==0,"renderer recovery blocks reentrant open and phone entry");
            replacement[0]=h.install(1);
        });
        check(h.handleRendererGone(0,old[0],old[0]),"renderer failure acknowledged");
        for(RemoteWebView page:old)check(page.destroyCount==1,"every captured renderer owner destroyed once");
        check(h.pages[1]==replacement[0] && replacement[0].destroyCount==0 && h.emptyCount[1]==0,"renderer snapshot cannot dispose replacement");
        check(h.ownedPages.size()==1 && !h.handlingRendererFailure,"renderer recovery retains only live owner and resets guard");
    }
    static void rendererFailuresResetGuardAndContinue() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView a=h.install(0),b=h.install(1);
        a.fail="input"; b.fail="destroy"; h.root.failRemove=true;
        a.chrome.onShowCustomView(new View(),()->{throw new LinkageError("callback");});
        h.handleRendererGone(0,a,a);
        check(a.destroyCount==1 && b.destroyCount==1 && h.ownedPages.isEmpty(),"renderer cleanup exceptions cannot strand sibling owners");
        check(!h.handlingRendererFailure && !h.hidingVideo && h.video==null,"renderer and video guards reset after exceptions");
        h.root.failRemove=false; h.open(0,"recovered"); check(h.pages[0]!=null,"open works after renderer failure cleanup");
    }
    static void staleRendererIgnored() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView old=h.install(0),next=h.install(0);
        h.handleRendererGone(0,old,old); h.handleRendererGone(0,next,old);
        check(h.pages[0]==next && old.destroyCount==0 && next.destroyCount==0,"stale or mismatched renderer callback ignored");
        h.destroyed=true; h.handleRendererGone(0,next,next);
        check(next.destroyCount==0 && h.pages[0]==next,"destroyed activity keeps cleanup with lifecycle owner");
    }
    static void popupRejectsStaleAndAcceptsCurrent() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView old=h.install(0),next=h.install(0);
        android.os.Message result=new android.os.Message();
        check(!old.chrome.onCreateWindow(old,false,true,result),"old popup opener rejected");
        check(!next.chrome.onCreateWindow(old,false,true,result),"mismatched popup view rejected");
        check(!next.chrome.onCreateWindow(next,false,false,result),"ungestured popup rejected");
        check(result.sends==0 && h.allocated.size()==2,"invalid popup never publishes or allocates");
        check(next.chrome.onCreateWindow(next,false,true,result),"current user popup accepted");
        check(h.pages[1]!=null && ((WebView.WebViewTransport)result.obj).page==h.pages[1] && result.sends==1,"valid popup publishes exact owned child");
    }
    static void popupFailuresReleaseOnlyCapturedChild() {
        MultiFailureHostTest h=new MultiFailureHostTest(); RemoteWebView opener=h.install(0); h.failConfigure=true;
        check(!opener.chrome.onCreateWindow(opener,false,true,new android.os.Message()),"child configuration error reported");
        check(h.allocated.get(1).destroyCount==1 && h.pages[1]==null && !h.creatingPages[1],"failed child allocation released and guard reset");
        h.failConfigure=false; android.os.Message result=new android.os.Message(); result.fail=true;
        final RemoteWebView[] replacement={null}; result.hook=()->replacement[0]=h.install(1);
        check(!opener.chrome.onCreateWindow(opener,false,true,result),"transport error reported");
        RemoteWebView old=h.allocated.get(2);
        check(old.destroyCount==1 && h.pages[1]==replacement[0] && replacement[0].destroyCount==0,"transport failure preserves replacement child");
        check(h.ownedPages.contains(opener) && h.ownedPages.contains(replacement[0]) && h.ownedPages.size()==2,"popup failure registry retains only live owners");
        android.os.Message replaced=new android.os.Message(); replaced.hook=()->h.install(2);
        check(!opener.chrome.onCreateWindow(opener,false,true,replaced),"transport callback replacement invalidates old success");
        check(h.allocated.get(4).destroyCount==1 && h.pages[2].destroyCount==0,"successful transport callback cannot leave abandoned old child");
    }
    static void blockedEntryAndDestroyCannotRebuild() {
        MultiFailureHostTest h=new MultiFailureHostTest(); h.destroyed=true; h.open(0,"blocked"); h.openFromPhone("blocked");
        check(h.allocated.isEmpty() && h.enters==0 && h.paneFocusTicket[0]==0,"destroyed entry cannot allocate, mutate pane tickets or enter");
        h.destroyed=false; h.handlingRendererFailure=true; h.open(0,"blocked"); h.openFromPhone("blocked");
        check(h.allocated.isEmpty() && h.enters==0 && h.paneFocusTicket[0]==0,"renderer entry cannot allocate, mutate pane tickets or enter");
        h.handlingRendererFailure=false; RemoteWebView old=h.install(0);
        old.chrome.onShowCustomView(new View(),()->h.destroyed=true); h.openFromPhone("blocked");
        check(h.allocated.size()==1 && old.loads==0 && h.enters==0 && h.prefs.calls==0,"phone entry rechecks state before preferences and navigation after provider callback");
        MultiFailureHostTest ending=new MultiFailureHostTest(); RemoteWebView a=ending.install(0),b=ending.install(1);
        a.chrome.onShowCustomView(new View(),()->{ ending.open(2,"blocked"); ending.openFromPhone("blocked"); });
        ending.root.failRemove=true; ending.onDestroy();
        check(a.destroyCount==1 && b.destroyCount==1 && ending.ownedPages.isEmpty(),"destroy releases all owners after fullscreen detach failure");
        check(ending.allocated.size()==2 && ending.superDestroys==1 && ending.destroyed,"destroy blocks callback reconstruction and calls super once");
    }
    public static void main(String[] args) {
        partialConfigurationFailuresReleaseAndReset(); fourOwnersAndCreationReentry();
        factoryReplacementPreserved(); loadFailurePreservesReplacement(); eachReleaseFailureStillDestroys();
        closeCallbackReplacementAndReentry(); rendererSnapshotsOwnersBeforeCallbacks();
        rendererFailuresResetGuardAndContinue(); staleRendererIgnored();
        popupRejectsStaleAndAcceptsCurrent(); popupFailuresReleaseOnlyCapturedChild();
        blockedEntryAndDestroyCannotRebuild();
        System.out.println("MultiWindow failure lifecycle: 12 scenarios, "+checks+" checks passed");
    }
}
class MultiFailureBase { int superDestroys; protected void onDestroy() { superDestroys++; } }
'''


def fragments():
    source = SOURCE.read_text(encoding='utf-8-sig')
    signatures = {
        'CREATE': 'private RemoteWebView create(final int slot)',
        'OPEN': 'private void open(int slot, String url)',
        'DISPOSE': 'private void disposePage(int slot, RemoteWebView page)',
        'CLOSE': 'private void close(int slot)',
        'GONE': 'private boolean handleRendererGone(int slot, RemoteWebView page, WebView view)',
        'PHONE': 'void openFromPhone(String raw)',
        'POPUP': 'public boolean onCreateWindow(WebView view, boolean dialog, boolean gesture, android.os.Message result)',
        'SHOW': 'public void onShowCustomView(View view, CustomViewCallback callback)',
        'HIDE': 'public void onHideCustomView()',
        'FINISH': 'private static void finishVideoCallback(WebChromeClient.CustomViewCallback callback)',
        'HIDE_VIDEO': 'private void hideVideo()',
        'DESTROY': '@Override protected void onDestroy()',
    }
    parts = {key: production_method(source, signature) for key, signature in signatures.items()}
    configure = production_method(source, 'private void configure(final int slot, final RemoteWebView page)')
    for token in ['s.setMediaPlaybackRequiresUserGesture(true)', 's.setSupportMultipleWindows(true)',
                  's.setBlockNetworkLoads(true)', 's.setBlockNetworkLoads(false)',
                  'WebSettings.MIXED_CONTENT_NEVER_ALLOW', 's.setAllowFileAccess(false)',
                  'return handleRendererGone(slot, page, view);']:
        if token not in configure:
            raise AssertionError('Configuration policy/callback changed: ' + token)
    if 'if (destroyed || handlingRendererFailure) return;' not in production_method(source, 'private void enter()'):
        raise AssertionError('Pane interaction must reject lifecycle teardown')
    return parts


def assemble(parts):
    java = HARNESS
    for marker, method in parts.items():
        java = java.replace('/* ' + marker + ' */', method)
    if '/* ' in java:
        raise AssertionError('Unresolved production method marker')
    return java


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jdk', type=Path, default=ROOT / '.toolchain/jdk/bin')
    parser.add_argument('--check-source', action='store_true')
    args = parser.parse_args()
    parts = fragments()
    if args.check_source:
        print('MultiWindow failure lifecycle: 12 exact production methods extracted; runtime not run')
        return
    output = ROOT / 'build/host-tests'
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='multiwindow-failure-', dir=output) as temporary:
        folder = Path(temporary)
        def run(code):
            source = folder / 'MultiFailureHostTest.java'
            source.write_text(code, encoding='utf-8')
            compiled = subprocess.run([str(args.jdk / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                                       '-Xlint:-options', '-d', str(folder), str(source)],
                                      capture_output=True, text=True, timeout=40)
            if compiled.returncode:
                raise AssertionError(compiled.stderr)
            return subprocess.run([str(args.jdk / 'java.exe'), '-cp', str(folder), 'MultiFailureHostTest'],
                                  capture_output=True, text=True, timeout=20)
        positive = run(assemble(parts))
        if positive.returncode:
            raise AssertionError(positive.stderr)
        print(positive.stdout.strip())
        mutations = [
            ('partial_page_not_disposed', 'CREATE', 'disposePage(slot, page); throw error;', 'throw error;'),
            ('duplicate_disposal_allowed', 'DISPOSE', '!ownedPages.remove(page)', '!ownedPages.contains(page)'),
            ('destroy_not_attempted', 'DISPOSE', 'try { page.destroy(); } catch (RuntimeException | LinkageError ignored) { }', ''),
            ('stale_popup_opener_allowed', 'POPUP', ' || view != page || pages[slot] != page', ''),
            ('renderer_disposes_current_replacement', 'GONE', 'disposePage(i, failed[i]);', 'disposePage(i, pages[i]);'),
            ('open_lifecycle_guard_missing', 'OPEN', 'if (destroyed || handlingRendererFailure || creatingPages[slot]) return;', ''),
            ('creation_reentry_guard_missing', 'OPEN', ' || creatingPages[slot]', ''),
            ('phone_callback_state_not_rechecked', 'PHONE', 'hideVideo();\n        if (destroyed || handlingRendererFailure) return;', 'hideVideo();'),
            ('renderer_guard_never_reset', 'GONE', 'finally { handlingRendererFailure = false; }', 'finally { }'),
        ]
        for label, marker, before, after in mutations:
            if parts[marker].count(before) != 1:
                raise AssertionError('Ambiguous mutation target: ' + label)
            altered = dict(parts)
            altered[marker] = altered[marker].replace(before, after, 1)
            negative = run(assemble(altered))
            if negative.returncode == 0 or 'java.lang.AssertionError:' not in negative.stderr:
                raise AssertionError('Regression mutation not rejected: ' + label + '\n' + negative.stderr)
        print('MultiWindow failure lifecycle negative controls: ' + str(len(mutations)) + ' actual-source regressions rejected')


if __name__ == '__main__':
    main()
