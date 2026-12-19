"""A sparse literal arm, `0x85 | 0xA0`, excludes its wide gap: every reader of the excluded range."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps26/sparse_arm.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_value(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'v', 'int64', '0x90', write), 'let s:Space = v')


@pytest.mark.parametrize('old,new,error', [
    # a constant inside the gap, at either end, and past the members
    ('let v:int64 = 0xA0', 'let v:int64 = 0x90', 'refinement refuted'),
    ('let v:int64 = 0xA0', 'let v:int64 = 0x86', 'refinement refuted'),
    ('let v:int64 = 0xA0', 'let v:int64 = 0x9F', 'refinement refuted'),
    ('let v:int64 = 0xA0', 'let v:int64 = 0xA1', 'refinement refuted'),
    # a value that may lie in the gap
    ('let v:int64 = 0xA0', 'let v:int64 = if classify(0x50) =? 0 {0xA0} else {0x90}',
     'cannot prove refinement `v <? 134 or v >? 159`'),
    # a value binder
    ('width<0x85>()', 'width<0x90>()', "takes only 133 | 160, and this call gives it 144"),
    # match exhaustiveness over the type
    ('    0xA0 => 2\n', '', 'no arm for 160'),
    # an excluded range on a binder that a length gives
    ('width = <W:Space>():>int64 => W', 'width = <W:Space>(row:array<int64 length=[W]>):>int64 => row[0]',
     'its type excludes a range of values'),
    # an unbounded conversion
    ('pick = ():>Space => {', 'other = (r:int64):>Space => Space(r)\npick = ():>Space => {',
     'cannot prove refinement'),
])
def test_rejected(compiler, tmp_path, old, new, error):
    assert old in SOURCE
    rejected(compiler, tmp_path, SOURCE.replace(old, new, 1), error)


def test_wide_union_limit(compiler, tmp_path):
    members = ' | '.join(str(100 * i) for i in range(30))
    rejected(compiler, tmp_path, f'Many:type = {members}\nmain = ():>void => printl(Many(0))\n', 'gaps between its members')


@pytest.mark.parametrize('value', ['0', '-9223372036854775806', '9223372036854775805'])
def test_gap_at_the_ends(compiler, tmp_path, value):
    source = f'Ends:type = -9223372036854775807 | 9223372036854775806\nmain = ():>void => {{\n    let e:Ends = {value}\n    printl(e)\n}}\n'
    rejected(compiler, tmp_path, source, 'refinement refuted')
