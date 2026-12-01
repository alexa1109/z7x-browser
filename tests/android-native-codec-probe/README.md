# Disposable native MediaCodec control

This independent QA application uses framework MediaCodec/MediaExtractor, not
WebView or production code. It explicitly requests `OMX.MS.AVC.Decoder`
(`--codec vendor`) or `OMX.google.h264.decoder` (`--codec google`); unavailable
names are failures, never silently replaced with another decoder. The temporary
signing key and APK remain under `build/private/native-codec-probe/`.

Each lane has its own MediaExtractor, codec, Surface, SurfaceTexture, EGL ES2
context and 320×180 pbuffer. A dedicated GL HandlerThread receives frame
callbacks and also calls `updateTexImage()` every 16 ms. Consumption is measured
from distinct advancing SurfaceTexture timestamps, separately from codec output.
The shared EGL display is reference counted; only the last GL consumer closes it.
There is no unconsumed Surface or fake simultaneous-playback success.

The same hash-checked synthetic H.264 MP4 is downloaded once from an owned
loopback HTTP endpoint into this QA package's cache. Every lane independently
opens it. Decoding is paced to presentation timestamps, and input timestamps
advance monotonically across eight-second fixture loops. The ladder retains the
first lane while adding lanes 2–3 and then lane 4. Each phase samples for three
seconds after bounded startup observation. Every lane must advance input,
output (at least five frames and 0.5 seconds) and consumed texture frames
(at least three and 0.5 seconds). All lanes are released before a fresh single
decoder is created. Release errors and incomplete thread shutdown cannot pass.

Use `--media PATH --no-loop` with a long synthetic fixture to test the first
four-decoder window without crossing a loop boundary. The default remains the
original short looping fixture. MP4 size is bounded to 32 MiB and its dimensions
must remain 320×180 AVC. Every snapshot records duration, extractor seek count,
input/output EOS, the current codec operation, independent GL errors and numeric
GL heartbeat/callback/poll counters. A no-loop phase cannot pass after any seek
or input/output EOS. A stalled or failed GL consumer cannot pass. A long media
file does not imply that its entire duration was observed.

Build offline with `python -B scripts/build-native-codec-probe-qa.py`;
`Z7X_JAVA_HOME` selects the JDK, defaulting to `.toolchain/jdk`. Install the
resulting QA APK explicitly, then run:

```powershell
python -B scripts/native-codec-smoke.py --serial 192.0.2.1:5555 --allow-physical --codec vendor --output-prefix native-vendor-r1
python -B scripts/native-codec-smoke.py --serial 192.0.2.1:5555 --allow-physical --codec google --output-prefix native-google-r1
python -B scripts/native-codec-smoke.py --serial 192.0.2.1:5555 --allow-physical --codec vendor --media build/qa/long-fixture.mp4 --no-loop --output-prefix native-vendor-long-r2
```

The driver taps the owned native start button once, serves only the synthetic
fixture, saves allowlisted JSON, force-stops only the QA package, and removes its
reverse mapping and UI dump. It does not install, uninstall, reboot, alter
settings, or operate on production packages/files. Uninstall the temporary QA
package separately after retaining the reports. `--self-test` performs in-memory
validation with real I/O forbidden.

CodecException numeric codes and transient/recoverable flags are retained.
Diagnostic strings are classified into fixed enums; raw messages, paths, URLs,
subscriptions and system logs are never included. The host independently
recomputes phase pass conditions instead of trusting the app's `passed` flag.
The app queries the framework's regular non-encoder AVC codec inventory. Known
vendor/Google names are reduced to fixed kinds; other names are represented
only by SHA-256. If the explicitly selected codec is absent, the driver reports
`UNSUPPORTED` and exits 2. That outcome is neither a codec playback PASS nor a
device failure. Inventory disagreement or an advertised codec's create failure
remains a failure; there is no fallback to a different decoder.

An APK build or self-test is not a device result. Compare both codec modes with
the WebView control under an explicitly recorded device/media precondition; a
native vendor failure alone does not prove a fixed decoder limit. This probe
verifies decoded/output/consumed progress, not the pixels' visual correctness,
DRM, audio, high bitrate, unrelated formats or long-duration stability.
Earlier short-loop results lack the newer independent GL diagnostics and seek
counters. Preserve those reports as originally written; do not infer a clean
precondition, exclude loop effects, or attribute a shared stop solely to codec
hardware from those reports. Native tests include both the codec and EGL /
SurfaceTexture stack. A clean single-stream sentinel is required before using
a later run as an independent concurrency comparison.
