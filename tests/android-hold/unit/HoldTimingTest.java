package com.lantern.tvbrowser.keyholdqa;

import java.util.ArrayList;
import java.util.List;

/** Local deterministic checks; no emulator, ADB or application process. */
public final class HoldTimingTest {
    private static List<HoldTiming.Sample> trace(boolean accelerate) {
        List<HoldTiming.Sample> samples=new ArrayList<>();double x=102;
        for(int t=0;t<=608;t+=16) {
            if(t>=224 && t<608)x+=accelerate ? 3+0.009*t : 5;
            samples.add(new HoldTiming.Sample(t,x,20,t<608));
        }
        return samples;
    }
    private static HoldTiming.Result analyze(List<HoldTiming.Sample> samples) {
        return HoldTiming.analyze(1000,1608,600,100,20,samples);
    }
    private static void check(boolean value,String message) {
        if(!value)throw new AssertionError(message);
    }
    public static void main(String[] args) {
        HoldTiming.Result good=analyze(trace(true));
        check(good.valid && good.lowPhasePrecise,"Valid dense trace was rejected");
        check(good.lateVelocity>good.earlyVelocity*1.08,"Acceleration not detected");
        HoldTiming.Result constant=analyze(trace(false));
        check(constant.valid,"Constant speed is a valid observation, not a timing error");
        check(!(constant.lateVelocity>constant.earlyVelocity*1.08),"Constant speed falsely accelerated");
        List<HoldTiming.Sample> late=new ArrayList<>();
        for(HoldTiming.Sample s:trace(true))if(s.elapsed>=336)late.add(s);
        check(!analyze(late).valid,"Old late-first-sample failure falsely passed");
        List<HoldTiming.Sample> stalled=new ArrayList<>();
        for(HoldTiming.Sample s:trace(true))if(s.elapsed<64 || s.elapsed>144)stalled.add(s);
        check(!analyze(stalled).valid,"UI starvation falsely passed");
        List<HoldTiming.Sample> noEarlyWindow=new ArrayList<>();
        for(HoldTiming.Sample s:trace(true))if(s.elapsed<224 || s.elapsed>272)noEarlyWindow.add(s);
        check(!analyze(noEarlyWindow).valid,"Missing early endpoint falsely passed");
        List<HoldTiming.Sample> movedEarly=trace(true);
        movedEarly.set(5,new HoldTiming.Sample(80,110,20,true));
        check(analyze(movedEarly).valid && !analyze(movedEarly).lowPhasePrecise,"Pre-threshold drift was not rejected as behavior failure");
        check(!HoldTiming.analyze(1000,1700,600,100,20,trace(true)).valid,"Late UP falsely passed");
        check(!HoldTiming.analyze(-1,-1,600,100,20,new ArrayList<HoldTiming.Sample>()).valid,"Missing DOWN/UP falsely passed");
        System.out.println("HoldTimingTest PASS: acceleration, plateau, late sample, starvation, missing endpoint, early drift, late release, missing events");
    }
}
