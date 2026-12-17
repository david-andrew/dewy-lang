"""Every guard-shaped repair a fit or overflow error suggests compiles.

A store that may not fit its type names repairs: a guard (`check it first`), a
binding (`bind its exact value first`) and a `$runtime_assert`. Each is applied
as written and the repaired program must check. A guard at the type's own end,
`if int64.min <=? (a*3 + 1) and (a*3 + 1) <=? int64.max`, is a real fact about
the value it guards: an exact sum past a word is tied to its operand by rows,
and an exact result past a word or a product is remembered for its operand
values (compiler/facts_arith.dewy, compiler/facts_capture.dewy). The help is
built in compiler/exact_fact_transfer.dewy.
"""
import re
import subprocess

import pytest

from tests.support import compiler

GUARD = re.compile(r'help: check it first \(`if (.*) …`\)')
BIND = re.compile(r'help: bind its exact value first \(`let v = (.*)`\), then check `if (.*) …` and convert `(\w+)\(v\)`')
ASSERT = re.compile(r'help: or stop the program when it fails: `\$runtime_assert (.*)`')

I64 = 'a:int64 b:int64'
SHAPES = [
    # (parameters, stored type, stored expression)
    (I64, 'int64', 'a + 1'),
    (I64, 'int64', 'a - 1'),
    (I64, 'int64', 'a + 100'),
    (I64, 'int64', '-a'),
    (I64, 'int64', 'a + b'),
    (I64, 'int64', 'a - b'),
    (I64, 'int64', 'a*b'),
    (I64, 'int64', 'a*a'),
    (I64, 'int64', 'a*3 + 1'),
    (I64, 'int64', '1 + a*3'),
    (I64, 'int64', 'a*3 - 7'),
    (I64, 'int64', 'a*b + 1'),
    (I64, 'int64', 'a*a + 1'),
    (I64, 'int64', 'a + b + 1'),
    (I64, 'int64', 'a + b*4 + 9'),
    (I64, 'int64', '2*a - b'),
    (I64, 'int64', 'b - a*2'),
    (I64, 'int64', 'a*b - b'),
    (I64, 'int64', '-(a*b)'),
    (I64, 'int64', '-(a + b)'),
    (I64, 'int64', 'abs(a)'),
    (I64, 'int64', 'xs[0] + 1'),
    (I64, 'int64', 'xs[0]*2 + 1'),
    (I64, 'int64', '-xs[0]'),
    (I64, 'int64', 'xs[0] + xs[1]'),
    (I64, 'int64', 'a + xs[0] + 1'),
    ('a:int32 b:int32', 'int32', 'a + 1'),
    ('a:int32 b:int32', 'int32', 'a*b'),
    ('a:int32 b:int32', 'int32', 'a*b + 1'),
    ('a:uint8 b:uint8', 'uint8', 'a + b'),
    ('a:uint64 b:uint64', 'uint64', 'a + b'),
    ('a:uint64 b:uint64', 'uint64', 'a - b'),
    ('a:int b:int', 'int32', 'int32(a)'),
    ('a:int b:int', 'int8', 'int8(a + b)'),
    ('a:int b:int', 'int64', 'int64(a*b)'),
    ('a:int64 b:int64', 'int32', 'int32(a)'),
]


def program(params, kind, body):
    return (f'f=({params}):>{kind}=>{{\n    let xs = [a b]\n{body}\n}}\n'
            'main=()=>{printl(f(1 2))}\n')


def check(compiler, tmp_path, name, source):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    return subprocess.run([compiler, 'check', '--obligations', path], capture_output=True, text=True)


def repairs(params, kind, expr, stderr):
    store = f'        let r:{kind} = {expr}\n        return r'
    for m in GUARD.finditer(stderr):
        yield 'guard', program(params, kind, f'    if {m.group(1)} {{\n{store}\n    }}\n    0')
    for m in BIND.finditer(stderr):
        yield 'bind', program(params, kind, f'    let v = {m.group(1)}\n    if {m.group(2)} {{return {m.group(3)}(v)}}\n    0')
    for m in ASSERT.finditer(stderr):
        yield 'assert', program(params, kind, f'    $runtime_assert {m.group(1)}\n    let r:{kind} = {expr}\n    r')


@pytest.mark.parametrize('params,kind,expr', SHAPES, ids=[f'{k}:{e}' for _, k, e in SHAPES])
def test_every_suggested_repair_compiles(compiler, tmp_path, params, kind, expr):
    unproven = check(compiler, tmp_path, 'unproven', program(params, kind, f'    let r:{kind} = {expr}\n    r'))
    assert unproven.returncode != 0, f'{expr} proves without a guard: pick a shape that needs one'
    assert f'fits in {kind}' in unproven.stderr, unproven.stderr
    found = list(repairs(params, kind, expr, unproven.stderr))
    assert found, unproven.stderr
    for i, (form, source) in enumerate(found):
        fixed = check(compiler, tmp_path, f'{form}{i}', source)
        assert fixed.returncode == 0, f'{form} repair does not compile:\n{source}\n{fixed.stderr}'


# A guard at the limit is a fact about the value it names, and only that value.
LIMIT_GUARDS = {
    # name: (function, result for (int64.max, 2), result for (5, 2))
    'sum_above': ('if (a + 1) <=? int64.max a + 1 else 0', 0, 6),
    'difference_below': ('if int64.min <=? (a - 1) a - 1 else 0', 9223372036854775806, 4),
    'offset_product': ('if int64.min <=? (a*3 + 1) and (a*3 + 1) <=? int64.max a*3 + 1 else 0', 0, 16),
    'constant_first': ('if int64.min <=? (1 + a*3) and (1 + a*3) <=? int64.max 1 + a*3 else 0', 0, 16),
    'difference_of_product': ('if int64.min <=? (b - a*2) and (b - a*2) <=? int64.max b - a*2 else 0', 0, -8),
}
UNSIGNED_LIMIT_GUARDS = {
    # name: (function, result for (uint64.max, 2), result for (5, 2))
    'unsigned_sum': ('if (a + b) <=? uint64.max a + b else 0', 0, 7),
    'unsigned_product': ('if (a*b) <=? uint64.max a*b else 0', 0, 10),
}


@pytest.mark.parametrize('name', [*LIMIT_GUARDS, *UNSIGNED_LIMIT_GUARDS])
def test_guard_at_the_limit_proves_and_runs(compiler, tmp_path, name):
    kind = 'uint64' if name in UNSIGNED_LIMIT_GUARDS else 'int64'
    body, at_max, small = {**LIMIT_GUARDS, **UNSIGNED_LIMIT_GUARDS}[name]
    source = f'f=(a:{kind} b:{kind}):>{kind}=>{body}\nmain=()=>{{printl(f({kind}.max 2))\nprintl(f(5 2))}}\n'
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout.split() == [str(at_max), str(small)], ran.stdout


GUARDED_ELSEWHERE = {
    # name: (function, expected headline): a guard on one value says nothing of another
    'one_past_the_guard': ('if (a + 1) <=? int64.max a + 2 else 0', '`a + 2` fits in int64'),
    'one_below_the_guard': ('if int64.min <=? (a - 1) a - 2 else 0', '`a - 2` fits in int64'),
    'upper_guard_only': ('if (b - a*2) <=? int64.max b - a*2 else 0', '`b - a*2` fits in int64'),
    'other_operand': ('if int64.min <=? (a - b) and (a - b) <=? int64.max b - a else 0', '`b - a` fits in int64'),
    'other_factor': ('if int64.min <=? (a*3 + 1) and (a*3 + 1) <=? int64.max a*4 + 1 else 0', '`a*4 + 1` fits in int64'),
    'unsigned_one_more': ('if (a + b) <=? uint64.max a + b + 1 else 0', 'fits in uint64'),
    'unsigned_other_sum': ('if (a + b) <=? uint64.max a + a else 0', '`a + a` fits in uint64'),
    'unsigned_difference': ('if (a - b) <=? uint64.max a - b else 0', '`a - b` fits in uint64'),
}


@pytest.mark.parametrize('name', GUARDED_ELSEWHERE)
def test_guard_on_another_value_does_not_prove(compiler, tmp_path, name):
    body, headline = GUARDED_ELSEWHERE[name]
    kind = 'uint64' if name.startswith('unsigned') else 'int64'
    result = check(compiler, tmp_path, name, f'f=(a:{kind} b:{kind}):>{kind}=>{body}\nmain=()=>{{printl(f(1 2))}}\n')
    assert result.returncode != 0, body
    assert headline in result.stderr, result.stderr


@pytest.mark.parametrize('expr', ['-(a*b)', '-(a*b) + 1', '-(xs[0]*2)'])
def test_negated_product_reads_as_written(compiler, tmp_path, expr):
    # (compiler/witness_nodes.dewy: `-a*b` would negate `a` alone)
    result = check(compiler, tmp_path, 'negated', program(I64, 'int64', f'    let r:int64 = {expr}\n    r'))
    assert f'`{expr}` fits in int64' in result.stderr, result.stderr


# A swap names both indices in one check (compiler/facts_arrays.dewy
# fact_swap_other_need, joined in compiler/witness_ops.dewy wit_index_report).
INDEX_GUARD = re.compile(r'help: check the (?:index|length) first \(`if (.*) …`\)')
SWAPS = [
    # (parameters, statement)
    ('@values:array<int64> i:int64 j:int64', 'values.swap(i j)'),
    ('@values:array<int64> i:int32 j:int32', 'values.swap(i j)'),
    ('@values:array<int64> i:int64<(>=? 0)> j:int64', 'values.swap(i j)'),
    ('@values:array<int64> i:int64 j:int64<(>=? 0)>', 'values.swap(i j)'),
    ('@values:array<int64> i:int64', 'values.swap(0 i)'),
]


@pytest.mark.parametrize('params,statement', SWAPS, ids=[p.split(' ', 1)[1] + ':' + s for p, s in SWAPS])
def test_every_suggested_swap_repair_compiles(compiler, tmp_path, params, statement):
    def swap(body):
        return f'f=({params}):>void=>{{\n{body}\n}}\nmain=()=>{{printl(1)}}\n'
    unproven = check(compiler, tmp_path, 'unproven', swap(f'    {statement}'))
    assert unproven.returncode != 0 and 'index is in bounds' in unproven.stderr, unproven.stderr
    guards = INDEX_GUARD.findall(unproven.stderr)
    asserts = ASSERT.findall(unproven.stderr)
    assert guards and asserts, unproven.stderr
    assert ' and ' in guards[0], f'the check names one index only: {guards[0]}'
    for i, body in enumerate([f'    if {g} {{{statement}}}' for g in guards] + [f'    $runtime_assert {a}\n    {statement}' for a in asserts]):
        fixed = check(compiler, tmp_path, f'swap{i}', swap(body))
        assert fixed.returncode == 0, f'repair does not compile:\n{body}\n{fixed.stderr}'


# A key that may be missing (compiler/witness_ops.dewy wit_key). A key the
# checked tree cannot show (`uint64.max`, `none`, a wide literal) is named as
# written; one the membership fact cannot hold as a value is saved first.
KEY_GUARD = re.compile(r'help: guard this operation with `if (.+) in\? (.+)`')
KEY_SAVE = re.compile(r'help: save `let key = (.+)` and use `(.+)\[key\]` inside `if key in\? (.+)`')
KEY_STOP = re.compile(r'help: or stop on a missing key with `(.+)`')
KEY_STOP_UPDATE = re.compile(r'help: or stop before the update with `(.+)`')
KEY_PRELUDE = 'Rec:type=[rooms:dict<string int64> here:string]\nname=()=>"c"\n'
KEYS = [
    # (parameters, statement)
    ('d:dict<string int64>', 'return d["c"]'),
    ('d:dict<int int64> k:int', 'return d[k + 1]'),
    ('d:dict<int64 int64> k:int64', 'return d[k // 2]'),
    ('d:dict<uint64 int64>', 'return d[uint64.max]'),
    ('d:dict<int64 int64>', 'return d[int64.min]'),
    ('d:dict<int? int64>', 'return d[none]'),
    ('d:dict<int int64>', 'return d[123456789012345678901]'),
    ('d:dict<string int64>', 'return d[name()]'),
    ('w:Rec', 'return w.rooms[w.here]'),
    ('@d:dict<string int64>', 'd["c"] += 1'),
    ('@d:dict<string int64> k:string', 'd[k] += 1'),
    ('@d:dict<string int64>', 'return d.pop("c")'),
]


@pytest.mark.parametrize('params,statement', KEYS, ids=[s for _, s in KEYS])
def test_every_suggested_key_repair_compiles(compiler, tmp_path, params, statement):
    def keyed(body):
        return f'{KEY_PRELUDE}f=({params}):>int64=>{{\n{body}\n    0\n}}\nmain=()=>{{printl(1)}}\n'
    unproven = check(compiler, tmp_path, 'unproven', keyed(f'    {statement}'))
    assert unproven.returncode != 0 and 'key is in the dictionary' in unproven.stderr, unproven.stderr
    assert 'bind the dictionary and key to names' not in unproven.stderr, unproven.stderr
    bodies = [f'    if {k} in? {d} {{{statement}}}' for k, d in KEY_GUARD.findall(unproven.stderr)]
    bodies += [f'    let key = {k}\n    if key in? {d} {{return {r}[key]}}' for k, r, d in KEY_SAVE.findall(unproven.stderr)]
    bodies += [f'    return {s}' for s in KEY_STOP.findall(unproven.stderr)]
    bodies += [f'    {s}\n    {statement}' for s in KEY_STOP_UPDATE.findall(unproven.stderr)]
    assert bodies, unproven.stderr
    for i, body in enumerate(bodies):
        fixed = check(compiler, tmp_path, f'key{i}', keyed(body))
        assert fixed.returncode == 0, f'repair does not compile:\n{body}\n{fixed.stderr}'
