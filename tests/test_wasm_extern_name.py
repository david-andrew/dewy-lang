"""Wasm32 $extern(name='...') imports use the custom symbol name.

Exercises compiler/wasm_output.dewy so `$extern(name='...')` sets the wasm
import name from `fns[inst].csym` rather than the Dewy declaration name.
"""
import re
import shutil
import subprocess

import pytest

from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


PROGRAM = """$runtime_checks

$extern(name='host_add_renamed')
local_add = (a:int32 b:int32):>int32

$extern(name='host_cstr_renamed')
local_cstr = (s:string):>int32

main = () => $unsafe {
    printl"{local_add(19 23)} {local_cstr("dewy")}"
}
"""

NODE_RUNNER = r"""
const fs = require("fs");
const html = fs.readFileSync(process.argv[1], "utf8");
const m = html.match(/DEWY_WASM\s*=\s*"([^"]+)"/);
if (!m) { throw new Error("missing DEWY_WASM"); }
const mod = new WebAssembly.Module(Buffer.from(m[1], "base64"));
const impNames = WebAssembly.Module.imports(mod).map((i) => i.name);
if (!impNames.includes("host_add_renamed") || !impNames.includes("host_cstr_renamed")) {
  throw new Error("missing custom import names: " + impNames.join(","));
}
if (impNames.includes("local_add") || impNames.includes("local_cstr")) {
  throw new Error("unexpected Dewy names in imports: " + impNames.join(","));
}
let mem = null;
let out = "";
const dec = new TextDecoder();
const inst = new WebAssembly.Instance(mod, {
  env: {
    __wasm_busy: () => 0,
    __wasm_write: (fd, p, n) => {
      out += dec.decode(new Uint8Array(mem.buffer, Number(p), Number(n)));
      return Number(n);
    },
    __wasm_exit: (c) => { throw new Error("exit " + c); },
    __wasm_grow: () => 0,
    __wasm_env: () => 0,
    host_add_renamed: (a, b) => a + b,
    host_cstr_renamed: (p) => {
      const u8 = new Uint8Array(mem.buffer);
      let end = p;
      while (u8[end] !== 0 && end - p < 64) end++;
      return dec.decode(u8.slice(p, end)) === "dewy" ? 4 : -1;
    },
  },
});
mem = inst.exports.memory;
inst.exports.__start();
process.stdout.write(out);
"""


@pytest.mark.parametrize("release", [False, True], ids=["default", "release"])
def test_wasm_extern_custom_import_name(tmp_path, release):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    src = tmp_path / "wasm_ext_name.dewy"
    out_html = tmp_path / "wasm_ext_name.html"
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
    assert ran.stdout == "42 4\n"
