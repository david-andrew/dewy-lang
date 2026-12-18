"""Literal remainder modes in facts_numeric, facts_capture and facts_slice_prep."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,bad,mode,before', [
    ('n', '-1', 'trunc', True),
    ('b', '11', 'trunc', True),
    ('b', '-11', 'euclid', True),
    ('r', '-1', 'trunc', False),
    ('r', '10', 'euclid', False),
])
def test_stale_digit(compiler, tmp_path, subject, bad, mode, before, write):
    source = f'''digit = (arg:int):>uint8 => {{
    let n = arg
    if n <? 0 return 0
    let b = 10
    {"# write" if before else ""}
    if b =? 0 return 0
    let r = mod(n b kind='{mode}')
    {"" if before else "# write"}
    b"0123456789"[r]
}}
main = () => printl(digit(10))
'''
    rejected(compiler, tmp_path, mutation(source, subject, 'int', bad, write), 'in bounds')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,bad', [('d', '1'), ('r', '100')])
def test_stale_magnitude(compiler, tmp_path, subject, bad, write):
    src = '''test = (arg:int n:int):>void => {
    let d = arg
    if d =? 0 return
    let r = mod(n d kind='trunc')
    # write
    let size = abs(d)
    let mag = abs(r)
    $assert mag <? size
}
main = () => test(-10 -9)
'''
    rejected(compiler, tmp_path, mutation(src, subject, 'int', bad, write), 'assertion')


@pytest.mark.parametrize('expr', [
    "mod(-1 10 kind='trunc')", "mod(1 -10 kind='floor')",
    "mod(-1 11 kind='euclid')", "mod(10 -11 kind='trunc')",
    "mod(-1 -(10^30) kind='euclid')", "mod(-1 10 kind=k)",
])
def test_bad_index(compiler, tmp_path, expr):
    rejected(compiler, tmp_path, f'''main = () => {{
    let k = 'trunc'
    printl(b"0123456789"[{expr}])
}}
''', 'in bounds')


def test_minimum_divisor(compiler, tmp_path):
    rejected(compiler, tmp_path, '''bad = (n:int64<(not=? 0)>):>int64 => {
    printl(mod(7 n kind='euclid'))
    int64(abs(n))
}
main = () => printl(bad(int64.min))
''', 'fits in int64')


def test_shadow(compiler, tmp_path):
    rejected(compiler, tmp_path, '''mod = (a:int b:int kind:string):>int => a+b
main = () => printl(b"0123456789"[mod(1 10 kind="euclid")])
''', 'in bounds')


@pytest.mark.parametrize('write', WRITES)
def test_changed_table(compiler, tmp_path, write):
    src = """lookup = (arg:array<int> n:int):>int => {
    let xs = arg
    if xs.length =? 0 return 0
    let r = mod(n xs.length kind='euclid')
    # write
    xs[r]
}
main = () => printl(lookup([2 3] -1))
"""
    rejected(compiler, tmp_path, mutation(src, 'xs', 'array<int>', '[]', write), 'in bounds')
