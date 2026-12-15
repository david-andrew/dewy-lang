"""Wasm32 $extern imports normalize narrow and signed i32 return values.

Exercises compiler/wasm_emit.dewy, compiler/wasm_module.dewy, and
compiler/wasm_output.dewy: imported functions returning int32, int16, int8,
uint16, uint8, uint32, or bool must sign-extend or mask their wasm i32 result
instead of unconditionally zero-extending to i64.
"""
import re
import shutil
import subprocess

import pytest

from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


PROGRAM = """$runtime_checks

$extern
ret_i32 = ():>int32

$extern
ret_i16 = ():>int16

$extern
ret_i8 = ():>int8

$extern
ret_u32 = ():>uint32

$extern
ret_u16 = ():>uint16

$extern
ret_u8 = ():>uint8

$extern
ret_bool = (x:int32):>bool

main = () => $unsafe {
    let a = ret_i32()
    let b = ret_i16()
    let c = ret_i8()
    let d = ret_u32()
    let e = ret_u16()
    let f = ret_u8()
    let b0 = ret_bool(0)
    let b1 = ret_bool(1)
    printl"{a} {b} {c} {d} {e} {f} {b0} {b1}"
}
"""

NODE_RUNNER = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const m = html.match(/DEWY_WASM\s*=\s*"([^"]+)"/);
if (!m) { throw new Error("missing DEWY_WASM"); }
const mod = new WebAssembly.Module(Buffer.from(m[1], "base64"));
let mem = null;
let out = "";
const dec = new TextDecoder();
const imports = {
  env: {
    __wasm_busy: () => 0,
    __wasm_write: (fd, p, n) => {
      out += dec.decode(new Uint8Array(mem.buffer, Number(p), Number(n)));
      return Number(n);
    },
    __wasm_exit: (c) => { throw new Error("exit " + c); },
    __wasm_grow: () => 0,
    __wasm_env: () => 0,
    ret_i32: () => -42,
    ret_i16: () => 0x1fffb,   // low 16 bits = -5
    ret_i8: () => 0x1fb,      // low 8 bits = -5
    ret_u32: () => 0xffffffff,
    ret_u16: () => 0x10007,   // low 16 bits = 7
    ret_u8: () => 0x109,      // low 8 bits = 9
    ret_bool: (x) => x === 0 ? 0x100 : 0x101,
  },
};
const inst = new WebAssembly.Instance(mod, imports);
mem = inst.exports.memory;
inst.exports.__start();
process.stdout.write(out);
"""


@pytest.mark.parametrize("release", [False, True], ids=["default", "release"])
def test_wasm_extern_narrow_and_signed_returns(tmp_path, release):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    src = tmp_path / "wasm_ext.dewy"
    out_html = tmp_path / "wasm_ext.html"
    src.write_text(PROGRAM)
    cmd = [compiler_path(), "build", "--target", "wasm32", str(src), "-o", str(out_html)]
    if release:
        cmd.append("--release")
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    assert re.search(r'DEWY_WASM\s*=\s*"', out_html.read_text())
    ran = subprocess.run([node, "-e", NODE_RUNNER, str(out_html)],
                         capture_output=True, text=True, timeout=patience(30))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout == "-42 -5 -5 4294967295 7 9 false true\n"
