import subprocess, os

progs = {
    "01_threshold_today": """
main = () => {
    let img:array<float64 length=[4 4]> = [
        10.0  20.0  30.0  40.0
        50.0  60.0  70.0  80.0
        90.0 100.0 110.0 120.0
       130.0 140.0 150.0 160.0
    ]
    lo = 45.0
    hi = 125.0
    in_band = ((1 .* (img .>=? lo)) .* (img .<=? hi)) .>? 0
    n = in_band.count(true)
    clipped = img .* in_band
    band_mean = sum(clipped) / float64(n)
    printl"kept={n} mean={band_mean}"
}
""",
    "02_life_today": """
step = (alive:array<bool length=[h w]>):>array<bool length=[h w]> => {
    let out:array<bool length=[h w]> = fill(false h w)
    if h <? 3 or w <? 3 return out
    g = 1 .* alive
    n = g[[0..h - 2) [0..w - 2)]
        .+ g[[0..h - 2) [1..w - 1)]
        .+ g[[0..h - 2) [2..w)]
        .+ g[[1..h - 1) [0..w - 2)]
        .+ g[[1..h - 1) [2..w)]
        .+ g[[2..h) [0..w - 2)]
        .+ g[[2..h) [1..w - 1)]
        .+ g[[2..h) [2..w)]
    cur = alive[[1..h - 1) [1..w - 1)]
    born = (1 .* (not cur)) .* (n .=? 3)
    survive = (1 .* cur) .* (((1 .* (n .=? 2)) .+ (1 .* (n .=? 3))) .>? 0)
    out[[1..h - 1) [1..w - 1)] = (born .+ survive) .>? 0
    out
}
main = () => {
    let g:array<bool length=[5 5]> = fill(false 5 5)
    g[2 [1..4)] = true
    g1 = step(g)
    g2 = step(g1)
    printl"period2={g2 =? g} alive={g1.count(true)}"
}
""",
    "03_sieve_today": """
sieve = (limit:int64<(>=? 2)>):>array<int64> => {
    $runtime_checks
    let is_prime:array<bool packed=uint64> = fill(true limit + 1)
    is_prime[0] = false
    is_prime[1] = false
    let p:int64 = 2
    loop p * p <=? limit {
        if is_prime[p] {
            is_prime[p * p, p * p + p..] = false
        }
        p += 1
    }
    [loop i in 0.. and ok in is_prime if ok i]
}
main = () => {
    primes = sieve(50)
    printl"count={primes.length} primes={primes}"
}
""",
    "05_cleaning_today": """
main = () => {
    xs = [21.5 float64.nan 22.1 -999.0 float64.inf 23.0 21.8 500.0]
    lo = -40.0
    hi = 125.0
    valid = [loop x in xs not is_nan(x) and is_finite(x) and x >=? lo and x <=? hi]
    clean = xs[valid]
    bad_idx = [loop i in 0.. and ok in valid if not ok i]
    printl"valid={valid.count(true)} bad={(not valid).count(true)} bad_at={bad_idx} mean={mean(clean)}"
}
""",
    "06_kmeans_today": """
kmeans_step = (pts:array<float64 length=[n 2]> centroids:array<float64 length=[k 2]>):>array<float64 length=[k 2]> => {
    $runtime_checks
    let labels:array<int64> = fill(0 n)
    loop i in [0..n) {
        dx = centroids[[..] 0] .- pts[i 0]
        dy = centroids[[..] 1] .- pts[i 1]
        labels[i] = argmin(dx .* dx .+ dy .* dy)
    }
    let next = centroids
    loop c in [0..k) {
        in_c = labels .=? c
        if any(in_c) {
            idx = [loop i in 0.. and ok in in_c if ok i]
            next[c 0] = mean(pts[idx 0])
            next[c 1] = mean(pts[idx 1])
        }
    }
    next
}
main = () => {
    pts:array<float64 length=[4 2]> = [0.0 0.0; 1.0 0.0; 10.0 10.0; 11.0 10.0]
    c0:array<float64 length=[2 2]>  = [0.5 0.5; 9.5 9.5]
    c1 = kmeans_step(pts c0)
    printl(c1)
}
""",
    "07_histogram_today": """
main = () => {
    xs = [-1.0 0.2 1.5 2.1 2.9 3.0 4.5 9.9 10.0 12.0]
    edges = [0.0 2.5 5.0 7.5 10.0]
    lo = edges[0..end - 1]
    hi = edges[1..end]
    counts = [loop b in [0..lo.length) ((1 .* (xs .>=? lo[b])) .* (xs .<? hi[b])).count(1)]
    out_of_range = ((1 .* (xs .<? edges[0])) .+ (1 .* (xs .>=? edges[end]))) .>? 0
    printl"counts={counts} out_of_range={out_of_range.count(true)}"
}
""",
    "09_flags_today": """
const ACTIVE:uint32 = 1
const READ:uint32   = 2
const WRITE:uint32  = 4
const DIRTY:uint32  = 8
main = () => {
    let flags:array<uint32> = [3 7 11 0 1 15]
    is_active   = [loop f in flags (f & ACTIVE) not=? 0]
    read_only   = [loop f in flags (f & (READ | WRITE)) =? READ]
    target_mask = [loop a in is_active and b in read_only a and b]
    cleaned     = [loop f in flags f & ~DIRTY]
    toggled     = [loop f in flags f xor WRITE]
    printl"active={is_active.count(true)} read_only={read_only.count(true)} target={[loop i in 0.. and m in target_mask if m i]}"
    printl"cleaned={cleaned} toggled={toggled}"
}
""",
    "10_bitset_today": """
main = () => {
    let a:array<bool packed=uint64> = [true false true true false false true false]
    let b:array<bool packed=uint64> = [true true false true false true false false]
    common  = [loop x in a and y in b x and y]
    either  = [loop x in a and y in b x or y]
    only_a  = [loop x in a and y in b x and not y]
    diff    = [loop x in a and y in b x xor y]
    hamming = diff.count(true)
    printl"common={common.count(true)} either={either.count(true)} only_a={only_a.count(true)} hamming={hamming}"
}
""",
    "11_peaks_today": """
main = () => {
    xs = [1.0 3.0 2.0 5.0 7.0 4.0 4.0 6.0 2.0 1.0]
    min_height = 2.5
    mid = xs[1..end - 1]
    peaks = (((1 .* (mid .>? xs[0..end - 2])) .* (mid .>? xs[2..end])) .* (mid .>=? min_height)) .>? 0
    peak_idx = [loop i in 0.. and ok in peaks if ok i + 1]
    $runtime_checks
    printl"n_peaks={peaks.count(true)} at={peak_idx} heights={xs[peak_idx]}"
}
""",
    "12_bbox_today": """
main = () => {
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
    $runtime_checks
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
