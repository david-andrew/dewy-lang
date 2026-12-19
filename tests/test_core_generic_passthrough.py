"""refine_transfers: a call whose every return is one by-value argument holds that argument's contract.

`keep = <T>(x:T):>T => x` infers T as the representation of a refined argument; its summary's
result_param (facts_summaries) says the result is the argument, so ref_value_declared passes a
declared literal union through it, gaps included.
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps28/generic_passthrough.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_argument(compiler, tmp_path, write):
    source = SOURCE.replace('    let one:Odd = pick(args.length)\n', '    let one = pick(args.length)\n', 1)
    rejected(compiler, tmp_path, mutation(source, 'one', 'int', '2', write), ': error: ')


@pytest.mark.parametrize('old,new,error', [
    # a result that is not the argument
    ('keep = <T>(x:T):>T => x\n', 'keep = <T>(x:T):>T => x + 1\n', 'keep(one) not=? 2'),
    # a parameter written before it is returned
    ('keep = <T>(x:T):>T => x\n', 'keep = <T>(x:T):>T => {\n    x = x + 1\n    x\n}\n', 'keep(one) not=? 2'),
    # one path returns another value
    ('    if x >? 100 {return x}', '    if x >? 100 {return 2}', 'not=? 2'),
    # an argument that does not hold the contract
    ('    let one:Odd = pick(args.length)', '    let one:int64 = pick(args.length)', 'keep(one) not=? 2'),
    # two parameters: the result is either
    ('keep = <T>(x:T):>T => x\n', 'keep = <T>(x:T y:T=2):>T => if x >? 1 {x} else {y}\n', 'keep(one) not=? 2'),
])
def test_passthrough_rejected(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)
