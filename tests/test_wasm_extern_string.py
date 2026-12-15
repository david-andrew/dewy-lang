"""Wasm32 $extern functions with string parameters pass NUL-terminated char* bytes.

Exercises compiler/lower_group.dewy and compiler/lower_helpers.dewy so direct
calls, function references, and partial applications to wasm32 $extern imports
convert string arguments through __c_str just like native $extern and $export.
"""
import re
import shutil
import subprocess

import pytest

from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


PROGRAM = """$runtime_checks

$extern
host_cstr = (s:string):>int32

$extern
host_pair = (a:string n:int32 b:string):>int32

main = () => $unsafe {
    let piece = "he"
    let dyn = "{piece}llo"
    let r1 = host_cstr("abcde")
    let r2 = host_cstr("")
    let r3 = host_cstr(dyn)
    let r4 = host_pair("foo" 7 "barbaz")
    let fn_ref = @host_cstr
    let r5 = fn_ref("indirect")
    let part = @host_pair("pre" 3)
    let r6 = part("post")
    printl"{r1} {r2} {r3} {r4} {r5} {r6}"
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
function readCstr(ptr) {
  const u8 = new Uint8Array(mem.buffer);
  let end = ptr;
  while (u8[end] !== 0 && end - ptr < 256) end++;
  return dec.decode(u8.slice(ptr, end));
}
const seen = [];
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
    host_cstr: (p) => {
      const s = readCstr(p);
      seen.push(s);
      return s.length;
    },
    host_pair: (a, n, b) => {
      const sa = readCstr(a);
      const sb = readCstr(b);
      seen.push(sa + ":" + n + ":" + sb);
      return sa.length * 100 + n * 10 + sb.length;
    },
  },
};
const inst = new WebAssembly.Instance(mod, imports);
mem = inst.exports.memory;
inst.exports.__start();
process.stdout.write(seen.join(",") + "\n" + out);
"""


@pytest.mark.parametrize("release", [False, True], ids=["default", "release"])
def test_wasm_extern_string_passes_cstr(tmp_path, release):
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    src = tmp_path / "wasm_ext_str.dewy"
    out_html = tmp_path / "wasm_ext_str.html"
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
    assert ran.stdout == "abcde,,hello,foo:7:barbaz,indirect,pre:3:post\n5 0 5 376 8 334\n"
