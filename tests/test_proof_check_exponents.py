"""proof_check, lower_group and math_ops check, in the proof-check build, the last proofs the
strict policy demands that a normal build leaves to a panic: an integer or rational power's
nonnegative exponent, a mathematical `int` shift's nonnegative count, `xs.swap(i j)`'s indexes
and a contiguous slice assignment's bounds and length (facts_arrays fact_array_call 4, 30, 31).
Each becomes a failed proof naming its site; a normal build keeps the plain panic."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROVEN = '''power = (b:int k:int):>int => if k >=? 0 { b ^ k } else { 0 }
fraction = (b:rational k:int64):>rational => if k >=? 0 or b not=? 0 { b ^ k } else { b }
left = (x:int k:int):>int => if k >=? 0 { x << k } else { 0 }
right = (x:int k:int64):>int => {
    let y = x
    if k >=? 0 { y >>= k }
    y
}
trade = (@xs:array<int64> i:int64):>void => { if i >=? 0 and i <? xs.length { xs.swap(0 i) } }
put = (@xs:array<int64> ys:array<int64>):>void => { if xs.length >=? 2 and ys.length =? 2 { xs[0..2) = ys } }
main = () => {
    printl(power(3 4))
    printl(fraction(rational(1 2) -2))
    printl(left(3 4))
    printl(right(300 2))
    let a:array<int64> = [1 2 3]
    trade(@a 2)
    put(@a [7 8])
    printl(a)
}
'''
KINDS = {'nonnegative exponent': (1, 2), 'nonnegative shift count': (3, 6), 'index bounds': (9,),
         'slice assignment': (10,)}


def build(compiler, source, tmp_path, name, *, checked, monkeypatch):  # noqa: F811
    monkeypatch.setenv('DEWY_SOFTWARE', '1')
    program = tmp_path / f'{name}.dewy'
    program.write_text(source)
    binary = tmp_path / f'{name}-{checked}'
    report = tmp_path / f'{name}-{checked}.sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    subprocess.run([compiler, *(['--internal-proof-check'] if checked else []), 'build', program, '-o', binary],
                   capture_output=True, check=True, timeout=patience(120))
    run = subprocess.run([binary], capture_output=True, timeout=patience(15))
    return program, binary, run, (report.read_text().splitlines() if report.exists() else [])


def test_exponents_shift_counts_swaps_and_slice_assignments_are_checked_proofs(compiler, tmp_path, monkeypatch):  # noqa: F811
    program, binary, run, report = build(compiler, PROVEN, tmp_path, 'proven', checked=True, monkeypatch=monkeypatch)
    assert (run.returncode, run.stdout) == (0, b'81\n4\n48\n75\n[7 8 1]\n'), run.stderr
    plain = build(compiler, PROVEN, tmp_path, 'proven', checked=False, monkeypatch=monkeypatch)
    assert plain[2].stdout == run.stdout
    text, plain_text = binary.read_bytes(), plain[1].read_bytes()
    for kind, lines in KINDS.items():
        for line in lines:
            # the site is compiled as a proof, and its failure path names it, in the checked build only
            assert f'{kind}\t{program}:{line}' in report, (kind, line, report)
            assert f'proof violated at {program}:{line}: {kind}'.encode() in text
            assert f'{program}:{line}: {kind}'.encode() not in plain_text


@pytest.mark.parametrize('scope', ['$runtime_checks', '$prototype'])
def test_a_scope_with_runtime_checks_keeps_its_panics(compiler, tmp_path, monkeypatch, scope):  # noqa: F811
    # unproven there, the library's and the shift's own checks run, as in a normal build
    source = f'''power = (b:int k:int):>int => {{
    {scope}
    b ^ k
}}
left = (x:int k:int):>int => {{
    {scope}
    x << k
}}
main = () => {{
    printl(power(2 3))
    printl(left(1 (-1)))
}}
'''
    program, binary, run, report = build(compiler, source, tmp_path, 'scoped', checked=True, monkeypatch=monkeypatch)
    assert run.returncode not in (0, 86) and b'proof violated' not in run.stderr, run.stderr
    assert run.stdout == b'8\n'
    assert not [row for row in report if str(program) in row and ('exponent' in row or 'shift' in row)], report
