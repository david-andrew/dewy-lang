# D46. Compilation target names: the whole design in one program

Moved from [open_decisions.md](../../open_decisions.md) to keep it short; the questions are there.

```dewy
# main.dewy: a game for desktops, phones and the web
#   dewy run main.dewy                                 # this machine
#   dewy build main.dewy --target x86_64_v3-windows -o dist/dunes.exe
#   dewy build main.dewy --target aarch64-ios17 -o dist/Dunes.ipa
#   dewy build main.dewy -o dist/index.html            # .html picks wasm32
$supported_targets = ['linux' 'windows' 'aarch64-mac13' 'aarch64-ios16' 'android' 'web']
$build.mode = 'release'

import p"@lib/game/haptics.dewy" as haptics          # haptics.pulse: Pulse | unsupported off phones

if $target.os =? 'web' {
    import p"audio/web_audio.dewy" as audio
} else if $target.apple {
    import p"audio/core_audio.dewy" as audio
} else if $target.os =? 'windows' {
    import p"audio/wasapi.dewy" as audio
} else {
    import p"audio/linux_or_android.dewy" as audio   # Linux libraries load at run time
}

mix = (out:array<float32> a:array<float32> b:array<float32>):>void => {
    if 'avx2' in? $target.features { mix_avx2(out a b); return }   # x86_64_v3 builds and host_tuned
    loop i in [0..out.length) { out[i] = a[i] + b[i] }              # vectorized everywhere else
}

main = () => {
    let w = window('Dunes' 1280 720) or_throw
    if $target.os =? 'web' { show_click_to_start(w) }
    if $target.mobile { enable_touch_controls(w) }
    if $target.simulator { load_demo_save() }
    audio.open(48000) or_throw
}

on_crash = () => {
    if haptics.pulse isnt? unsupported { haptics.pulse(60ms) }     # folds: phones only
}
```
