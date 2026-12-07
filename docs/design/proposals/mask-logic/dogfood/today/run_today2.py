import subprocess, os

progs = {
    "04_aoc_today": """
main = () => {
    lines = [
        "######"
        "#@..$#"
        "#.##D#"
        "#.$..#"
        "######"
    ]
    let h = lines.length
    let w = lines[0].length
    let flat:array<string> = []
    loop l in lines loop c in l flat.push(c)
    $runtime_assert flat.length =? h * w
    grid = reshape(flat h w)
    walls    = grid .=? "#"
    floors   = grid .=? "."
    player   = grid .=? "@"
    treasure = grid .=? "$"
    dragons  = grid .=? "D"
    known = (((((1 .* walls) .+ (1 .* floors)) .+ (1 .* player)) .+ (1 .* treasure)) .+ (1 .* dragons)) .>? 0
    if not all(known) return error"unexpected tile in map"
    walkable = ((1 .* (not walls)) .* (not dragons)) .>? 0
    treasures = [loop r in [0..h) loop c in [0..w) if treasure[r c] [r c]]
    drags = [loop r in [0..h) loop c in [0..w) if dragons[r c] [r c]]
    printl"walkable={walkable.count(true)} treasures={treasures} dragons={drags}"
}
""",
    "08_broadcast_today": """
main = () => {
    row_ok = [true false true true]
    col_ok = [true true false]
    cell_ok = ((1 .* row_ok[.. new]) .* col_ok[new ..]) .>? 0
    enabled = true
    active = ((1 .* enabled) .* cell_ok) .>? 0
    pinned = [false false true]
    selected = ((1 .* active) .+ (1 .* pinned[new ..])) .>? 0
    printl"active={active.count(true)} selected={selected.count(true)}"
}
""",
    "11_peaks_today": """
main = () => {
    $runtime_checks
    xs = [1.0 3.0 2.0 5.0 7.0 4.0 4.0 6.0 2.0 1.0]
    min_height = 2.5
    mid = xs[1..end - 1]
    peaks = (((1 .* (mid .>? xs[0..end - 2])) .* (mid .>? xs[2..end])) .* (mid .>=? min_height)) .>? 0
    peak_idx = [loop i in 0.. and ok in peaks if ok i + 1]
    printl"n_peaks={peaks.count(true)} at={peak_idx} heights={xs[peak_idx]}"
}
""",
    "12_bbox_today": """
main = () => {
    $runtime_checks
    img:array<float64 length=[4 5]> = [
        0.0 0.0 0.0 0.0 0.0
        0.0 0.2 0.8 0.9 0.0
        0.0 0.7 0.1 0.6 0.0
        0.0 0.0 0.0 0.0 0.0
    ]
    occluded:array<bool length=[4 5]> = [
        false false false false false
        false false true  false false
        false false false false false
        false false false false false
    ]
    fg = ((1 .* (img .>=? 0.5)) .* (not occluded)) .>? 0
    let [h w] = fg.length
    coords = [loop r in [0..h) loop c in [0..w) if fg[r c] [r c]]
    r_min = min([loop p in coords p[0]])
    r_max = max([loop p in coords p[0]])
    c_min = min([loop p in coords p[1]])
    c_max = max([loop p in coords p[1]])
    printl"fg={fg.count(true)} bbox=[{r_min}..{r_max}]x[{c_min}..{c_max}] coords={coords}"
}
""",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/dogfood/today")
for name, code in progs.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code.lstrip())
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:240]}")
