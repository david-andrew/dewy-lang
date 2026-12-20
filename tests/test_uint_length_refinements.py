"""A uint64 refined against a length, `n:uint64<(<? xs.length)>`, proves `xs[n]` and `text[0..n)` as
a guard `n <? xs.length` does: the contract's length is taken in its own uint64 encoding, a twin of
the length (compiler/refine_transfers.dewy ref_project, fact_integer_twin), not a fresh value.
A write to the array after entry, a bound one past the contract and an offset index keep the check.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401

PROVEN = '''$runtime_checks
at = (xs:array<int64> n:uint64<(<? xs.length)>):>int64 => xs[n]
take = (text:string n:uint64<(<=? text.length)>):>string => text[0..n)
head = (xs:array<int64> n:uint64<(<=? xs.length)>):>array<int64> => xs[0..n)
grown = (@xs:array<int64> n:uint64<(<? xs.length)>):>int64 => {xs.push(1) xs[n]}
main = () => {
    let k:uint64 = 2
    let ys:array<int64> = [1 2 3]
    printl("{at([10 20 30] k)} {take("hello" k)} {head([4 5 6] k)} {grown(@ys k)}")
}
'''

STATIC = '''at = (xs:array<int64> n:uint64<(<? xs.length)>):>int64 => xs[n]
take = (text:string n:uint64<(<=? text.length)>):>string => text[0..n)
main = () => {
    let k:uint64 = 2
    printl("{at([10 20 30] k)} {take("hello" k)}")
}
'''

KEPT = {
    'one past': ('(xs:array<int64> n:uint64<(<=? xs.length)>):>int64 => xs[n]', '[1 2 3] 2'),
    'cleared': ('(@xs:array<int64> n:uint64<(<? xs.length)>):>int64 => {xs.clear() xs[n]}', '@ys 0'),
    'popped': ('(@xs:array<int64> n:uint64<(<? xs.length)>):>int64 => {xs.pop(); xs[n]}', '@ys 0'),
    'replaced': ('(@xs:array<int64> n:uint64<(<? xs.length)>):>int64 => {xs=[] xs[n]}', '@ys 0'),
    'offset': ('(xs:array<int64> n:uint64<(<? xs.length)>):>int64 => xs[n+1]', '[1 2 3] 1'),
    'slice past': ('(xs:array<int64> n:uint64<(<? xs.length)>):>array<int64> => xs[0..n+2)', '[1 2 3] 1'),
}


def run(compiler, tmp_path, source, *arguments):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    return subprocess.run([compiler, *arguments, path], capture_output=True, text=True, cwd=tmp_path)


def test_a_length_refined_uint64_proves_its_reads(compiler, tmp_path):
    listed = run(compiler, tmp_path, PROVEN, 'check', '--obligations')
    assert listed.returncode == 0 and listed.stdout == '', listed.stdout + listed.stderr
    result = run(compiler, tmp_path, PROVEN)
    assert result.returncode == 0, result.stderr
    assert result.stdout == '30 he [4 5] 3\n'


def test_a_length_refined_uint64_compiles_where_checks_are_proved(compiler, tmp_path):
    result = run(compiler, tmp_path, STATIC)
    assert result.returncode == 0, result.stderr
    assert result.stdout == '30 he\n'


def test_a_call_breaking_the_contract_is_refuted(compiler, tmp_path):
    result = run(compiler, tmp_path, STATIC.replace('let k:uint64 = 2', 'let k:uint64 = 3'))
    assert result.returncode != 0
    assert 'refinement refuted: k violates the declared contract' in result.stderr, result.stderr


@pytest.mark.parametrize('case', list(KEPT))
def test_a_check_the_contract_does_not_give_is_kept(compiler, tmp_path, case):
    signature, arguments = KEPT[case]
    source = f'$runtime_checks\nf = {signature}\nmain = () => {{\n    let ys:array<int64> = [1 2 3]\n    printl(f({arguments}))\n}}\n'
    listed = run(compiler, tmp_path, source, 'check', '--obligations')
    assert listed.returncode == 0, listed.stderr
    assert 'main.dewy:2:' in listed.stdout and 'in bounds' in listed.stdout, listed.stdout
