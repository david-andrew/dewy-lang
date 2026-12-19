"""facts_compare and facts_capture: an `if` between constants proves a gapped literal union.

fc_if records the constants each arm holds on the joined value (facts_compare fact_choice_join,
selectors FACT_CHOICE - k); `v not=? c` then holds where c is none of them (fact_choice_eq). facts_lifecycle clears the choice
flag per function (fact_choice_reset).
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


CHOICE = (Path(__file__).parent / 'cases/provergaps28/literal_choice.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_choice(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(CHOICE, 'x', 'int', '2', write), ': error: ')


@pytest.mark.parametrize('old,new,error', [
    # an arm outside the union
    ('if n >? 0 {3} else {1}\npick2', 'if n >? 0 {3} else {2}\npick2', 'some path here does not establish it'),
    # a nested arm outside the union
    ('else if n >? 0 {1} else {3}', 'else if n >? 0 {2} else {3}', 'some path here does not establish it'),
    # an arm that is not a constant
    ('    let y = if n >? 0 {3} else {1}', '    let y = if n >? 0 {3} else {min(n 3)}', 'y'),
    # arithmetic on the joined value
    ('    # write\n', '    x += 1\n', 'x not=? 2'),
    # a loop's assignment joins a constant outside the union
    ('    # write\n', '    loop i in 0..args.length {x = if i >? 0 {2} else {x}}\n', 'x not=? 2'),
])
def test_choice_rejected(compiler, tmp_path, old, new, error):
    assert old in CHOICE
    rejected(compiler, tmp_path, CHOICE.replace(old, new, 1), error)
