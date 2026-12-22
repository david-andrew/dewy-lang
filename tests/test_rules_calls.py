"""Rules about calls, conditions and arithmetic that claimed too much, each with the program
that broke it, its variants, and a correct program next to it that still compiles."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience

REJECTED = {}
ACCEPTED = {}

# A uint64's interval is stored biased, zero as int64.min: `rational(u v)` read it as plain
# and took u = 0 for a nonzero numerator.
RATIO = '''f = (u:uint64 v:uint64) => {
    if %s {
        let r = rational(u v)
        printl(1 / r)
    }
}
main = () => { f(%s) }
'''
REJECTED['uint64_numerator_zero'] = RATIO % ('v >? 0 and u <? 9', '0 1')
REJECTED['uint64_numerator_unbounded'] = RATIO % ('v >? 0', '0 1')
REJECTED['uint64_numerator_high'] = RATIO % ('v >? 0 and u <? 0xffffffffffffff00', '0 1')
ACCEPTED['uint64_numerator_positive'] = RATIO % ('v >? 0 and u >? 0 and u <? 9', '3 1'), '1/3\n'
ACCEPTED['uint64_numerator_nonzero'] = RATIO % ('v >? 0 and u not=? 0', '3 1'), '1/3\n'

# A policy conversion or a cast takes its operand's node, and the division's obligation
# stayed behind on the old one: `w64(k % a)` compiled with no nonzero-divisor check.
DIVIDE = '''w64:type = int64<overflow='wrap'>
i64s:type = int64<overflow='saturate'>
i32w:type = int32<overflow='wrap'>
f = (k:int a:uint8) => {
    if k >? 1 {k = k + 1}
    if %s {
        a = a // 2
        let r = %s
        printl(r)
    }
}
main = () => { f(7 %s) }
'''
MOVED = {'wrap_mod': 'w64(k % a)', 'wrap_div': 'w64(k // a)', 'narrow_wrap': 'i32w(k % a)',
         'saturate': 'i64s(k % a)', 'nested': 'w64(i64s(k % a))', 'block': 'w64({k % a})',
         'cast_int': '(k % a) as int', 'int_of_int': 'int(k // a)', 'optional': '{let o:w64|none = w64(k % a)  o ?? 1}'}
for name, value in MOVED.items():
    REJECTED[f'divisor_moved_{name}'] = DIVIDE % ('a >? 0', value, 1)
    ACCEPTED[f'divisor_moved_{name}'] = DIVIDE % ('a >? 1', value, 8), '2\n' if '//' in value else '0\n'


# `all([loop r in g r.length =? n])` gives every row the length n as they are after the loop:
# a test that also writes n or g leaves values it never compared.
ALL = '''inc = (@n:int64):>bool => {n = n + 1  true}
grow = (@g:array<array<int64>>):>bool => {g = [[]]  true}
f = (@g:array<array<int64>> n:int64):>int64 => {
    if g.length <? 1 or n <? 0 or n >? 5 {return 0}
    if all([loop r in g %s]) {
        if n >? 0 and g.length >? 0 {return g[0][n - 1]}
    }
    0
}
main = () => {
    let g:array<array<int64>> = [%s]
    printl(f(@g %s))
}
'''
REJECTED['all_test_writes_length'] = ALL % ('r.length =? n and inc(@n)', '[]', 0)
REJECTED['all_test_writes_length_first'] = ALL % ('inc(@n) and r.length =? n', '[4] [5 6]', 0)
REJECTED['all_test_writes_length_in_block'] = ALL % ('r.length =? n and {n = n + 1  true}', '[]', 0)
REJECTED['all_test_replaces_rows'] = ALL % ('r.length =? n and grow(@g)', '[1 2]', 2)
ACCEPTED['all_test_pure'] = ALL % ('r.length =? n and r.length <? 9', '[4 5]', 2), '5\n'


# `if c and (i >? 2 or low(@i)) {return}` leaves "c implies i <= 2", read again after the
# join: a test in the group that writes i changed what it compared.
GROUP = '''let k:int64 = 0
low = (@i:int64):>bool => {i = 9  false}
high = (@i:int64):>bool => {i = 9  true}
low_k = ():>bool => {k = 9  false}
f = (xs:array<int64 length=3> i:int64 c:bool d:bool):>int64 => {
    if i <? 0 {return 0}
    k = i
    if %s {return 0}
    if i >=? 0 and k >=? 0 and %s {return xs[%s]}
    0
}
main = () => { printl(f([4 5 6] 1 %s false)) }
'''
REJECTED['group_writes_right'] = GROUP % ('c and (i >? 2 or low(@i))', 'c', 'i', 'true')
REJECTED['group_writes_left'] = GROUP % ('(i >? 2 or low(@i)) and c', 'c', 'i', 'true')
REJECTED['group_writes_in_block'] = GROUP % ('c and (i >? 2 or {i = 9  false})', 'c', 'i', 'true')
REJECTED['group_writes_negated'] = GROUP % ('not (c or (i <=? 2 and high(@i)))', 'not c', 'i', 'false')
REJECTED['group_writes_global'] = GROUP % ('c and (k >? 2 or low_k())', 'c', 'k', 'true')
ACCEPTED['group_pure'] = GROUP % ('c and (i >? 2 or d)', 'c', 'i', 'true'), '5\n'
ACCEPTED['group_pure_left'] = GROUP % ('(i >? 2 or d) and c', 'c', 'i', 'true'), '5\n'


# An int64 product past the word has an open top; converted to uint64 it became exactly
# int64.max, so any `a * a` passed for a uint64 and stored its low bits.
PRODUCT = '''f = (a:int64 b:int64):>uint64 => {
    if %s {return 0}
    %s
}
main = () => { printl(f(%s)) }
'''
PRODUCTS = {
    'square': ('b <? 0', 'uint64(a * a)', '4611686018427387904 0'),
    'square_binding': ('b <? 0', 'let k:uint64 = a * a  k', '4611686018427387904 0'),
    'square_store': ('b <? 0', 'let k:uint64 = 5  k = a * a  k', '4611686018427387904 0'),
    'square_element': ('b <? 0', 'let xs:array<uint64> = [1 a * a]  xs[1]', '4611686018427387904 0'),
    'constant': ('a <? 0', 'uint64(a * 3)', '9223372036854775807 0'),
    'two_factors': ('a <? 0 or b <? 0', 'uint64(a * b)', '4611686018427387904 9'),
    'sum_over_square': ('b <? 0', 'uint64(a * a + 1)', '4611686018427387904 0'),
}
for name, (guard, use, given) in PRODUCTS.items():
    REJECTED[f'uint64_product_{name}'] = PRODUCT % (guard, use, given)
ACCEPTED['uint64_product_doubled'] = PRODUCT % (
    'a <? 0', 'uint64(a * 2)', '9223372036854775807 0'), '18446744073709551614\n'
ACCEPTED['uint64_product_guarded_square'] = PRODUCT % (
    'a <? -4294967295 or a >? 4294967295', 'uint64(a * a)', '-4294967295 0'), '18446744065119617025\n'
ACCEPTED['uint64_product_guarded_factor'] = PRODUCT % (
    'a <? 0 or a >? 6148914691236517205', 'uint64(a * 3)', '6148914691236517205 0'), '18446744073709551615\n'


# A store at `i` where i is 5 on that path only, joined with a store at 5: the merged array
# holds the element at 5, and nothing is known at i.
STORED = '''f = (@xs:array<int64> i:int64):>int64 => {
    let small = [10 20 30]
    if i <? 0 or i >=? xs.length or xs.length <? 6 {return -1}
    %s
    small[xs[%s]]
}
main = () => {
    let xs:array<int64> = [100 100 100 100 100 100 100]
    printl(f(@xs 2))
}
'''
REJECTED['store_at_refined_index'] = STORED % ('if i =? 5 {xs[i] = 1} else {xs[5] = 1}', 'i')
REJECTED['store_at_refined_index_match'] = STORED % ('match i {\n        5 => {xs[i] = 1}\n        _ => {xs[5] = 1}\n    }', 'i')
REJECTED['store_at_refined_index_second'] = STORED % ('if i not=? 5 {xs[5] = 1} else {xs[i] = 1}', 'i')
ACCEPTED['store_at_refined_index_constant'] = STORED % ('if i =? 5 {xs[i] = 1} else {xs[5] = 1}', '5'), '20\n'
ACCEPTED['store_at_one_index'] = STORED % ('if i >? 3 {xs[i] = 1} else {xs[i] = 2}', 'i'), '30\n'


# `n` is 1 or 3 on one path and 1, 3 or 5 on the other: joined, 5 stays possible.
CHOICE = '''f = (xs:array<int64 length=3> x:int64 c:bool i:int64):>int64 => {
    let r = [n = 0]
    let n = 0
    %s
    if %s =? 5 {return xs[i]}
    0
}
main = () => { printl(f([4 5 6] 1 %s 9)) }
'''
TWO, THREE = 'if x >? 0 {3} else {1}', 'if x >? 10 {3} else if x >? 5 {1} else {5}'
REJECTED['choice_fewer_first'] = CHOICE % (f'if c {{n = {TWO}}} else {{n = {THREE}}}', 'n', 'false')
REJECTED['choice_more_first'] = CHOICE % (f'if c {{n = {THREE}}} else {{n = {TWO}}}', 'n', 'true')
REJECTED['choice_overwritten'] = CHOICE % (f'n = {TWO}  if c {{n = {THREE}}}', 'n', 'true')
REJECTED['choice_in_loop'] = CHOICE % (f'n = {TWO}  loop k in [0..3) {{n = {THREE}}}', 'n', 'true')
REJECTED['choice_in_field'] = CHOICE % (f'if c {{r.n = {TWO}}} else {{r.n = {THREE}}}', 'r.n', 'false')
REJECTED['choice_in_match'] = CHOICE % (
    f'match x {{\n        2 => {{n = {TWO}}}\n        _ => {{n = {THREE}}}\n    }}', 'n', 'false')
ACCEPTED['choice_same_count'] = CHOICE % (f'if c {{n = {TWO}}} else {{n = if x >? 4 {{3}} else {{1}}}}', 'n', 'false'), '0\n'


# A saved `n <? m or n <? 5` bounds n by the larger of the two ends: an `int` m has none.
EITHER = '''f = (a:int64 b:int64):>int64 => {
    if a <? 2 or b <? 2 {return 0}
    let n = a * a
    let m = b * b
    let ok = %s
    if ok {let k:int64 = n  return k}
    0
}
main = () => { printl(f(%s)) }
'''
REJECTED['either_open_end'] = EITHER % ('n <? m or n <? 5', '4294967296 8589934592')
REJECTED['either_open_end_not_max'] = EITHER % ('n not=? 9223372036854775807 or n <? 5', '4294967296 2')
ACCEPTED['either_constant_ends'] = EITHER % ('n <? 2000 or n <? 5', '7 2'), '49\n'


# `uint8<overflow='wrap'>(300)` is 44, not the 300 it converts: in a constant table, and at
# either end of a parallel range.
TABLE = '''const T:array<int64> = [%s 400 500]
f = (xs:array<int64 length=3> k:int64):>int64 => {
    if k <? 0 or k >=? T.length {return 0}
    let v = T[k]
    if %s {return xs[%s]}
    1
}
main = () => { printl(f([4 5 6] 0)) }
'''
REJECTED['table_wrapped_literal'] = TABLE % ("int64(uint8<overflow='wrap'>(300))", 'v <? 200', 'v')
REJECTED['table_wrapped_literal_masked'] = TABLE % (
    "int64(uint8<overflow='wrap'>(300))", '(v & 1023) <? 200', 'v')
ACCEPTED['table_plain_literal'] = TABLE % ('int64(uint8(2))', 'v <? 2', 'v + 7'), '1\n'

PARALLEL = '''f = (n:int64 xs:array<int64 length=3>):>int64 => {
    if n not=? %s {return 0}
    let r:array<int64> = [parallel i in [%s..%s) %s]
    r[%s]
}
main = () => { printl(f(%s [4 5 6])) }
'''
REJECTED['parallel_wrapped_count'] = PARALLEL % (300, 0, "int64(uint8<overflow='wrap'>(n))", 'i', 'n - 1', 300)
REJECTED['parallel_wrapped_literal'] = PARALLEL % (300, 0, "int64(uint8<overflow='wrap'>(300))", 'i', '299', 300)
REJECTED['parallel_wrapped_start'] = PARALLEL % (
    256, "int64(uint8<overflow='wrap'>(n))", 258, '(if i <? 256 {xs[i]} else {0})', '0', 256)
ACCEPTED['parallel_checked_count'] = PARALLEL % (3, 0, 'int64(uint8(n))', 'xs[i]', '2', 3), '6\n'


# `ys.min_by(key)` runs key, which may write a global another fact names.
KEYED = '''let g:array<int64> = [4 5 6]
let calls:int64 = 0
f = (i:int64):>int64 => {
    let ys:array<int64> = [3 1 2]
    if i <? 0 or i >=? g.length {return 0}
    let r = ys.%s((y:int64):>int64 => {%s  y})
    g[i]
}
main = () => { printl(f(2)) }
'''
for name in ('min_by', 'max_by'):
    REJECTED[f'{name}_key_clears'] = KEYED % (name, 'g.clear()')
    REJECTED[f'{name}_key_replaces'] = KEYED % (name, 'g = []')
    ACCEPTED[f'{name}_key_counts'] = KEYED % (name, 'calls = calls + 1'), '6\n'


# A contract naming a parameter is one type wherever it is written, and speaks of that call's
# argument: `h(a 4)` is below a's length, not below b's.
CONTRACT = '''keep = <T>(x:T):>T => x
h = (xs:array<int64> i:addr<(<? xs.length)>):>addr<(<? xs.length)> => i
f = (xs:array<int64> i:addr<(<? xs.length)>):>int64 => xs[i]
main = () => {
    let a:array<int64> = [1 2 3 4 5]
    let b:array<int64> = [1]
    printl(%s)
}
'''
REJECTED['contract_of_another_call'] = CONTRACT % 'f(b h(a 4))'
REJECTED['contract_kept_by_another_call'] = CONTRACT % 'f(b keep(h(a 4)))'
ACCEPTED['contract_of_the_same_argument'] = CONTRACT % 'f(a h(a 4))', '5\n'
REJECTED['contract_returned_for_another_argument'] = '''make = (n:addr):>array<int64 length =? n> => fill(0 n)
pass = (n:addr):>array<int64 length =? n> => make(n // 2)
main = () => { let r = pass(8)  printl(r[7]) }
'''
REJECTED['contract_returned_by_recursion'] = '''h = (xs:array<int64> d:addr):>addr<(<=? xs.length)> => {
    if d <=? 0 {return xs.length}
    let ys:array<int64> = [1 2 3 4 5 6 7]
    h(ys d - 1)
}
main = () => { let a:array<int64> = [1]  printl(h(a 1)) }
'''


# The same of an optional's or a union's arm: a value already of the wanted type is not converted,
# and its arm was never checked against this function's arguments, or this call's.
ARM = '''Bad:type = 'bad'
h = (xs:array<int64>):>addr<(<? xs.length)>|%(e)s => { if xs.length >? 4 {return 4}  return %(v)s }
g = (xs:array<int64>):>addr<(<? xs.length)>|%(e)s => {
    let ys:array<int64> = [1 2 3 4 5 6]
    %(body)s
}
main = () => {
    let b:array<int64> = [%(b)s]
    let k = g(b)
    if k is? int64 {printl(b[k])}
}
'''
TAKEN = '''Bad:type = 'bad'
h = (xs:array<int64>):>addr<(<? xs.length)>|%(e)s => { if xs.length >? 4 {return 4}  return %(v)s }
f = (%(at)sxs:array<int64> i:addr<(<? xs.length)>|%(e)s%(more)s):>int64 => { if i is? int64 {return xs[i]}  return 0 }
%(also)s
main = () => {
    let a:array<int64> = [1 2 3 4 5]
    let b:array<int64> = [1]
    printl(f(%(at)s%(x)s h(a)))
}
'''
for kind, error, value in ('optional', 'none', 'none'), ('union', 'Bad', "'bad'"):
    arm = dict(e=error, v=value)
    for name, body in {
        'returned': 'return h(ys)', 'body': 'h(ys)', 'named': 'let r = h(ys)  return r',
        'conditional': f'return if xs.length =? 77 {{{value}}} else {{h(ys)}}',
    }.items():
        REJECTED[f'{kind}_arm_{name}'] = ARM % dict(arm, body=body, b=1)
    ACCEPTED[f'{kind}_arm_returned'] = ARM % dict(arm, body='return h(xs)', b='1 2 3 4 5'), '5\n'
    ACCEPTED[f'{kind}_arm_named'] = ARM % dict(
        arm, body=f'let r = h(xs)  if xs.length >? 99 {{return {value}}}  return r', b='1 2 3 4 5'), '5\n'
    # (an inferred result takes the arm's type, not what it says of h's argument)
    inferred = ARM.replace('g = (xs:array<int64>):>addr<(<? xs.length)>|%(e)s =>', 'g = (xs:array<int64>) =>')
    REJECTED[f'{kind}_arm_inferred'] = inferred % dict(arm, body='h(ys)', b=1)
    if kind == 'optional':
        ACCEPTED[f'{kind}_arm_inferred'] = inferred % dict(arm, body='h(xs)', b='1 2 3 4 5'), '5\n'
    for name, at, more, also in (
        ('argument', '', '', ''), ('default', '', ' k:int64=3', ''), ('place', '@', '', ''),
        ('overload', '', '', f'f = (s:string i:addr<(<? s.length)>|{error}):>int64 => 0'),
    ):
        taken = dict(arm, at=at, more=more, also=also)
        REJECTED[f'{kind}_arm_{name}'] = TAKEN % dict(taken, x='b')
        ACCEPTED[f'{kind}_arm_{name}'] = TAKEN % dict(taken, x='a'), '5\n'


@pytest.mark.parametrize('name', REJECTED)
def test_rejects_the_wrong_claim(compiler, tmp_path, name):
    message = 'cannot prove'
    if '_arm_inferred' in name:
        message = 'in bounds: `b[k]`'
    elif name.startswith('optional_arm_') and 'f(' in REJECTED[name]:
        message = 'violates the declared contract'
    rejected(compiler, tmp_path, REJECTED[name], message)


@pytest.mark.parametrize('name', ACCEPTED)
def test_accepts_the_correct_neighbour(compiler, tmp_path, name):
    source, output = ACCEPTED[name]
    program = tmp_path / 'near.dewy'
    program.write_text(source)
    built = subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', tmp_path / 'near'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([tmp_path / 'near'], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout) == (0, output)
