import subprocess, os

probes = {
    "24b_01_scalar_logic": "main = () => { let a:0|1 = 1; let b:0|1 = 0; printl((a and b) (a or b) (a xor b) (not a)) }",
    "24c_01_scalar_sym": "main = () => { let a:0|1 = 1; let b:0|1 = 0; printl((a & b) (a | b) (~a)) }",
    "26b_nand_nor_xnor_scalar": "main = () => { printl((true nand false) (false nor false) (true xnor true)) }",
    "38_not_and_cmp_prec": "main = () => { a = [1 2 3]; printl(not a .=? 2) }",
    "39_tilde_cmp_prec": "main = () => { a = [1 2 3]; printl(~a .=? 2) }",
    "40_not_packed_nd": "main = () => { let m:array<bool length=[2 2] packed=uint64> = [true false; false true]; printl(not m) }",
    "41_plain_plus_arr": "main = () => { a = [1 2]; b = [3 4]; printl(a + b) }",
    "42_plain_plus_nd": "main = () => { a:array<int64 length=[2 2]> = [1 2; 3 4]; b:array<int64 length=[2 2]> = [5 6; 7 8]; printl(a + b) }",
    "43_bool_xor_scalar": "main = () => { printl((true xor false) (true xor true) (false xor false)) }",
    "44_int_and_or_xor": "main = () => { printl((3 and 5) (3 or 5) (3 xor 5) (not 3)) }",
    "45_set_and_or_xor": "main = () => { a = set[1 2]; b = set[2 3]; printl((a and b) (a or b) (a xor b) (a & b) (a | b)) }",
    "46_dict_or": "main = () => { a = ['x'->1]; b = ['y'->2]; printl((a or b) (a | b)) }",
    "47_01_count_any_all": "main = () => { let a:array<0|1> = [0 1 1 0]; printl(a.count(1) sum(a)) }",
    "48_01_any": "main = () => { let a:array<0|1> = [0 1 1 0]; printl(any(a)) }",
    "49_bool_arr_dot_eq": "main = () => { a = [true false]; b = [true true]; printl((a .=? b) (a .not=? b)) }",
    "50_bool_arr_lt": "main = () => { a = [true false]; b = [true true]; printl(a .<? b) }",
    "51_dot_shl": "main = () => { a = [1 2]; printl(a .<< 1) }",
    "52_dot_call_builtin": "main = () => { a = [1 2 3]; printl(not.(a .=? 2)) }",
    "53_bool_mul_num": "main = () => { a = [10 20 30]; m = [true false true]; printl(a .* m) }",
    "54_bool_mul_num_rev": "main = () => { a = [10 20 30]; m = [true false true]; printl(m .* a) }",
    "55_bool_and_eq": "main = () => { let a = true; a and= false; let b = false; b or= true; let c = true; c xor= true; printl(a b c) }",
    "56_member_or_not": "R:type = [not:int64]\nmain = () => { r = R[1]; printl(r.not) }",
    "57_dot_space_member": "R:type = [x:int64]\nmain = () => { r = R[1]; printl(r .x) }",
    "58_not_dot_eq_nested": "main = () => { a = [1 2 3]; m = not (a .=? 2); printl(m) }",
    "59_bool_scalar_xor_caret": "main = () => { printl(true ^ false) }",
    "60_packed_01_not": "main = () => { let a:array<0|1 packed=uint64> = [0 1 0]; printl(not a) }",
    "61_bool_nd_any_all": "main = () => { m:array<bool length=[2 2]> = [true false; true true]; printl(any(m) all(m) m.any m.all) }",
    "62_bool_count_pred": "main = () => { a = [1 2 3 4]; printl(a.count((>? 2))) }",
    "63_find_pred": "main = () => { a = [10 20 30]; printl(a.find((>? 15))) }",
    "64_find_index": "main = () => { a = [10 20 30]; printl(a.find_index((>? 15))) }",
    "65_count_free_pred": "main = () => { a = [1 2 3 4]; printl(count(a (>? 2))) }",
    "66_count_free_val": "main = () => { a = [true false true]; printl(count(a true)) }",
    "67_nand_nor_xnor_int": "main = () => { printl((3 nand 5) (3 nor 5) (3 xnor 5)) }",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:220]}")
