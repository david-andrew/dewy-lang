"""What a loop's rules look at when they decide that something stays true through it.

ALIASED: a write through a named place (`let p = @xs`), or through an element of an array of
arrays, is a write to the array it names. The storage summary (facts_index_proofs.dewy) and the
sharing summary (lower_uniqueness.dewy) missed those, so a loop kept an old data pointer or wrote
into storage another value shared.
STEPS: a table's step under a wrapping conversion is another, much larger number.
LENGTHS: a runtime check left out because an array was made `fill(0 p)` long, where `p` names a
variable that changed since.
EARLIER LOOPS: a loop with no end of its own (`[0..)`, `loop x in @xs`) took over the counters
of the loop before it.
YIELDS: whoever pulls from a generator runs at each of its yields, and a loop that pulls from one
runs its body: either may write a global. What was known of it, that it was tested against `none`,
and the storage a loop over it reads were all kept.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def build(compiler, tmp_path, name, source, *flags):
    path = tmp_path / f'{name}.dewy'
    path.write_text(source)
    before = [f for f in flags if f != '--release']
    after = [f for f in flags if f == '--release']
    return subprocess.run([str(compiler), *before, 'build', *after, str(path), '-o', str(tmp_path / name)],
                          capture_output=True, text=True, timeout=patience(60))


def outputs(compiler, tmp_path, name, source):
    """What the default, release and checked builds print."""
    found = []
    for flags in ([], ['--release'], ['--internal-proof-check']):
        built = build(compiler, tmp_path, name, source, *flags)
        assert built.returncode == 0, built.stderr
        ran = subprocess.run([str(tmp_path / name)], capture_output=True, text=True, timeout=patience(30))
        found.append(ran.stdout.split() if ran.returncode == 0 else ran.stderr)
    return found


def alias_program(body, setup='', result='s'):
    return f'''
S:type = [items:array<int64> = [7 8]]
set = (@a:array<int64>):>void => {{ a = [1 2 3] }}
f = (n:int64):>int64 => {{
    let b:array<int64> = [7 8]
    let st = S[]
    let keep:array<array<int64>> = []
    let s:int64<overflow='wrap'> = 0
    {setup}
    let i:int64 = 0
    loop i <? n {{
        {body}
        keep.push([1 2 3 4])
        i += 1
    }}
    return {result}
}}
main = () => {{ printl("{{f(1)}} {{f(3)}} {{f(200)}}") }}
'''


ALIASED = {
    'push': (alias_program('let p = @b; p.push(i); s += b[0]'), '7 21 1400'),
    'replace': (alias_program('let p = @b; p = [i i i]; s += b[0]'), '0 3 19900'),
    'replace_outside': (alias_program('p = [i i i]; s += b[0]', 'let p = @b'), '0 3 19900'),
    'shrink': (alias_program('let p = @b; if p.length >? 1 {p = [i]}; if b.length >? 1 {s += b[1]}'), '0 0 0'),
    'alias_of_alias': (alias_program('let p = @b; let q = @p; q = [i i i]; s += b[0]'), '0 3 19900'),
    'lent': (alias_program('let p = @b; set(@p); if b.length >? 2 {s += b[2]}; b = [i i i]'), '3 9 600'),
    'field': (alias_program('let p = @st.items; p = [i i i]; s += st.items[0]'), '0 3 19900'),
    'record': (alias_program('let r = @st; r.items = [i i i]; s += st.items[0]'), '0 3 19900'),
    'constant_then_push': (alias_program('let p = @b; p = [9]; b.push(i)', result='b.length'), '2 2 2'),
    'constant_then_clear': (alias_program('let p = @b; p = [9]; b.push(i)', result='g(b)').replace(
        'f = (', 'g = (b:array<int64>):>int64 => { let c = b; c.clear(); c.push(4); return c[0] }\nf = ('), '4 4 4'),
}


@pytest.mark.parametrize('name', sorted(ALIASED))
def test_write_through_a_named_place(compiler, tmp_path, name):
    source, expected = ALIASED[name]
    assert outputs(compiler, tmp_path, name, source) == [expected.split()] * 3


# A copy taken while the loop writes on keeps what it copied.
@pytest.mark.parametrize('write, expected', [
    ('let p = @b; keep.push([p]); b[0] = i', '7 0 1'),
    ('let p = @b; let c = p; keep.push([c]); b[0] = i', '7 0 1'),
    ('keep.push([b]); let p = @b; p[0] = i', '7 0 1'),
    ('keep.push([b]); b[0] = i', '7 0 1'),
])
def test_copy_of_a_named_place(compiler, tmp_path, write, expected):
    source = f'''
f = (n:int64):>void => {{
    let b:array<int64> = [7 7]
    let keep:array<array<array<int64>>> = []
    loop i in [0..n) {{ {write} }}
    printl("{{keep[0][0][0]}} {{keep[1][0][0]}} {{keep[2][0][0]}}")
}}
main = () => {{ f(3) }}
'''.replace('printl("{keep[0]', 'if keep.length >? 2 and keep[0].length >? 0 and keep[1].length >? 0 and '
            'keep[2].length >? 0 and keep[0][0].length >? 0 and keep[1][0].length >? 0 and keep[2][0].length >? 0 '
            'printl("{keep[0]')
    assert outputs(compiler, tmp_path, 'copy', source) == [expected.split()] * 3


@pytest.mark.parametrize('write', [
    'rows[0].push(i)', 'touch(@rows[0])', 'let p = @rows[0]; p.push(i)', 'let p = @rows; p[0].push(i)',
])
def test_snapshot_of_rows_a_loop_pushes_to(compiler, tmp_path, write):
    source = f'''
touch = (@a:array<int64>):>void => {{ a.push(1) }}
f = (n:int64):>int64 => {{
    let rows:array<array<int64>> = [[n] [n n]]
    let snap = rows
    let s:int64<overflow='wrap'> = 0
    loop i in [0..n) {{
        {write}
        s += rows[0].length
        if i =? 5 {{ snap = rows }}
    }}
    printl("{{snap[0].length}} {{rows[0].length}}")
    return s
}}
main = () => {{ printl(f(10)) }}
'''
    assert outputs(compiler, tmp_path, 'rows', source) == [['7', '11', '65']] * 3


def table_program(k, step, runs):
    return f'''
f = (n:int64 k:{k}):>int64 => {{
    let t:array<int64> = fill(0 2)
    loop _ in [0..n) {{ t[0] = t[1] + {step}; t[1] = t[0] + 0 }}
    t[0]
}}
main = () => {{ printl(f{runs}) }}
'''


@pytest.mark.parametrize('k,step', [
    ('-5..5', "int64(uint32<overflow='wrap'>(k))"), ('-5..5', "uint32<overflow='wrap'>(k)"),
    ('uint32', 'int64(k)'),
])
def test_table_step_that_is_no_small_number(compiler, tmp_path, k, step):
    built = build(compiler, tmp_path, 'table', table_program(k, step, '(4 3)'))
    assert built.returncode != 0 and 'overflow' in built.stderr + built.stdout or 'cannot prove' in built.stderr


@pytest.mark.parametrize('k,step,runs,expected', [
    ('-5..5', '5', '(1000 3)', '5000'), ('0..5', 'int64(k)', '(1000 3)', '3000'),
])
def test_table_step_that_is_small(compiler, tmp_path, k, step, runs, expected):
    assert outputs(compiler, tmp_path, 'table', table_program(k, step, runs)) == [[expected]] * 3


def filled_program(setup, count):
    return f'''$runtime_checks
f = (n:int64):>int64 => {{
    let m = n
    {setup}
    let s = 0
    loop i in [0..{count}) {{ s += xs[i] }}
    s
}}
main = () => {{ printl(f(3)) }}
'''


@pytest.mark.parametrize('setup,count', [
    ('let p = @m; let xs = fill(0 p); m = 100000', 'p'),
    ('let p = @m; let q = @p; let xs = fill(0 q); m = 100000', 'q'),
    ('let p = @m; let xs = fill(0 p + 1); m = 100000', 'p + 1'),
])
def test_length_named_by_a_place_that_changed(compiler, tmp_path, setup, count):
    for flags in ([], ['--release'], ['--internal-proof-check']):
        built = build(compiler, tmp_path, 'filled', filled_program(setup, count), *flags)
        assert built.returncode == 0, built.stderr
        ran = subprocess.run([str(tmp_path / 'filled')], capture_output=True, text=True, timeout=patience(30))
        assert ran.returncode != 0 and 'proof violated' not in ran.stderr + ran.stdout, (flags, ran)


@pytest.mark.parametrize('setup,count', [
    ('let xs = fill(0 m)', 'm'), ('let p = @m; let xs = fill(0 p)', 'p'), ('let xs = fill(0 n); m = 100000', 'n'),
])
def test_length_named_by_a_place_that_did_not(compiler, tmp_path, setup, count):
    assert outputs(compiler, tmp_path, 'filled', filled_program(setup, count)) == [['0']] * 3


def split_program(captures, before=''):
    return f'''$runtime_checks
put = (@xs:array<int64> v:int64):>void => {{ loop i in [0..xs.length) {{ xs[i] = v }} }}
split = (@arr:array<int64> mid0:int64):>void => {{
    let mid = mid0
    {before}
    let _r = parallel_range(2 ({captures} k:int64):>int64 => {{
        if k =? 0 {{ put(@arr[..mid) 1) }} else {{ put(@arr[mid..] 2) }}
        return 0
    }})
}}
main = () => {{ let xs:array<int64> = [0 0 0 0 0]; split(@xs 2); printl(xs) }}
'''


@pytest.mark.parametrize('before,expected', [
    ('', '[1 1 2 2 2]'), ('mid = 1', '[1 2 2 2 2]'), ('let q = @mid; q = 1', '[1 2 2 2 2]'),
])
def test_split_at_a_captured_copy(compiler, tmp_path, before, expected):
    assert outputs(compiler, tmp_path, 'split', split_program('$capture @arr', before)) == [expected.split()] * 3


def test_split_at_a_captured_place(compiler, tmp_path):
    built = build(compiler, tmp_path, 'split', split_program('$capture @arr $capture @mid'))
    assert built.returncode != 0 and 'may change overlapping parts' in built.stderr, built.stderr


def later_loop_program(first, later, before=''):
    return f'''
f = (ys0:array<int64>):>int64 => {{
    let ys = ys0
    let w:int64 = 0
    {before}
    loop j in [0..3) {{ {first} }}
    ys.truncate(3)
    {later}
    9
}}
main = () => {{ printl(f([1])) }}
'''


@pytest.mark.parametrize('first', ['w += 1', 'if ys0.length >? j {w += 1}'])
@pytest.mark.parametrize('later', [
    'loop y in @ys { return ys[w] }',
    'loop @y in ys { return ys[w] }',
    'loop i in [0..) { if i >=? ys.length {break}; return ys[w] }',
    'loop i in [0..) and i <? ys.length { return ys[w] }',
    'let i = 0; loop i <? ys.length { let at = w; i += 1; return ys[at] }',
])
def test_counter_of_an_earlier_loop(compiler, tmp_path, first, later):
    built = build(compiler, tmp_path, 'later', later_loop_program(first, later))
    assert built.returncode != 0 and 'in bounds' in built.stderr, built.stderr


@pytest.mark.parametrize('later,expected', [
    ('loop y in @ys { if w <? ys.length {return ys[w]} }', '9'),
    ('w = 0; loop y in @ys { return ys[w] }', '1'),
    ('w = 0; loop i in [0..) and i <? ys.length { return ys[w] }', '1'),
])
def test_counter_reset_before_a_later_loop(compiler, tmp_path, later, expected):
    assert outputs(compiler, tmp_path, 'later', later_loop_program('w += 1', later)) == [[expected]] * 3


@pytest.mark.parametrize('body', [
    'loop v in gen() { change(); t = "{t}{v}" }',
    'let g = gen(); loop v in g { change(); t = "{t}{v}"; break }; loop v in g { t = "{t}{v}" }',
    'loop x in gs { take(steps()); t = "{t}{x}" }',
    'loop x in gs { let g = steps(); loop n in g { t = "{t}" }; t = "{t}{x}" }',
])
@pytest.mark.parametrize('change', [
    'if gs.length >? 2 {gs[1] = "x{8}"; gs[2] = "x{9}"}', 'gs = fill("zz{9}" 3)', 'gs.clear()',
])
def test_array_looped_over_while_a_generator_runs(compiler, tmp_path, body, change):
    source = f'''
let gs:array<string> = ["a{{1}}" "b{{2}}" "c{{3}}"]
change = ():>void => {{ {change} }}
gen = ():>generator<string> => lazy {{ loop x in gs {{ x }} }}
steps = ():>generator<int64> => lazy {{ change()
    5 }}
take = (g:generator<int64>):>void => {{ let last:int64 = 0; loop v in g {{ last = v }} }}
main = () => {{
    let t = ""
    {body}
    printl(t)
}}
'''
    assert outputs(compiler, tmp_path, 'looped', source) == [['a1b2c3']] * 3


def pulled_program(body, consumer):
    return f'''
let gs:array<int64> = [1 2 3]
let k:int64 = 0
let o:array<int64> | none = [1 2]
gen = (n:int64):>generator<int64> => lazy {{
    {body}
}}
main = () => {{
    let t:int64 = 0
    loop v in gen(4) {{ {consumer}; t = (t * 10 + v % 10) % 1000003 }}
    printl(t)
}}
'''


@pytest.mark.parametrize('body,consumer', [
    ('if gs.length >? 2 { loop i in [0..n) { gs[2] } }', 'gs = [9]'),
    ('if gs.length >? 2 { gs[2]  gs[2] }', 'gs = [9]'),
    ('if gs.length >? 2 { gs[2]  gs[2] }', 'if gs.length >? 0 {gs.pop();}'),
    ('loop i in [0..gs.length) { gs[i] }', 'gs = [9]'),
    ('if k >=? 0 and k <? 3 { let ys:array<int64> = [1 2 3]; loop i in [0..n) { ys[k] } }', 'k = 9'),
    ('let ys:array<int64> = [1 2 3]\n    k = 1\n    loop i in [0..n) { ys[k] }', 'k = 9'),
])
def test_fact_kept_over_a_yield(compiler, tmp_path, body, consumer):
    built = build(compiler, tmp_path, 'pulled', pulled_program(body, consumer))
    assert built.returncode != 0 and 'cannot prove index is in bounds' in built.stderr, built.stderr


@pytest.mark.parametrize('body,consumer,expected', [
    ('loop i in [0..n) { if gs.length >? 2 { gs[2] } else { 7 } }', 'gs = [9]', '3777'),
    ('let ys:array<int64> = [1 2 3]; if n <? 5 { loop i in [0..n) { if i <? 3 { ys[i]  ys[i] } } }', 'k = 9', '112233'),
    ('let was = k; if was >=? 0 and was <? 3 { let ys:array<int64> = [1 2 3]; loop i in [0..n) { ys[was] } }', 'k = 9', '1111'),
    ('loop x in @gs { x }', 'gs = [9]', '1'),
])
def test_fact_tested_again_after_a_yield(compiler, tmp_path, body, consumer, expected):
    assert outputs(compiler, tmp_path, 'pulled', pulled_program(body, consumer)) == [[expected]] * 3


@pytest.mark.parametrize('body', [
    'if o not=? none { o.length  o.length }',
    'if o not=? none { loop i in [0..n) { o.length } }',
])
def test_narrowing_kept_over_a_yield(compiler, tmp_path, body):
    built = build(compiler, tmp_path, 'pulled', pulled_program(body, 'o = none'))
    assert built.returncode != 0 and 'none' in built.stderr, built.stderr


@pytest.mark.parametrize('body,expected', [
    ('loop i in [0..n) { if o not=? none { o.length } else { 5 } }', '2555'),
    ('let held = o; if held not=? none { loop i in [0..n) { held.length } }', '2222'),
])
def test_narrowing_made_again_after_a_yield(compiler, tmp_path, body, expected):
    assert outputs(compiler, tmp_path, 'pulled', pulled_program(body, 'o = none')) == [[expected]] * 3
