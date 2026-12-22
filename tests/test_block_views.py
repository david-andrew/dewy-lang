"""Default builds bind a dead alias as a view in any block, not only in a loop, as release does.

compiler/x64_baseline.dewy bl_view_decl (x86-64 default builds) and compiler/lower_group.dewy
view_decl (default builds lowered through the IR, such as ARM64) now look at the `let`s of every
block, a function body included: `let th = g` (or `sc.top`) read before a write to the global
holds it without a count, so a function called many times no longer copies the whole array on
each call. While the alias lives a write anywhere, here or in a called function, keeps the
counted share: the write copies and the alias keeps its old contents. An alias returned or
stored takes its own count where it lands.
"""
import os
import shutil
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = '''$runtime_checks
Scope:type = [top:array<int> = []]
let sc:Scope = Scope()
let g:array<int> = []
let names:array<string> = []
let kept:array<array<int>> = []
bump = (k:int):>void => {g[k] += 1000}
sum_then_bump = (a:array<int> k:int):>int => {
    let before = a[k]
    g[k] += 1000
    before + a[k]
}
'''

MAIN = '''main = () => {
    loop i in [0..16384) {sc.top.push(i); g.push(i)}
    names.push('abc')
    let total = 0
    loop i in [0..40) {total += f(i)}
    printl(total)
}
'''

# name: (function f, output, array copies when no alias is live across a write)
CASES = {
    'dead_global': ('''f = (k:int):>int => {
    let th = g
    let prev = th[k]
    g[k] = prev + 1
    prev
}''', '780', 0),
    'dead_field': ('''f = (k:int):>int => {
    let th = sc.top
    let prev = th[k]
    sc.top[k] = prev + 1
    prev
}''', '780', 0),
    'dead_in_if': ('''f = (k:int):>int => {
    let r = 0
    if k >? 2 {
        let th = g
        r = th[k]
        g[k] = r + 1
    }
    r
}''', '777', 0),
    'read_after_write': ('''f = (k:int):>int => {
    let th = g
    g[k] = th[k] + 5
    th[k] - g[k]
}''', '-200', 40),
    'call_writes': ('''f = (k:int):>int => {
    let th = g
    let a = th[k]
    bump(k)
    th[k] - a
}''', '0', 40),
    'passed_to_writer': ('''f = (k:int):>int => {
    let th = g
    sum_then_bump(th k) - 2 * k
}''', '0', 40),
    'returned': ('''get = ():>array<int> => {
    let th = g
    th
}
f = (k:int):>int => {
    let r = get()
    g[k] += 7
    r[k] - k
}''', '0', 40),
    'returned_from_if': ('''get = (k:int):>array<int> => {
    let th = g
    if k >? 3 {
        return th
    }
    let n = th.length
    g[k] = n
    []
}
f = (k:int):>int => {
    let r = get(k)
    g[k] += 100
    if r.length >? 0 {return r[k] - k}
    0
}''', '0', 36),
    'stored': ('''f = (k:int):>int => {
    let th = g
    kept.push(th)
    g[k] += 9
    let r = kept[kept.length - 1][k] - k
    kept.pop();
    r
}''', '0', 40),
    'string_element': ('''f = (k:int):>int => {
    let s = names[0]
    let n = s.length
    names[0] = "{names[0]}x"
    n - s.length + k
}''', '780', 0),
}


def build_run(compiler, tmp_path, name, args, runner=()):
    text = HEAD + CASES[name][0] + '\n' + MAIN
    source = tmp_path / f'{name}.dewy'
    source.write_text(text)
    binary = tmp_path / name
    built = subprocess.run([compiler, 'build', source, '-o', binary, *args],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([*runner, binary], env={**os.environ, 'DEWY_COPIES': '2'},
                         capture_output=True, text=True, timeout=patience(60))
    assert ran.returncode == 0, ran.stderr
    return ran.stdout.strip(), ran.stderr.count('copied an array')


@pytest.mark.parametrize('name', sorted(CASES))
@pytest.mark.parametrize('mode', ['default', 'release'])
def test_alias_of_a_global_in_any_block(compiler, tmp_path, name, mode):
    args = ['--release'] if mode == 'release' else []
    _, out, copies = CASES[name]
    assert build_run(compiler, tmp_path, name, args) == (out, copies)


@pytest.mark.parametrize('name', ['dead_global', 'dead_field', 'read_after_write', 'call_writes', 'returned'])
def test_alias_of_a_global_lowered_through_the_ir(compiler, tmp_path, name):
    qemu = shutil.which('qemu-aarch64') or shutil.which('qemu-aarch64-static')
    if qemu is None:
        pytest.skip('QEMU is needed to run an ARM64 build')
    _, out, copies = CASES[name]
    assert build_run(compiler, tmp_path, name, ['--target', 'aarch64-linux'], [qemu]) == (out, copies)
