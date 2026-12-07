import subprocess, os

probes = {
    "95_neg_1d": "main = () => { a = [1 2 3]; printl(-a) }",
    "96_neg_2d": "main = () => { a:array<int64 length=[2 2]> = [1 2; 3 4]; printl(-a) }",
    "97_plus_2d_exact": "main = () => { $runtime_checks; a:array<int64 length=[2 2]> = [1 2; 3 4]; b:array<int64 length=[2 2]> = [5 6; 7 8]; printl(a + b) }",
    "98_plus_2d_scalar": "main = () => { $runtime_checks; a:array<int64 length=[2 2]> = [1 2; 3 4]; printl(a + 1) }",
    "99_mul_2d_scalar": "main = () => { $runtime_checks; a:array<float64 length=[2 2]> = [1.0 2.0; 3.0 4.0]; printl(a * 2.0) }",
    "100_plus_1d_f64": "main = () => { a:array<float64> = [1.0 2.0]; b:array<float64> = [3.0 4.0]; printl(a + b) }",
    "101_minus_1d_f64": "main = () => { a:array<float64> = [1.0 2.0]; b:array<float64> = [3.0 4.0]; printl(a - b) }",
    "102_not_01_scalar_type": "main = () => { let x:0|1 = 1; let y = not x; printl(y) }",
    "103_bool_and_01": "main = () => { let x:bool = true; let y:0|1 = 1; printl(x and y) }",
    "104_dot_and_on_scalar": "main = () => { printl(1 .+ 2) }",
    "105_dot_eq_on_scalar": "main = () => { printl(1 .=? 2) }",
    "106_dot_neg_on_scalar": "main = () => { printl(.-5) }",
    "107_cmp_and_bool_arr": "main = () => { a = [1 2 3]; printl(a .>=? 2) }",
    "108_packed_not_1d_var": "main = () => { let a:array<bool packed=uint64> = fill(false 10); let b = not a; printl(b.count(true)) }",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:220]}")
