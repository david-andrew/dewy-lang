"""Release lowering may prove an array pointer non-null without proving it nonempty."""
import re
import subprocess

import pytest

from tests.support import compiler
from tests.waiting import patience


# The recursive cases keep the two helpers out of line for IR inspection.
PROGRAM = """$runtime_checks
W:type=int64<overflow='wrap'>
let xs:array<W>=[]
append=(x:W):>ptr<W>=>$unsafe {
    if x <? 0 {return append(0)}
    xs.push(x)
    return xs.ptr
}
writable=(change:bool):>W=>$unsafe {
    if change and xs.length =? 0 {return writable(false)}
    let p=xs.ptr
    if p =? (uint64(0) as ptr<W>) {return -55}
    if change and xs.length >? 0 {p[0]=88}
    return 7
}
main=(args:array<string>)=>$unsafe {
    let n=W(int(args[1]) ?? 0)
    printl((xs.ptr as uint64) >? 24)
    printl(writable(false))
    let p=append(n)
    printl(p[0])
    let before=xs
    printl(writable(true))
    printl(before[0])
    printl(xs[0])
    xs.push(n)
    xs=[]
    if n <? 0 {xs.push(n)}
    printl((xs.ptr as uint64) >? 24)
    printl(xs.length)
}
"""


def build(compiler, tmp_path, release=True):
    source = tmp_path / 'array_ptr.dewy'
    source.write_text(PROGRAM)
    binary = tmp_path / 'array_ptr'
    built = subprocess.run([compiler, 'build', source, '--ir', '-o', binary,
                            *(['--release'] if release else [])],
                           capture_output=True, text=True, timeout=patience(90))
    assert built.returncode == 0, built.stderr
    return binary, re.split(r'(?m)^fn ', built.stdout)


def test_global_push_proves_header_nonnull(compiler, tmp_path):
    _, bodies = build(compiler, tmp_path)
    append = next(body for body in bodies if body.startswith('f_append_'))
    assert ' = daddr ' not in append  # No static empty object after push.


def test_writable_ptr_proves_only_data_nonnull(compiler, tmp_path):
    _, bodies = build(compiler, tmp_path)
    writable = next(body for body in bodies if body.startswith('f_writable_'))
    assert ' = daddr ' in writable
    # Only the recursive and normal returns survive the null check.
    assert len(re.findall(r'(?m)^ +ret ', writable)) == 2, writable


@pytest.mark.parametrize('release', [False, True])
def test_empty_global_ptr_and_detached_write(compiler, tmp_path, release):
    binary, _ = build(compiler, tmp_path, release)
    ran = subprocess.run([binary, '33'], capture_output=True, text=True, timeout=patience(10))
    assert ran.returncode == 0, ran.stderr
    # Observe the actual pointer on entry and after reassignment and a join.
    # An empty header plus the data offset alone would give address 24.
    assert ran.stdout.splitlines() == ['true', '7', '33', '7', '33', '88', 'true', '0']
