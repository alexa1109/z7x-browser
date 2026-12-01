#!/usr/bin/env python3
"""Run actual popup tools/helper Java with native-menu scheduler doubles.

Offline only. The real Android focus/Chromium behavior is intentionally not
simulated or claimed; this verifies dispatch order, one action, and stale guards.
"""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/WebPopupController.java'
OUTPUT = ROOT / 'build/qa/popup-menu-paging-host'
JDK = ROOT / '.toolchain/jdk/bin'

HARNESS = r'''
import java.util.ArrayList;
import java.util.List;

public final class PopupMenuHost {
    static int assertions;
    static boolean menuShowing;
    static void check(boolean ok, String message) {
        assertions++; if (!ok) throw new AssertionError(message);
    }
    interface Click { void run(Dialog dialog, int which); }
    static class Dialog {
        void dismiss() { menuShowing = false; }
    }
    static final class AlertDialog extends Dialog {
        Click click;
        void select(int which) {
            check(menuShowing, "selection needs showing native menu");
            try { click.run(this, which); } finally { dismiss(); }
        }
        static final class Builder {
            final AlertDialog dialog = new AlertDialog();
            Builder(Object ignored) { }
            Builder setTitle(String ignored) { return this; }
            Builder setItems(String[] ignored, Click click) { dialog.click = click; return this; }
            Builder setNegativeButton(String ignored, Object callback) { return this; }
            AlertDialog create() { return dialog; }
        }
    }
    static final class RemoteWebView {
        static final String MODE_TV="tv", MODE_CURSOR="cursor", MODE_SCROLL="scroll";
        final List<Runnable> pending = new ArrayList<>();
        final List<Long> delays = new ArrayList<>();
        boolean attached=true, shown=true, windowFocus=true, focused=true;
        boolean requestedWhileMenu, requestedWithoutWindow, queuedWhileMenu, scrolledWhileMenu, focusGranted=true;
        int generation=1, focusCalls, scrollCalls, direction, modeChanges;
        String getTitle() { return "owned popup"; }
        void stopInput() { }
        boolean canGoBack() { return true; }
        boolean canGoForward() { return true; }
        void goBack() { generation++; }
        void goForward() { generation++; }
        void reload() { generation++; }
        void setNavigationMode(String ignored) { modeChanges++; }
        void requestFocus() { focusCalls++; requestedWhileMenu |= menuShowing; requestedWithoutWindow |= !windowFocus; focused=focusGranted; }
        int pageGeneration() { return generation; }
        boolean isAttachedToWindow() { return attached; }
        boolean isShown() { return shown; }
        boolean hasWindowFocus() { return windowFocus; }
        boolean isFocused() { return focused; }
        void postDelayed(Runnable action, long delay) { queuedWhileMenu |= menuShowing; pending.add(action); delays.add(delay); }
        void runImmediately(Runnable action, long delay) { action.run(); }
        void scrollPage(int sign) { scrollCalls++; direction=sign; scrolledWhileMenu |= menuShowing; }
        void settle() {
            List<Runnable> copy=new ArrayList<>(pending); pending.clear();
            for (Runnable action:copy) action.run();
        }
    }
    static final class Host {
        AlertDialog shown;
        boolean networkReady() { return true; }
        void hideVideo() { }
        void dialog(AlertDialog dialog) { shown=dialog; menuShowing=true; }
    }
    static final class Controller {
        final Object activity = new Object();
        final Host host = new Host();
        final ArrayList<RemoteWebView> children = new ArrayList<>();
        int addresses, closes;
        Controller(RemoteWebView page) { if(page!=null) children.add(page); }
        RemoteWebView current() { return children.isEmpty()?null:children.get(children.size()-1); }
        void address(RemoteWebView page) { addresses++; }
        void close(RemoteWebView page) { children.remove(page); closes++; page.attached=false; }
        void closeAll() { children.clear(); closes++; }
__ACTUAL_METHODS__
    }
    static Controller select(RemoteWebView page,int which) {
        menuShowing=false;
        Controller controller=new Controller(page); controller.tools();
        controller.host.shown.select(which);
        return controller;
    }
    static void direction(int which,int sign) {
        RemoteWebView page=new RemoteWebView(); page.windowFocus=false; select(page,which);
        check(!menuShowing,"explicit dismissal must finish before return");
        check(!page.requestedWhileMenu,"focus must follow explicit menu dismissal");
        check(!page.queuedWhileMenu,"explicit dismissal must precede queueing the paging action");
        check(page.focusCalls==0,"dismiss callback must not request focus before the window is restored");
        check(page.scrollCalls==0,"paging must defer until after native callback");
        check(page.pending.size()==1 && page.delays.get(0)==120L,"one bounded post only");
        page.windowFocus=true;page.settle();
        check(page.focusCalls==1 && !page.requestedWithoutWindow,"paging requests focus once only after window restoration");
        check(page.scrollCalls==1 && page.direction==sign,"exactly one requested direction");
        check(!page.scrolledWhileMenu,"paging cannot occur under menu");
        page.settle();check(page.scrollCalls==1,"no retries or duplicate paging");
    }
    static void stale(String kind) {
        RemoteWebView page=new RemoteWebView();Controller c=select(page,8);
        switch(kind) {
            case "current": c.children.add(new RemoteWebView()); break;
            case "removed": c.children.clear(); break;
            case "generation": page.generation++; break;
            case "attached": page.attached=false; break;
            case "shown": page.shown=false; break;
            case "windowFocus": page.windowFocus=false; break;
            case "focused": page.focused=false;page.focusGranted=false;break;
        }
        page.settle();check(page.scrollCalls==0,"stale guard: "+kind);
        check(page.focusCalls==("focused".equals(kind)?1:0),"stale target/window must not receive focus: "+kind);
        check(page.pending.isEmpty(),"stale paging must not retry: "+kind);
    }
    public static void main(String[] args) {
        direction(8,1);direction(9,-1);
        for(String kind:new String[]{"current","removed","generation","attached","shown","windowFocus","focused"}) stale(kind);
        RemoteWebView regained=new RemoteWebView();regained.focused=false;select(regained,8);regained.settle();
        check(regained.focusCalls==1 && regained.scrollCalls==1,"restored window may regain view focus before paging");
        for(int mode:new int[]{5,6,7}) {
            RemoteWebView page=new RemoteWebView();select(page,mode);
            check(page.modeChanges==1 && page.pending.isEmpty() && page.scrollCalls==0,"mode menu unchanged");
        }
        RemoteWebView address=new RemoteWebView();Controller ca=select(address,1);
        check(ca.addresses==1 && address.pending.isEmpty(),"address route unchanged");
        RemoteWebView close=new RemoteWebView();Controller cc=select(close,10);
        check(cc.closes==1 && cc.children.isEmpty() && close.pending.isEmpty(),"close route unchanged");
        RemoteWebView all=new RemoteWebView();Controller call=select(all,11);
        check(call.closes==1 && call.children.isEmpty() && all.pending.isEmpty(),"close all unchanged");
        Controller empty=new Controller(null);empty.tools();check(empty.host.shown==null,"no popup no menu");
        RemoteWebView removed=new RemoteWebView();Controller cr=new Controller(removed);cr.tools();
        cr.children.clear();cr.host.shown.select(8);
        check(removed.focusCalls==0 && removed.pending.isEmpty(),"removed callback cannot dispatch");
        System.out.println("{\"result\":\"PASS\",\"assertions\":"+assertions+"}");
    }
}
'''


def methods(source):
    start = source.index('    void tools() {')
    end = source.index('    private void address(RemoteWebView page) {', start)
    return source[start:end]


def main():
    snapshots = {SOURCE: SOURCE.read_bytes()}
    # Java source may be checked out with CRLF on Windows. Normalize only the
    # in-memory fixture; retain the original bytes for hash/unchanged checks.
    actual = methods(snapshots[SOURCE].decode('utf8').replace('\r\n', '\n'))
    # Preserve the known premature-focus failure as an explicit negative control.
    new_helper = '    private void scrollAfterTools(final RemoteWebView page, final int direction) {\n        final int generation = page.pageGeneration();\n        // Let the native menu dismiss and Chromium restore focus before paging.\n        page.postDelayed(() -> {\n            if (current() == page && page.pageGeneration() == generation\n                    && page.isAttachedToWindow() && page.isShown()\n                    && page.hasWindowFocus()) {\n                page.requestFocus();\n                if (page.isFocused()) page.scrollPage(direction);\n            }\n        }, 120L);\n    }\n'
    old_helper = '    private void scrollAfterTools(final RemoteWebView page, final int direction) {\n        final int generation = page.pageGeneration();\n        page.requestFocus();\n        // Let the native menu dismiss and Chromium restore focus before paging.\n        page.postDelayed(() -> {\n            if (current() == page && page.pageGeneration() == generation\n                    && page.isAttachedToWindow() && page.isShown()\n                    && page.hasWindowFocus() && page.isFocused())\n                page.scrollPage(direction);\n        }, 120L);\n    }\n'
    assert actual.count(new_helper) == 1, 'Unexpected helper; review regression controls'
    old = actual.replace(new_helper, old_helper, 1)
    mutations = [
        ('original_premature_request_focus', old),
        ('premature_request_focus_reintroduced', actual.replace('final int generation = page.pageGeneration();',
            'final int generation = page.pageGeneration(); page.requestFocus();',1)),
        ('missing_explicit_dismiss', actual.replace('                            d.dismiss();', '', 1)),
        ('missing_deferral', actual.replace('page.postDelayed(() -> {', 'page.runImmediately(() -> {', 1)),
        ('missing_current_guard', actual.replace('current() == page && ', '', 1)),
        ('missing_generation_guard', actual.replace('page.pageGeneration() == generation', 'true', 1)),
        ('missing_attached_guard', actual.replace('page.isAttachedToWindow()', 'true', 1)),
        ('missing_shown_guard', actual.replace('page.isShown()', 'true', 1)),
        ('missing_window_focus_guard', actual.replace('page.hasWindowFocus()', 'true', 1)),
        ('missing_view_focus_guard', actual.replace('page.isFocused()', 'true', 1)),
    ]
    OUTPUT.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='host-run-', dir=OUTPUT))
    java = work / 'PopupMenuHost.java'
    def run(fragment, label):
        java.write_text(HARNESS.replace('__ACTUAL_METHODS__', fragment), encoding='utf8')
        compiled = subprocess.run([str(JDK/'javac.exe'), '-encoding', 'UTF-8', '--release', '8', '-d', str(work), str(java)],
                                  capture_output=True, timeout=40)
        (work/(label+'-compile.stdout')).write_bytes(compiled.stdout)
        (work/(label+'-compile.stderr')).write_bytes(compiled.stderr)
        assert compiled.returncode == 0, compiled.stderr
        executed = subprocess.run([str(JDK/'java.exe'), '-cp', str(work), 'PopupMenuHost'],
                                  capture_output=True, timeout=20)
        (work/(label+'-run.stdout')).write_bytes(executed.stdout)
        (work/(label+'-run.stderr')).write_bytes(executed.stderr)
        return executed
    positive = run(actual, 'positive')
    assert positive.returncode == 0, positive.stderr
    result = json.loads(positive.stdout)
    negatives = []
    for name, fragment in mutations:
        assert fragment != actual
        negative = run(fragment, name)
        assert negative.returncode != 0 and b'java.lang.AssertionError:' in negative.stderr, (name, negative.stdout, negative.stderr)
        negatives.append({'mutation': name, 'result': 'REJECTED_BY_REGRESSION_ASSERTION',
                          'assertion': next(line.strip().decode('utf8', errors='replace') for line in negative.stderr.splitlines() if b'java.lang.AssertionError:' in line)})
    # Leave the compiled evidence at the positive actual candidate, not a mutant.
    final = run(actual, 'final-positive')
    assert final.returncode == 0 and json.loads(final.stdout) == result, final.stderr
    assert all(path.read_bytes() == data for path, data in snapshots.items())
    result.update(offline_only=True, actual_tools_and_helper_extracted=True,
                  source_path=SOURCE.relative_to(ROOT).as_posix(),
                  source_sha256=hashlib.sha256(snapshots[SOURCE]).hexdigest(),
                  negative_controls=negatives, device_commands=0, apk_built=False,
                  source_files_unchanged=True, work_directory=work.relative_to(ROOT).as_posix(),
                  scope='Actual Java callback/order/guards with doubles; Android focus/rendering is not claimed',
                  release_acceptance=False)
    report = work/'host-result.json'
    with report.open('x', encoding='utf8') as out:
        json.dump(result, out, indent=2); out.write('\n')
    assert json.loads(report.read_text('utf8')) == result
    print(json.dumps(dict(report=report.relative_to(ROOT).as_posix(), sha256=hashlib.sha256(report.read_bytes()).hexdigest(), **result)))


if __name__ == '__main__':
    main()
