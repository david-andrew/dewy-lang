import subprocess, os

probes = {
    "109_not_int_arr": "main = () => { a = [1 2 3]; printl(not a) }",
    "110_tilde_int_arr": "main = () => { a = [1 2 3]; printl(~a) }",
    "111_01_and_type": "main = () => { let a:0|1 = 1; let b:0|1 = 0; let c:0|1 = a and b; printl(c) }",
    "112_01_xor_type": "main = () => { let a:0|1 = 1; let b:0|1 = 1; let c:0|1 = a xor b; printl(c) }",
    "113_01_or_type": "main = () => { let a:0|1 = 1; let b:0|1 = 0; let c:0|1 = a or b; printl(c) }",
    "114_01_eq_bool": "main = () => { let a:array<0|1> = [0 1 1 0]; printl(a .=? 1) }",
    "115_char_grid_eq": "main = () => { let a:array<'#'|'.'> = ['#' '.' '#' '.']; printl(a .=? '#') }",
    "116_bool_to_01": "main = () => { m = [true false true]; let a:array<0|1> = [loop b in m if b 1 else 0]; printl(a) }",
    "117_uint8_bit_scalar": "main = () => { let a:uint8 = 0xF0; let b:uint8 = 0x0F; printl((a and b) (a or b) (a xor b) (~a)) }",
}

out_dir = os.path.expanduser("~/dev/tmp/aoc/mask-logic/probes")
for name, code in probes.items():
    p = os.path.join(out_dir, name + ".dewy")
    with open(p, "w") as f:
        f.write(code + "\n")
    r = subprocess.run(["./tools/dewy", p], capture_output=True, text=True, env={**os.environ, "DEWY_NO_AUDIO": "1"})
    out = (r.stdout + r.stderr).strip().replace("\n", " | ")
    print(f"{name}: rc={r.returncode} -> {out[:220]}")
