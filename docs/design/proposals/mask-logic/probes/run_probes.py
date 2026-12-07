import subprocess, tempfile, os

probes = {
    "01_not_bool_1d": "main = () => { m = [true false true]; printl(not m) }",
    "02_tilde_bool_1d": "main = () => { m = [true false true]; printl(~m) }",
    "03_not_bool_2d": "main = () => { m:array<bool length=[2 2]> = [true false; false true]; printl(not m) }",
    "04_not_01_1d": "main = () => { let m:array<0|1> = [0 1 0]; printl(not m) }",
    "05_not_packed_1d": "main = () => { let m:array<bool packed=uint64> = [true false true]; printl(not m) }",
    "06_and_bool_1d": "main = () => { a = [true false]; b = [true true]; printl(a and b) }",
    "07_or_bool_1d": "main = () => { a = [true false]; b = [false true]; printl(a or b) }",
    "08_xor_bool_1d": "main = () => { a = [true false]; b = [true true]; printl(a xor b) }",
    "09_amp_bool_1d": "main = () => { a = [true false]; b = [true true]; printl(a & b) }",
    "10_pipe_bool_1d": "main = () => { a = [true false]; b = [false true]; printl(a | b) }",
    "11_dot_and": "main = () => { a = [true false]; b = [true true]; printl(a .and b) }",
    "12_dot_amp": "main = () => { a = [true false]; b = [true true]; printl(a .& b) }",
    "13_dot_not": "main = () => { a = [true false]; printl(.not a) }",
    "14_dot_tilde": "main = () => { a = [true false]; printl(.~a) }",
    "15_bool_mul_bool": "main = () => { a = [true false]; b = [true true]; printl(a .* b) }",
    "16_int_and_arr": "main = () => { a = [1 2]; b = [3 4]; printl(a and b) }",
    "17_int_amp_arr": "main = () => { a = [1 2]; b = [3 4]; printl(a & b) }",
    "18_arr_truthy_if": "main = () => { a = [true false]; if a { printl(1) } }",
    "19_count_bool": "main = () => { a = [true false true]; printl(a.count(true)); printl(count(a)) }",
    "20_sum_bool_1d": "main = () => { a = [true false true]; printl(sum(a)) }",
    "21_sum_bool_2d": "main = () => { m:array<bool length=[2 2]> = [true false; true true]; printl(sum(m)); printl(m.count(true)) }",
    "22_any_all_bool": "main = () => { a = [true false true]; printl(any(a) all(a) a.any a.all) }",
    "23_01_ops": "main = () => { let a:array<0|1> = [0 1 1 0]; let b:array<0|1> = [1 1 0 0]; printl(a .* b) }",
    "24_01_scalar_logic": "main = () => { let a:0|1 = 1; let b:0|1 = 0; printl(a and b, a or b, a xor b, not a) }",
    "25_char_scalar_logic": "main = () => { let a:'#'|'.' = '#'; let b:'#'|'.' = '.'; printl(a and b) }",
    "26_nand_nor_xnor_scalar": "main = () => { printl(true nand false, false nor false, true xnor true) }",
    "27_dot_not_cmp": "main = () => { a = [1 2 3]; printl(a .not=? 2) }",
    "28_not_dot_cmp": "main = () => { a = [1 2 3]; printl(not a .=? 2) }",
    "29_member_and": "R:type = [and:int64]\nmain = () => { r = R[1]; printl(r.and) }",
    "30_nd_mask_index": "main = () => { m:array<int64 length=[2 2]> = [1 2; 3 4]; printl(m[m .>? 2]) }",
    "31_sum_bool_axis": "main = () => { m:array<bool length=[2 2]> = [true false; true true]; printl(sum(m axis=0)) }",
    "32_count_packed": "main = () => { let m:array<bool packed=uint64> = [true false true]; printl(m.count(true)) }",
    "33_dot_call_not": "main = () => { m = [true false]; f = (b:bool) => not b; printl(f.(m)) }",
    "34_cmp_amp_habit": "main = () => { x = 1; y = 2; printl(x =? 1 & y =? 2) }",
    "35_int_dot_bit": "main = () => { a = [3 5]; b = [1 6]; printl(a .& b) }",
    "36_bool_assign": "main = () => { let a = [true false]; a .&= [true true]; printl(a) }",
    "37_find_array": "main = () => { a = [10 20 30]; printl(a.index_of(20)) }",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:200]}")
