"""facts_forgets, facts_summaries and facts_arith: a method's object passed on keeps its fields.

A method's own `@` object passed to another method keeps the scalar fields the callee keeps
(facts_forgets fact_param_receiver); one not read before the call held its sibling contract
against the record before it; a refined field's length a call keeps is related, not replaced; a
loop's havoc keeps a field every call keeps unchanged. A call that grows a length by at least one
on every return says so (facts_summaries, mode -1), as `x * 2` beside x shows (facts_arith).
facts_lifecycle clears the per-type receiver memo per function (fact_receiver_reset).
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


RING = (Path(__file__).parent / 'cases/provergaps28/receiver_fields.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_old_cap(compiler, tmp_path, write):
    source = RING.replace('        let old_cap = buf.length\n', '        let old_cap:addr = buf.length\n        # write\n', 1)
    rejected(compiler, tmp_path, mutation(source, 'old_cap', 'addr', '281474976710655', write), ': error: ')


@pytest.mark.parametrize('old,new,error', [
    # times one does not grow a buffer of 4 or more
    ('max(buf.length * 2 4)', 'max(buf.length * 1 4)', 'old_cap <=? buf.length'),
    # growing on some returns only
    ('        loop buf.length <? new_cap {buf.push(0)}\n', '        if head =? 0 {buf.push(0)}\n', 'len + 1'),
    # the callee changes the field the caller kept
    ('    settle = ():>void => {if head >? 2 {head = 1}}',
     '    settle = ():>void => {if head >? 2 {head = 1}; len = buf.length}', 'len <=? old_cap'),
    # the callee may shrink the buffer
    ('    settle = ():>void => {if head >? 2 {head = 1}}',
     '    settle = ():>void => {if head =? 0 and len =? 0 and buf.length >? 1 {buf.pop;}}', 'old_cap <=? buf.length'),
    # a function-written global of the type could be the object
    ('main = () => {', 'let spare = Ring[]\ntouch = ():>void => {spare.len = 0}\nmain = () => {\n    touch()', 'len <=? old_cap'),
    # a call in the loop changes the field
    ('    spin = (_k:addr<(<=? len)>):>void => {', '    spin = (_k:addr<(<=? len)>):>void => {len = 0; ', '3 <=? r.len'),
])
def test_receiver_rejected(compiler, tmp_path, old, new, error):
    assert old in RING
    rejected(compiler, tmp_path, RING.replace(old, new, 1), error)
