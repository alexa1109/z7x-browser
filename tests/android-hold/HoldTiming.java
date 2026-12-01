package com.lantern.tvbrowser.keyholdqa;

import java.util.ArrayList;
import java.util.List;

/** Pure-Java timing analysis; no UI waiting or Android dependencies. */
final class HoldTiming {
    static final class Sample {
        final long elapsed;
        final double x, y;
        final boolean held;
        Sample(long elapsed,double x,double y,boolean held) {
            this.elapsed=elapsed;this.x=x;this.y=y;this.held=held;
        }
    }
    static final class Result {
        boolean valid, lowPhasePrecise;
        int lowCount;
        long maxGap;
        double earlyVelocity, lateVelocity;
        final List<String> issues=new ArrayList<>();
        final List<Long> earlyWindow=new ArrayList<>(), lateWindow=new ArrayList<>();
    }
    static Result analyze(long started,long released,int hold,double beforeX,double beforeY,List<Sample> samples) {
        Result r=new Result();
        if(started<0)r.issues.add("Actual UI DOWN was not observed");
        if(released<0)r.issues.add("UI release was not observed");
        long last=0,lastHeld=-1;
        r.lowPhasePrecise=true;
        for(Sample s:samples) {
            long gap=s.elapsed-last;
            if(gap<0)r.issues.add("Samples are not monotonic");
            r.maxGap=Math.max(r.maxGap,gap);last=s.elapsed;
            if(s.held) {
                lastHeld=s.elapsed;
                // Stay 20 ms clear of the 220 ms continuous-motion threshold.
                if(s.elapsed<=200) {
                    r.lowCount++;
                    if(Math.abs(s.x-beforeX-2)>0.05 || Math.abs(s.y-beforeY)>0.05)r.lowPhasePrecise=false;
                }
            }
        }
        if(samples.isEmpty() || samples.get(0).elapsed>40)r.issues.add("First UI sample missed the first 40 ms");
        if(r.maxGap>50)r.issues.add("UI sample gap exceeded 50 ms");
        if(r.lowCount<6)r.issues.add("Fewer than six pre-220 ms observations");
        Sample lowA=nearest(samples,40),lowB=nearest(samples,180);
        if(lowA==null || lowB==null || lowB.elapsed-lowA.elapsed<100)r.issues.add("Missing a 100 ms low-speed window before 220 ms");
        if(lastHeld<hold-40 || released<0 || released-started<hold-20 || released-started>hold+60)
            r.issues.add("Observed hold/release timing differs from requested duration");
        r.earlyVelocity=window(samples,250,350,r.earlyWindow,r.issues,"early");
        r.lateVelocity=window(samples,hold-150,hold-50,r.lateWindow,r.issues,"late");
        r.valid=r.issues.isEmpty();
        return r;
    }
    private static Sample nearest(List<Sample> samples,long target) {
        Sample best=null;long distance=21;
        for(Sample s:samples)if(s.held && Math.abs(s.elapsed-target)<distance) {
            best=s;distance=Math.abs(s.elapsed-target);
        }
        return best;
    }
    private static double window(List<Sample> samples,long begin,long end,List<Long> selected,List<String> issues,String name) {
        Sample a=nearest(samples,begin),b=nearest(samples,end);
        if(a==null || b==null || b.elapsed-a.elapsed<80 || b.elapsed-a.elapsed>140) {
            issues.add("Missing bounded "+name+" speed window (endpoints must be within 20 ms)");return 0;
        }
        selected.add(a.elapsed);selected.add(b.elapsed);
        return (b.x-a.x)/(b.elapsed-a.elapsed);
    }
}
