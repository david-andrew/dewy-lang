"""Index proofs a former fast local prover (facts_lifecycle.dewy) got wrong: a copy made after
the other side of a bound changed; a loop-carried copy of a value that an inner loop makes
negative after the guard outside it; a function's result bounded without the `return`s
inside its expressions; a block's result bounded by its first binding."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

HEAD = 'f = (xs:array<int64> a:int64 n:int64):>int64 => {\n'
MAIN = '    return 777\n}\nmain = () => { printl(f([10 20 30] %s)) }\n'


def nested(inner, guard='if j >=? 0 {', ranged='loop q in [0..2) {'):
    return (HEAD + '    let i:int64 = 0\n    let j:int64 = 3\n    loop p in [0..n) {\n'
            f'        {guard}\n            {ranged}\n                {inner}\n            }}\n        }}\n    }}\n'
            '    if i <? xs.length {return xs[i]}\n' + MAIN % '0 1')


REJECTED = {
    'copy_after_bound_rewritten': HEAD
    + '    let b = n\n    if a >=? 0 and a <? b {\n        b = xs.length\n        let c = a\n'
    '        return xs[c]\n    }\n' + MAIN % '100 200',
    'copy_after_bound_rewritten_offset': HEAD
    + '    let b = n\n    if a >=? 0 and a <=? b {\n        b = xs.length\n        let c = a - 1\n'
    '        if c >=? 0 {return xs[c]}\n    }\n' + MAIN % '100 200',
    'copy_after_bound_rewritten_in_branch': HEAD
    + '    let b = n\n    if a >=? 0 and a <? b {\n        if n >? 5 {b = xs.length} else {b = 0}\n'
    '        let c = a\n        if b =? xs.length {return xs[c]}\n    }\n' + MAIN % '100 200',
    'inner_loop_rewrites_source': nested('i = j  j = -5'),
    'inner_loop_rewrites_source_offset': nested('i = j + 1  j = -9'),
    'inner_while_rewrites_source': nested('i = j  j = -5', ranged='loop i >=? 0 {'),
}
PICK = ('pick = (k:int64):>int64 => {\n%s    return 3\n}\n'
        'f = (xs:array<int64 length=5> k:int64):>int64 => {\n    return xs[pick(k)]\n}\n'
        'main = () => { printl(f([10 20 30 40 50] 0)) }\n')
RETURNS = {
    'coalesce': '    let o:int64? = if k =? 0 {none} else {k}\n    let v = o ?? return 1000000\n    if v =? 7 {return 2}\n',
    'let_if': '    let v = if k =? 0 {return 1000000} else {k}\n    if v =? 7 {return 2}\n',
    'assign_match': '    let v:int64 = 0\n    v = match k {\n        0 => {return 1000000}\n        _ => k\n    }\n    if v =? 7 {return 2}\n',
    'argument': '    printl(if k =? 0 {return 1000000} else {k})\n',
}
for name, body in RETURNS.items():
    REJECTED[f'return_inside_{name}'] = PICK % body
REJECTED['block_result_not_its_first_binding'] = (
    'pos:type = int64<(>=? 0) (<? 5)>\nget = (k:int64):>pos|error => {\n    if k =? 9 {return error("x")}\n    return 1\n}\n'
    'f = (xs:array<int64 length=5> k:int64):>int64 => {\n'
    '    let i:int64 = if k =? 0 {let v = get(k)  if v is? error {return 3}  1000000} else {0}\n    return xs[i]\n}\n'
    'main = () => { printl(f([10 20 30 40 50] 0)) }\n')
ACCEPTED = {
    'copy_before_bound_rewritten': (HEAD
    + '    let b = xs.length\n    if a >=? 0 and a <? b {\n        let c = a\n        b = 0\n'
    '        return xs[c] + b\n    }\n' + MAIN % '2 200', '30'),
    'copy_of_a_live_relation': (HEAD
    + '    let b = xs.length\n    let z = n\n    if a >=? 0 and a <? b {\n        z = 0\n        let c = a\n'
    '        return xs[c] + z\n    }\n' + MAIN % '2 200', '30'),
    'return_inside_coalesce_in_range': (PICK % '    let o:int64? = if k =? 0 {none} else {k}\n'
                                        '    let v = o ?? return 4\n    if v =? 7 {return 2}\n', '50'),
}


def build(compiler, tmp_path, name, source, *flags):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    return subprocess.run([str(compiler), *flags, 'build', str(path), '-o', str(tmp_path / name)],
                          capture_output=True, text=True, timeout=patience(60))


@pytest.mark.parametrize('name', sorted(REJECTED))
def test_stale_relation_rejected(compiler, tmp_path, name):
    result = build(compiler, tmp_path, name, REJECTED[name])
    assert result.returncode != 0
    assert 'index is' in result.stderr and 'in bounds' in result.stderr, result.stderr


@pytest.mark.parametrize('name', sorted(ACCEPTED))
def test_live_relation_accepted(compiler, tmp_path, name):
    source, expected = ACCEPTED[name]
    result = build(compiler, tmp_path, name, source, '--internal-proof-check')
    assert result.returncode == 0, result.stderr
    ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.strip()) == (0, expected), ran.stderr
