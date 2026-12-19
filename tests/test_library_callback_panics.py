"""A library call that may panic only through the program's own callbacks (a type's `hash`
or `__as__` that the library calls back) adds no run-time check of its own: the callback's
check is listed where the program writes it. A full scan of the library body
(panic_inventory.dewy panic_lib_via_program) finds no `panic` or assertion of its own, and
the obligations listing skips the call (directive_ops.dewy). A library call
with its own check keeps its line."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HASH = '''$runtime_checks
Box:type=[value:int64]
__eq__=(a:Box b:Box):>bool=>a.value=?b.value
hash=(box:Box):>uint64=>box.value as uint64
main=()=>{
let xs=[Box[20] Box[22]]
printl([Box[20] Box[22]].hash =? xs.hash)
}
'''

FORMAT = '''$runtime_checks
Name:type=[text:array<int64>]
__as__=(n:Name):>string=>"{n.text[0]}"
main=()=>{
let n=Name[[7]]
printl("{n}")
}
'''

OWN = '''$runtime_checks
main=()=>{
let m=reshape([["a"] ["b"] ["c"] ["d"] ["e"] ["f"]] 2 3)
let e=m[0 0] e.push("!") m[0 0]=e
printl(flatten(m))
}
'''


def obligations(compiler, tmp_path, text):
    path = tmp_path / 'main.dewy'
    path.write_text(text)
    result = subprocess.run([compiler, 'check', '--obligations', path], capture_output=True,
                            text=True, cwd=tmp_path, timeout=patience(60))
    assert result.returncode == 0, result.stderr
    return result.stdout + result.stderr


def test_hash_callback_lists_only_its_own_check(compiler, tmp_path):
    out = obligations(compiler, tmp_path, HASH)
    assert 'main.dewy:4:25: runtime check: `box.value` fits in uint64' in out, out
    assert 'may panic' not in out, out


def test_format_callback_lists_only_its_own_check(compiler, tmp_path):
    out = obligations(compiler, tmp_path, FORMAT)
    assert 'main.dewy:3:28: runtime check: index is in bounds: `n.text[0]`' in out, out
    assert 'may panic' not in out, out


def test_library_check_of_its_own_stays(compiler, tmp_path):
    out = obligations(compiler, tmp_path, OWN)
    assert 'main.dewy:4:26: may panic: calling `[]=`' in out, out
