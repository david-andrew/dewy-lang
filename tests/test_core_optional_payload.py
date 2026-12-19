"""facts_values, facts_routes, facts_capture, refine_rare, optional_fill and x64_baseline: optional payloads.

An optional field's payload keeps the field's contract where it is present, on a narrowed read
and on a store's route (facts_values fact_payload_contract, facts_routes, facts_capture). A store
of a value into a field whose contract names a sibling makes it hold one, as an ordinary store
does (refine_rare, optional_fill), and an array payload's contract is checked at the store
(refine_rare ref_opt_arm_check), at run time too where unproven, in debug builds as well
(x64_baseline bl_ctor_opt_arm). A length-changing operation on a present payload runs on a
candidate stored back whole into the field (refine_rare ref_length_mutation, ref_payload_field).
"""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


LAZY = (Path(__file__).parent / 'cases/provergaps28/optional_payload.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_i(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(LAZY, 'i', 'addr', '281474976710655', write), ': error: ')


@pytest.mark.parametrize('old,new,error', [
    # the payload with no contract
    ('    buf:array<uint8 length =? s.length>? = none', '    buf:array<uint8>? = none', 'buf.length >? i'),
    # a store of another length
    ('zeros<uint8>(s.length)', 'zeros<uint8>(s.length + 1)', 'violates the declared contract'),
    # no store: the field may still be none
    ('            buf = fresh\n', '', 'may be none'),
    # growing the sibling the present payload's length is tied to
    ('    if out.w <? out.s.length {out.put(1)}\n', '    if out.w <? out.s.length {out.put(1)}\n    out.s.push(0)\n', 'cannot prove refinement'),
    # a length change in a method, the fuzz mutant's shape: on a candidate stored back whole
    ('        buf[w] = c\n', '        buf.extend(buf)\n        buf[w] = c\n', 'cannot prove refinement'),
    ('        buf[w] = c\n', '        buf.push(c)\n', 'refinement refuted'),
    # the optional itself, not narrowed: changed where present, the direct mutant's shape
    ('        if buf isnt? none {return buf[i]}\n', '        buf.clear()\n        if buf isnt? none {return buf[i]}\n', 'refinement refuted'),
    ('main = () => {', 'grow = (@o:Lazy):>void => {\n    o.buf.push(0)\n}\nmain = () => {', 'cannot prove refinement'),
    # through an `@` parameter
    ('main = () => {', 'grow = (@o:Lazy):>void => {\n    if o.buf isnt? none and o.buf.length >? 0 {o.buf.pop;}\n}\nmain = () => {', 'refinement refuted'),
    ('    if out.w <? out.s.length {out.put(1)}\n', '    if out.w <? out.s.length {out.put(1)}\n    if out.buf isnt? none {out.buf.extend([1 2])}\n', 'refinement'),
    # the score with no contract
    ('    score:int<(<=? ceiling)> | none', '    score:int | none', 'r.ceiling >=? r.score'),
])
def test_payload_rejected(compiler, tmp_path, old, new, error):
    assert old in LAZY
    rejected(compiler, tmp_path, LAZY.replace(old, new, 1), error)
