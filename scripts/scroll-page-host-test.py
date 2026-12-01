#!/usr/bin/env python3
"""Run the actual scrollPage method with host scheduler/WebView doubles.

No Android, ADB or network access. --json also exports actual emitted programs
for navigation-browser-test.py to execute against real local Chromium DOMs.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
JDK = ROOT / '.toolchain/jdk/bin'
JSON_JAR = ROOT / '.toolchain/libraries/json-test.jar'
SOURCE = ROOT / 'app/src/main/java/com/lantern/tvbrowser/RemoteWebView.java'
HARNESS = r'''
import org.json.JSONObject;
import org.json.JSONArray;
import java.util.ArrayList;
import java.util.List;
import java.util.function.Consumer;

public final class ScrollPageHostHarness {
    static int assertions;
    static void check(boolean condition, String message) {
        assertions++; if (!condition) throw new AssertionError(message);
    }
    static class Base {
        int nativeY, nativeX=17, nativeStep, nativeCalls, targetY, targetX, supplements, supplemented;
        boolean nativeAccepted;
        public void scrollBy(int x, int y) { nativeY += y; supplemented += y; supplements++; }
        public void scrollTo(int x, int y) {
            nativeCalls++; targetX=x; targetY=y;
            nativeY = nativeAccepted ? y : nativeY + Integer.signum(y-nativeY)*nativeStep;
        }
    }
    static class Evaluation {
        final String script; final Consumer<String> callback;
        Evaluation(String script, Consumer<String> callback) { this.script=script; this.callback=callback; }
    }
    static class RemoteWebView extends Base {
        int pageGeneration=1, pageScrollRequest, height=720, extent=720, range=3562, notifications, stopInputCalls;
        boolean attached=true;
        final List<Evaluation> evaluations=new ArrayList<Evaluation>();
        final List<Runnable> tasks=new ArrayList<Runnable>();
        void ensureCursor() { }
        int getHeight() { return height; }
        int getScrollY() { return nativeY; }
        int getScrollX() { return nativeX; }
        int computeVerticalScrollExtent() { return extent; }
        int computeVerticalScrollRange() { return range; }
        void stopInput() { stopInputCalls++; }
        boolean isAttachedToWindow() { return attached; }
        // Partial/rejected immediate writes retain the original fallback cases.
        // Invoking the provider animation producer is always a regression here.
        boolean pageDown(boolean all) { throw new AssertionError("provider animated paging forbidden"); }
        boolean pageUp(boolean all) { throw new AssertionError("provider animated paging forbidden"); }
        void notifyActivity(boolean active) { notifications++; }
        void evaluateJavascript(String script, Consumer<String> callback) { evaluations.add(new Evaluation(script, callback)); }
        void postDelayed(Runnable task, long delay) { tasks.add(task); }
        void runTask() { check(!tasks.isEmpty(), "expected one bounded delayed task"); tasks.remove(0).run(); }
        void reply(String value) { check(!evaluations.isEmpty(), "expected pending renderer callback"); evaluations.remove(0).callback.accept(value); }
__ACTUAL_SCROLL_PAGE__
    }
    static String metrics(double y, double viewport, double maximum) {
        return new JSONObject().put("y",y).put("viewport",viewport).put("maximum",maximum).toString();
    }
    static String position(double y) { return new JSONObject().put("y",y).toString(); }
    static void acceptedImmediate(double before, int sign) {
        RemoteWebView view=new RemoteWebView(); view.nativeAccepted=true; view.nativeY=(int)before;
        view.scrollPage(sign);
        check(view.nativeCalls==0, "accepted native still waits for CSS baseline");
        view.reply(metrics(before,621,2842));
        check(view.nativeCalls==1 && view.tasks.isEmpty() && view.evaluations.isEmpty(),
                "accepted immediate native must not queue competing DOM correction");
        check(view.targetY==(int)before+sign*696 && view.targetX==17,
                "accepted immediate page preserves x and moves one bounded step");
        // Keep the original varied readback offsets: a later provider/layout
        // observation must not introduce another application scroll owner.
        for(int delta:new int[]{0,1,29,147,477,597}) {
            view.nativeY=(int)before+sign*delta;
            check(view.tasks.isEmpty() && view.evaluations.isEmpty() && view.supplements==0,
                    "accepted immediate page has no second scroll owner at "+delta);
        }
        check(view.nativeCalls==1, "accepted page never calls native twice");
    }
    static void immediateBounds() {
        int[][] cases={
            {720,3562,0,1,696}, {720,3562,1000,-1,304},
            {720,3562,2800,1,2842}, {720,3562,20,-1,0},
            {48,100,0,1,24}, {49,100,0,1,25},
            {0,100,50,1,50}, {-10,100,50,-1,50},
            {720,100,0,1,0}, {1,100,50,1,50}, {2,100,50,-1,49},
            {Integer.MAX_VALUE,Integer.MAX_VALUE,0,1,0},
            {621,Integer.MAX_VALUE,Integer.MAX_VALUE-626,1,Integer.MAX_VALUE-621}
        };
        for(int[] c:cases) {
            RemoteWebView view=new RemoteWebView(); view.extent=c[0]; view.range=c[1];
            view.nativeY=c[2]; view.nativeAccepted=true; view.scrollPage(c[3]); view.reply("null");
            check(view.nativeCalls==1 && view.nativeY==c[4], "range-bounded immediate target");
            long extent=Math.max(0,c[0]), maximum=Math.max(0L,(long)c[1]-extent);
            check(view.targetY>=0 && view.targetY<=maximum, "native target stays inside both range limits");
            check(Math.abs((long)view.targetY-c[2])<=extent, "native step never exceeds viewport extent");
            check((view.targetY-(long)c[2])*c[3]>=0, "native step retains requested direction");
            check(view.targetX==17 && view.tasks.isEmpty() && view.supplements==0,
                    "one native attempt preserves x without blind fallback");
        }
    }
    static void reversePartial() {
        RemoteWebView view=new RemoteWebView(); view.nativeY=1000; view.nativeStep=174;
        view.scrollPage(-1); view.reply(metrics(1000,621,2842)); view.runTask();
        view.reply(position(850)); view.runTask(); view.reply(position(850));
        check(view.supplements==1 && view.supplemented==-344,
                "reverse partial native movement receives only missing physical distance");
    }
    static RemoteWebView begin(double y, int sign, int nativeStep) {
        // Every existing fallback case explicitly models an incomplete write;
        // offsets remain independently variable to cover compositor disagreement.
        RemoteWebView view=new RemoteWebView(); view.nativeStep=nativeStep; view.scrollPage(sign);
        check(view.nativeCalls==0, "CSS baseline must precede native paging");
        view.reply(metrics(y,621,2842));
        check(view.nativeCalls==1 && view.tasks.size()==1, "exactly one native page and one coordinated observer");
        view.runTask();
        check(view.evaluations.size()==1, "one fixed-target correction evaluation");
        return view;
    }
    static void correctSuccess(double before, double after, int sign, int nativeStep) {
        RemoteWebView view=begin(before,sign,nativeStep);
        view.reply(position(after));
        check(view.tasks.isEmpty() && view.supplements==0, "successful signed movement must not add another page");
    }
    static void verifyGuards() {
        // Each stage checks callback guards independently: baseline, first
        // timer, correction reply, settle timer and final renderer reply.
        for(int stage=0;stage<5;stage++) for(int kind=0;kind<4;kind++) {
            RemoteWebView view=new RemoteWebView(); view.scrollPage(1);
            if(stage>=1) view.reply(metrics(0,621,2842));
            if(stage>=2) view.runTask();
            if(stage>=3) view.reply(position(0));
            if(stage>=4) view.runTask();
            int nativeBefore=view.nativeCalls;
            if(kind==0)view.pageGeneration++;
            if(kind==1)view.pageScrollRequest++;
            if(kind==2)view.attached=false;
            if(kind==3) { view.prepareForNavigation(); check(view.stopInputCalls==1, "navigation intent stops held input"); }
            if(stage==0)view.reply(metrics(0,621,2842));
            if(stage==1 || stage==3)view.runTask();
            if(stage==2 || stage==4)view.reply(position(0));
            check(view.nativeCalls==nativeBefore && view.supplements==0
                    && view.evaluations.isEmpty() && view.tasks.isEmpty(), "stale generation/request/detach/navigation-intent stage "+stage);
        }
        RemoteWebView view=new RemoteWebView(); view.scrollPage(1); view.scrollPage(-1);
        view.reply(metrics(0,621,2842));
        check(view.nativeCalls==0, "new opposite request invalidates queued old baseline");
        view.reply(metrics(597,621,2842));
        check(view.nativeCalls==1, "latest explicit request still executes");
    }
    static JSONObject program(String name,double before,double current,int sign,double expected) {
        RemoteWebView view=new RemoteWebView(); view.scrollPage(sign);
        String baseline=view.evaluations.get(0).script;
        view.reply(metrics(before,621,2842)); view.runTask();
        String correction=view.evaluations.get(0).script;
        return new JSONObject().put("name",name).put("before",before).put("current",current)
                .put("expected",expected).put("baseline",baseline).put("correction",correction);
    }
    public static void main(String[] args) {
        acceptedImmediate(0,1);
        acceptedImmediate(500,1);
        acceptedImmediate(1000,-1);
        immediateBounds();
        reversePartial();
        correctSuccess(0,597,1,597);
        correctSuccess(597,0,-1,597);
        correctSuccess(0,447.12,1,0); // DOM moved even if native offset did not.
        RemoteWebView partial=begin(0,1,174);
        partial.reply(position(150)); partial.runTask(); partial.reply(position(150));
        check(partial.supplements==1 && partial.supplemented==344, "partial native movement receives only missing physical distance");
        RemoteWebView stationary=begin(500,1,0);
        stationary.reply(position(500)); stationary.runTask(); stationary.reply(position(500));
        check(stationary.supplements==1 && stationary.supplemented==518, "nonzero absolute y is not movement evidence");
        RemoteWebView nativeOnly=begin(0,1,597);
        nativeOnly.reply(position(0)); nativeOnly.runTask(); nativeOnly.reply(position(0));
        check(nativeOnly.supplements==0, "compositor-only successful native page must not double-scroll");
        RemoteWebView later=begin(0,1,0);
        later.reply(position(0)); later.runTask(); later.reply(position(597));
        check(later.supplements==0, "deferred DOM success suppresses native supplement");
        RemoteWebView wrong=begin(500,1,0);
        wrong.reply(position(450)); wrong.runTask(); wrong.reply(position(450));
        check(wrong.supplements==1 && wrong.supplemented==518, "wrong-direction movement is not success or a second full page");
        RemoteWebView boundary=begin(2800,1,0);
        boundary.reply(position(2800)); boundary.runTask(); boundary.reply(position(2800));
        check(boundary.supplemented==49, "bottom boundary clamps the missing page distance");
        for(int sign:new int[]{-1,1}) {
            RemoteWebView edge=new RemoteWebView(); edge.scrollPage(sign);
            edge.reply(metrics(sign<0?0:2842,621,2842));
            check(edge.nativeCalls==1 && edge.tasks.isEmpty(), "destination boundary never triggers fallback");
        }
        for(String invalid:new String[]{"null","not-json","\"{\\\"y\\\":0}\"","{}",metrics(0,0,2842)}) {
            RemoteWebView view=new RemoteWebView(); view.scrollPage(1); view.reply(invalid);
            check(view.nativeCalls==1 && view.tasks.isEmpty(), "invalid CSS baseline retains one native attempt without blind fallback");
        }
        RemoteWebView badReply=begin(0,1,0);
        badReply.reply("null"); badReply.runTask(); badReply.reply("null");
        check(badReply.supplements==0 && badReply.tasks.isEmpty(), "invalid settled result is bounded and cannot justify extra native scroll");
        RemoteWebView zero=new RemoteWebView(); zero.scrollPage(0);
        check(zero.evaluations.isEmpty() && zero.nativeCalls==0, "zero direction causes no scrolling");
        verifyGuards();
        JSONArray programs=new JSONArray();
        programs.put(program("down partial",0,150,1,447.12));
        programs.put(program("down stationary nonzero",500,500,1,947.12));
        programs.put(program("up reaches zero",597,0,-1,0));
        programs.put(program("normal native down",0,597,1,597));
        programs.put(program("up partial",1000,850,-1,552.88));
        programs.put(program("wrong direction",500,450,1,947.12));
        programs.put(program("bottom clamp",2800,2810,1,2842));
        programs.put(program("top clamp",20,15,-1,0));
        System.out.println(new JSONObject().put("result","PASS").put("assertions",assertions)
                .put("accepted_native_immediate",true).put("false_fallback_retained",true).put("programs",programs));
    }
}
'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    source = SOURCE.read_text(encoding='utf-8')
    start = source.index('    public void scrollPage(int direction) {')
    end = source.index('    /** Force the outer document', start)
    method = source[start:end].rstrip()
    assert method.count('public void ') == 1, 'Extraction escaped intended production method'
    prepare = next(line for line in source.splitlines()
                   if line.strip().startswith('public void prepareForNavigation() {'))
    actual = method + chr(10) + prepare
    work = ROOT / 'build/qa'
    work.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='scroll-page-host-', dir=work) as directory:
        java = Path(directory) / 'ScrollPageHostHarness.java'
        classpath = str(directory) + ';' + str(JSON_JAR)
        compile_command = [str(JDK / 'javac.exe'), '-encoding', 'UTF-8', '--release', '8',
                           '-cp', str(JSON_JAR), '-d', directory, str(java)]
        run_command = [str(JDK / 'java.exe'), '-cp', classpath, 'ScrollPageHostHarness']
        def run_variant(body):
            java.write_text(HARNESS.replace('__ACTUAL_SCROLL_PAGE__', body), encoding='utf-8')
            compiled = subprocess.run(compile_command, cwd=ROOT, capture_output=True, text=True,
                                      encoding='utf-8', errors='replace', timeout=60)
            if compiled.returncode:
                raise RuntimeError(compiled.stderr or compiled.stdout)
            return subprocess.run(run_command, cwd=ROOT, capture_output=True, text=True,
                                  encoding='utf-8', errors='replace', timeout=60)
        passed = run_variant(actual)
        if passed.returncode:
            raise RuntimeError(passed.stderr or passed.stdout)
        result = json.loads(passed.stdout)
        assert len(result['programs']) == 8, 'Original DOM export scenarios were removed'
        guard = '                if (nativeAccepted) return;'
        writer = 'RemoteWebView.super.scrollTo(getScrollX(), nativeTarget);'
        target_start = actual.index('                final int nativeTarget =')
        target_end = actual.index(';', target_start) + 1
        target = actual[target_start:target_end]
        variants = [
            ('native_owner', actual.replace(guard, '', 1),
             'accepted immediate native must not queue competing DOM correction'),
            ('navigation_epoch', actual.replace('++pageScrollRequest; stopInput();', 'stopInput();', 1),
             'stale generation/request/detach/navigation-intent stage'),
            ('animated_down', actual.replace(writer, 'pageDown(false);', 1),
             'provider animated paging forbidden'),
            ('animated_up', actual.replace(writer, 'pageUp(false);', 1),
             'provider animated paging forbidden'),
            ('native_range', actual.replace(target,
             '                final int nativeTarget = (int) ((long) nativeBefore + sign * nativeStep);', 1),
             'range-bounded immediate target'),
        ]
        for name, mutant, expected in variants:
            assert mutant != actual, 'Negative control was a no-op: ' + name
            rejected = run_variant(mutant)
            assert rejected.returncode != 0 and expected in rejected.stderr, (name, rejected.stderr)
        result.update(native_owner_negative_control='PASS',
                      navigation_epoch_negative_control='PASS',
                      animated_provider_negative_controls=2,
                      native_range_negative_control='PASS',
                      negative_controls=len(variants), original_dom_program_count=8,
                      source_file=str(SOURCE.relative_to(ROOT)),
                      source_sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                      actual_prepareForNavigation_extracted=True,
                      device_commands_executed=0, network_requests=0,
                      android_behavior_verified=False)
        if args.json:
            print(json.dumps(result))
        else:
            print('PASS: ' + str(result['assertions']) + ' actual-method host assertions; '
                  + str(len(variants)) + ' negative controls; no Android rendering claim')


if __name__ == '__main__':
    main()
