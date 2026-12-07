import subprocess, os

probes = {
    "83_newline_dot_minus": "main = () => {\n    a = [1 2]\n    b = [3 4]\n    c = a\n        .- b\n    printl(c)\n}",
    "84_newline_prefix_dot_minus": "main = () => {\n    a = [1 2]\n    .-a\n}",
    "85_newline_prefix_dot_minus_let": "main = () => {\n    a = [1 2]\n    b = .-a\n    printl(b)\n}",
    "86_dot_not_space_eq": "main = () => { a = [1 2]; printl(a .not =? 2) }",
    "87_not_space_eq": "main = () => { a = 1; printl(a not =? 2) }",
    "88_plain_minus_nd": "main = () => {\n    $runtime_checks\n    a:array<int64 length=[2 2]> = [5 6; 7 8]\n    b:array<int64 length=[2 2]> = [1 2; 3 4]\n    printl(a - b)\n}",
    "89_plain_plus_1d_annot": "main = () => {\n    a:array<int64 length=2> = [1 2]\n    b:array<int64 length=2> = [3 4]\n    printl(a + b)\n}",
    "90_plain_not_bool_chain": "main = () => {\n    a = [1 2 3 4]\n    m = not a .=? 2\n    printl(m)\n}",
    "91_plain_not_bool_fn": "f = (m:array<bool>) => not m\nmain = () => printl(f([true false]))",
    "92_plain_not_scalar_and_arr": "main = () => {\n    m = [true false]\n    printl(not m)\n    printl(~m)\n}",
    "93_plain_plus_nd_proven": "main = () => {\n    a:array<int64 length=[2 2]> = [1 2; 3 4]\n    b:array<int64 length=[2 2]> = [5 6; 7 8]\n    printl(a .+ b)\n}",
    "94_plain_mul_nd": "main = () => {\n    $runtime_checks\n    a:array<float64 length=[2 2]> = [1.0 2.0; 3.0 4.0]\n    b:array<float64 length=[2 2]> = [5.0 6.0; 7.0 8.0]\n    printl(a * b)\n}",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:220]}")
