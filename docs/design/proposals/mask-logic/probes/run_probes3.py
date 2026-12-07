import subprocess, os

probes = {
    "68_isnan_dot": "main = () => { xs = [1.0 (0.0 / 0.0) 3.0]; printl(is_nan.(xs)) }",
    "69_isfinite_dot": "main = () => { xs = [1.0 (0.0 / 0.0) (1.0 / 0.0)]; printl(is_finite.(xs)) }",
    "70_mask_1d_select": "main = () => { xs = [10 20 30 40]; m = xs .>? 15; printl(xs[m]) }",
    "71_mask_1d_assign": "main = () => { let xs = [10 20 30 40]; xs[xs .>? 15] = 0; printl(xs) }",
    "72_mask_1d_dot_assign": "main = () => { let xs = [10.0 20.0 30.0 40.0]; xs[xs .>? 15.0] .*= 2.0; printl(xs) }",
    "73_dot_cmp_chain": "main = () => { xs = [1 2 3 4]; printl(2 .<=? xs .<=? 3) }",
    "74_not_on_2d_packed": "main = () => { let m:array<bool length=[2 2] packed=uint64> = fill(false 2 2); printl(not m) }",
    "75_sum_bool_type": "main = () => { m = [true false true]; let n:int = sum(m); printl(n) }",
    "76_count_bool_type": "main = () => { m = [true false true]; let n:int = m.count(true); printl(n) }",
    "77_packed_count_nd": "main = () => { let m:array<bool length=[2 2] packed=uint64> = fill(true 2 2); printl(m.count(true)) }",
    "78_where_name": "main = () => { a = [true false]; printl(where(a)) }",
    "79_nonzero_name": "main = () => { a = [true false]; printl(nonzero(a)) }",
    "80_argwhere_name": "main = () => { a = [true false]; printl(argwhere(a)) }",
    "81_dot_and_ident": "R:type = [anderson:int64 order:int64 notify:int64]\nmain = () => { r = R[1 2 3]; printl(r.anderson r.order r.notify) }",
    "82_01_mul_2d": "main = () => { let a:array<0|1 length=[2 2]> = [1 0; 1 1]; let b:array<0|1 length=[2 2]> = [1 1; 0 1]; printl(a .* b) }",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:220]}")
