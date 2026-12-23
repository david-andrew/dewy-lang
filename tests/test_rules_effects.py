"""What a call, hook, closure, generator or task may write or keep, where a rule said it left
something alone. Each has the program that broke it, its variants, and one that still works."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_rules_loops import build, outputs  # noqa: F401
from tests.waiting import patience

# A function that writes a global through a name for it, or through its narrowed value, was
# seen as leaving it alone, so its caller kept reading storage that was gone.
REFILL = 'loop i in [0..50) {xs.push("k{i}")}'
WRITERS = {
    'named_place': ('array<string>', '%s', 'let xs = @g; xs.clear(); ' + REFILL, 'loop x in g { %s }'),
    'named_twice': ('array<string>', '%s', 'let p = @g; let xs = @p; xs.clear(); ' + REFILL, 'loop x in g { %s }'),
    'named_field': ('R', 'R[%s]', 'let p = @g; let xs = @p.xs; xs.clear(); ' + REFILL, 'loop x in g.xs { %s }'),
    'optional': ('array<string>?', '%s', 'if g isnt? none { g.push("q{1}"); g.push("q{2}") }',
                 'if g isnt? none { loop x in g { %s } }'),
    'union': ('R | S', 'R[%s]', 'if g is? R { g.xs.clear(); ' + REFILL.replace('xs', 'g.xs') + ' }',
              'if g is? R { loop x in g.xs { %s } }'),
    'lent': ('array<string>', '%s', 'let p = @g; refill(@p)', 'loop x in g { %s }'),
    'argument': ('array<string>', '%s', 'let xs = @g; xs.clear(); ' + REFILL, 'read(g)'),
}


@pytest.mark.parametrize('name', WRITERS)
def test_global_written_by_another_name(compiler, tmp_path, name):
    kind, value, write, loop = WRITERS[name]
    source = f'''
R:type = [xs:array<string>]
S:type = [y:int64]
let g:{kind} = {value % '["a{1}" "b{2}" "c{3}"]'}
let t = ""
refill = (@xs:array<string>):>void => {{ xs.clear(); {REFILL} }}
change = ():>void => {{ {write} }}
read = (xs:array<string>):>void => {{ change(); loop x in xs {{ t = "{{t}}{{x}}" }} }}
main = () => {{
    {loop.replace('%s', 'change(); t = "{t}{x}"')}
    printl(t)
}}
'''
    assert outputs(compiler, tmp_path, 'writer', source) == [['a1b2c3']] * 3


# A drop hook, and the cleanup of a generator dropped before its end, write what they write
# without a call that names them.
HOOKED = '''
let gs:array<string> = ["a{1}" "b{2}" "c{3}"]
T = type of [id:int64
    $__drop__ = ():>void => { gs = [] }
]
H:type = [a:string t:T]
make = (n:int64):>T => T[n]
steps = ():>generator<int64> => lazy {
    defer { gs = [] }
    1
    2
}
held = ():>generator<int64> => lazy { let q = T[1]; 1  q.id }
drops = ():>void => { let q = T[1] }
nests = ():>void => { let h = H["x" T[2]]; if h.t.id >? 4 { printl(h.a) } }
read = (xs:array<string>):>string => { drops(); let t = ""; loop x in xs { let z = "k{t}"; t = "{t}{x}" }; t }
nested = (xs:array<string>):>string => { nests(); let t = ""; loop x in xs { let z = "k{t}"; t = "{t}{x}" }; t }
place = (@xs:array<string>):>string => { let t = ""; loop x in xs { drops(); let z = "k{t}"; t = "{t}{x}" }; t }
main = () => {
    let t = ""
    %s
    printl(t)
}
'''


@pytest.mark.parametrize('body', [
    'loop x in gs { drops(); let z = "k{t}"; t = "{t}{x}" }',
    'loop x in gs { let q = T[1]; let z = "k{t}"; t = "{t}{x}" }',
    'loop x in gs { let i = make(2).id; let z = "k{t}"; t = "{t}{x}" }',
    't = read(gs)',
    't = nested(gs)',
    't = place(@gs)',
    'let g = steps(); loop v in g {break}; loop x in gs { g = steps(); let z = "k{t}"; t = "{t}{x}" }',
    'let g = held(); loop v in g {break}; loop x in gs { g = held(); let z = "k{t}"; t = "{t}{x}" }',
])
def test_global_written_by_a_hook(compiler, tmp_path, body):
    assert outputs(compiler, tmp_path, 'hooked', HOOKED % body) == [['a1b2c3']] * 3


# A name for a place inside a tested value (`let p = @u.x`, `loop @x in o`) was used after the
# value had been given another kind.
def place_program(shown, body, before=''):
    return f'''
A:type = [x:int64 xs:array<int64>]
B:type = [s:string]
let g:A | B = A[7 [1 2 3]]
let o:array<int64>? = [1 2 3]
let count:int64 = 0
swap = ():>void => {{ g = B["abc"] }}
empty = ():>void => {{ o = none }}
tick = ():>void => {{ count = 1 }}
bump = (@n:int64):>void => {{ n = 5 }}
{before}
f = ():>void => {{
    let u:A | B = A[7 [1 2 3]]
    {body}
    printl({shown})
}}
main = () => {{ f() }}
'''


@pytest.mark.parametrize('body', [
    'if g is? A { let p = @g.x; swap(); p = 5 }',
    'if g is? A { let p = @g.xs; swap(); count = p.length }',
    'if g is? A { let p = @g; let q = @p.xs; swap(); q.push(4) }',
    'if o isnt? none { let p = @o; empty(); p.push(4) }',
    'if u is? A { let p = @u.x; u = B["abc"]; p = 5 }',
    'if u is? A { let p = @u.x; if p >? 3 { u = B["abc"] }; p = 5 }',
    'if u is? A { let p = @u.x; loop i in [0..3) { p = i; u = B["abc"] } }',
    'let w = @u; if u is? A { let p = @u.x; w = B["abc"]; p = 5 }',
    'match g { <A> => { let p = @g.x; swap(); p = 5 } <B> => {} }',
    'if o isnt? none { loop @x in o { x = 1; empty() } }',
    'if o isnt? none { loop @x in o { empty(); x = 1 } }',
    'if g is? A { loop @x in g.xs { x = 1; swap() } }',
])
def test_place_in_a_value_that_changed_kind(compiler, tmp_path, body):
    built = build(compiler, tmp_path, 'place', place_program('count', body))
    assert built.returncode != 0 and ('may have changed since' in built.stderr or 'a pass may change that' in built.stderr), built.stderr


def test_place_kept_over_a_yield(compiler, tmp_path):
    steps = 'steps = ():>generator<int64> => lazy { if g is? A { let p = @g.x\n p\n p } }'
    built = build(compiler, tmp_path, 'place', place_program('count', 'loop v in steps() { swap(); count = v }', steps))
    assert built.returncode != 0 and 'may have changed since' in built.stderr, built.stderr


@pytest.mark.parametrize('body,shown,expected', [
    ('if g is? A { let p = @g.x; tick(); p = 9; p += 1; let q = @g.xs; q.push(4); q.push(5); count = p + q.length }', 'count', '15'),
    ('if o isnt? none { let p = @o; tick(); p.push(4); p.push(5); bump(@count); count = p.length }', 'count', '5'),
    ('if u is? A { let p = @u.x; loop i in [0..3) { p = i; swap() }; bump(@p); bump(@u.x); count = p }', 'count', '5'),
    ('if g is? A { let p = @g.x; p = 1; swap(); g = A[3 [4]]; if g is? A { let p = @g.x; count = p } }', 'count', '3'),
    ('if o isnt? none { loop @x in o { x = 1; tick() }; count = o.length }', 'count', '3'),
])
def test_place_in_a_value_of_the_same_kind(compiler, tmp_path, body, shown, expected):
    assert outputs(compiler, tmp_path, 'place', place_program(shown, body)) == [[expected]] * 3


# A place lent with `@` while the call may replace what holds it: a union's value (the callee
# wrote into the new member's bytes), or an array's element with a function value or a
# generator doing it (the default build kept the old storage; the write back trusted its index).
def lent_program(body, main):
    return f'''
A:type = [x:int64 s:string]
B:type = [t:string]
H:type = [g:(():>void)]
let u:A | B = A[7 "a{{1}}"]
let gs:array<string> = ["a{{1}}" "b{{2}}" "c{{3}}"]
let hits:int64 = 0
swap = ():>void => {{ u = B["abc"] }}
grow = ():>void => {{ gs = fill("zz{{7}}" 200) }}
empty = ():>void => {{ gs = [] }}
count = ():>void => {{ hits += 1 }}
steps = ():>generator<int64> => lazy {{ grow()
    1 }}
name = (@x:int64):>void => {{ u = B["abc"]; x = 5 }}
call = (@x:int64 g:(():>void)):>void => {{ g(); x = 5 }}
text = (@x:string g:(():>void)):>void => {{ g(); let k = "new{{5}}"; x = k }}
held = (@x:string h:H):>void => {{ h.g(); let k = "new{{5}}"; x = k }}
pull = (@x:string):>void => {{ loop v in steps() {{}}; let k = "new{{5}}"; x = k }}
inner = (@v:A | B):>void => {{ if v is? A {{ name(@v.x) }} }}
rows = (@a:array<string>):>void => {{ if a.length >? 0 {{ text(@a[0] @grow) }} }}
kept = (@a:array<string> h:H):>void => {{ if a.length >? 0 {{ held(@a[0] h) }} }}
{body}
main = () => {{
    {main}
}}
'''


@pytest.mark.parametrize('main', [
    'if u is? A { name(@u.x) }',
    'if u is? A { call(@u.x @swap) }',
    'if u is? A { let p = @u.x; name(@p) }',
    'inner(@u)',
    'let w:A | B = A[7 "b"]; if w is? A { call(@w.x ($capture @w) => { w = B["abc"] }) }',
    'if gs.length >? 0 { text(@gs[0] @empty) }',
    'loop @x in gs { text(@x @empty) }',
    'rows(@gs)',
])
def test_lent_place_the_call_may_replace(compiler, tmp_path, main):
    built = build(compiler, tmp_path, 'lent', lent_program('', main))
    assert built.returncode != 0 and 'cannot be passed' in built.stderr, built.stderr


@pytest.mark.parametrize('main,expected', [
    ('if u is? A { call(@u.x @count) }; if u is? A { printl("{u.x} {hits}") }', '5 1'),
    ('if gs.length >? 1 { text(@gs[1] @count); printl("{gs[1]} {hits}") }', 'new5 1'),
    ('if gs.length >? 0 { pull(@gs[0]) }; if gs.length >? 0 { printl("{gs[0]} {gs.length}") }', 'new5 200'),
    ('let h = H[@grow]; if gs.length >? 0 { held(@gs[0] h) }; if gs.length >? 0 { printl("{gs[0]} {gs.length}") }', 'new5 200'),
    ('kept(@gs H[@grow]); if gs.length >? 0 { printl("{gs[0]} {gs.length}") }', 'new5 200'),
])
def test_lent_place_that_stays(compiler, tmp_path, main, expected):
    assert outputs(compiler, tmp_path, 'lent', lent_program('', main)) == [expected.split()] * 3


def test_lent_element_gone_when_the_call_returns(compiler, tmp_path):
    source = lent_program('', 'let h = H[@empty]; if gs.length >? 0 { held(@gs[0] h) }')
    for flags in ([], ['--release'], ['--internal-proof-check']):
        built = build(compiler, tmp_path, 'gone', source, *flags)
        assert built.returncode == 0, built.stderr
        ran = subprocess.run([str(tmp_path / 'gone')], capture_output=True, text=True, timeout=patience(30))
        assert ran.returncode == 101 and 'index 0 out of bounds' in ran.stderr, ran


# `loop @x in xs` reads xs's length once, so nothing the body runs may resize or replace xs: a
# yield (whoever pulls runs there), a function that changes the global an `@` parameter names,
# and one that replaces the array inside an element of the global (both ran, and then stopped
# at an index the compiler had called proven).
MUTABLE_LOOP = '''
Row:type = [xs:array<int64> n:int64]
let gs:array<int64> = [1 2 3]
let rows:array<Row> = [[[1 2 3] 0]]
let one:Row = [[1 2 3] 0]
T = type of [id:int64
  $__drop__ = ():>void => { one = Row[[] 0] }
]
let seen:int64 = 0
clear = ():>void => { gs.clear() }
shorten = ():>void => { if rows.length >? 0 { rows[0].xs = [] } }
swap = ():>void => { if rows.length >? 0 { rows[0] = Row[[] 0] } }
part = ():>void => { one.xs = [] }
quiet = ():>void => { loop @y in gs { y += 1 }; one.n += 1; if rows.length >? 0 { rows[0].n = 7 }; seen += 1 }
BODY
main = () => {
    MAIN
}
'''


@pytest.mark.parametrize('body,main', [
    ('g = ():>generator<int64> => lazy { loop @x in gs { x = 1\n x\n x = 2 } }', 'loop v in g() { clear() }'),
    ('g = ():>generator<int64> => lazy { loop i in 0.. and @x in gs { x = 2\n x\n x = 3 } }', 'loop v in g() { clear() }'),
    ('g = ():>generator<int64> => lazy { loop @r in rows { loop @x in r.xs { x = 1\n x\n x = 2 } } }', 'loop v in g() { shorten() }'),
    ('f = (@a:array<int64>):>void => {\n loop @x in a { clear(); x = 2 }\n return\n}', 'f(@gs)'),
    ('f = (@a:Row):>void => {\n loop @x in a.xs { part(); x = 2 }\n return\n}', 'f(@one)'),
    ('f = (@a:Row):>void => {\n loop @x in a.xs { {let t = T[1]}; x = 2 }\n return\n}', 'f(@one); clear()'),
    ('', 'loop @r in rows { loop @x in r.xs { shorten(); x = 2 } }'),
    ('', 'loop @r in rows { loop @x in r.xs { swap(); x = 2 } }'),
])
def test_mutable_loop_over_what_the_body_may_resize(compiler, tmp_path, body, main):
    built = build(compiler, tmp_path, 'mutable', MUTABLE_LOOP.replace('BODY', body).replace('MAIN', main))
    assert built.returncode != 0 and ('which the loop cannot have' in built.stderr or 'cannot prove index is in bounds' in built.stderr), built.stderr


@pytest.mark.parametrize('body,main,expected', [
    ('', 'loop @x in gs { quiet(); x = 2 }; printl(gs)', '[4 3 2]'),
    ('', 'loop @x in one.xs { quiet(); x = one.n }; printl(one.xs)', '[1 2 3]'),
    ('', 'loop @r in rows { shorten(); r.n += 1 }; printl("{rows.length} {rows}")', '1 [[xs=[] n=1]]'),
    ('g = ():>generator<int64> => lazy { let own = gs; loop @x in own { x += 1\n x } }', 'loop v in g() { clear(); printl(v) }', '2 3 4'),
    ('let names:array<string> = ["a" "b"]\ng = ():>generator<int64> => lazy { loop @x in names { x = "c"\n 1\n x = "d" } }', 'loop v in g() { clear() }; printl(names)', '["d" "d"]'),
])
def test_mutable_loop_nothing_resizes(compiler, tmp_path, body, main, expected):
    source = MUTABLE_LOOP.replace('BODY', body).replace('MAIN', main)
    assert outputs(compiler, tmp_path, 'quiet', source) == [expected.split()] * 3


# A row that excludes an effect holds however the function comes to run the code that has it.
ROW = '''$runtime_checks
H:type = [g:(():>void)]
let gs:array<int64> = [1 2 3]
let n:int64 = 0
bad = ():>void => { BAD }
T = type of [id:int64
  $__drop__ = ():>void => { n = 1 }
]
S:type = [id:int64]
__as__ = (value:S):>string => { BAD
 return "x" }
gen = ():>generator<int64> => lazy {
  loop i in [0..2) { BAD
  i }
}
ap = (g:(():>void)):>void => { g() }
rec = (h:H):>void => { h.g() }
swapped = (g:(():>void)):>void => { g = @hold.g
 g() }
pick = ():>(():>void) => @hold.g
let hold:H = [@bad]
let cell:(():>void) = @bad
let many:array<(():>void)> = [@bad]
run = (h:H g:(():>void)):>void & no EFFECT => {
  WAY
  return
}
main = () => { run(hold @bad); printl(n) }
'''
ROW_EFFECTS = {'panics': '$runtime_assert(n =? 0)', 'mutates<n>': 'n += 1', 'allocates': 'gs = [loop i in [0..9) i]', 'blocks': 'print("x")'}


@pytest.mark.parametrize('way', [
    'BAD', 'bad()', 'let f = @bad; f()', 'let f = () => bad(); f()', 'let f = ():>void => { BAD }; f()', 'ap(@bad)',
    'defer bad()', 'defer { BAD }', 'loop v in gen() {}', 'let s = "{S[1]}"', 'hold.g()', 'cell()', 'h.g()', 'g()',
    'if many.length >? 0 { many[0]() }', 'ap(@hold.g)', 'ap(@g)', 'rec(h)', 'let f = pick(); f()', 'swapped(() => {})',
    'let f = () => g(); f()',
])
def test_row_excludes_an_effect_run_any_way(compiler, tmp_path, way):
    for effect, body in ROW_EFFECTS.items():
        built = build(compiler, tmp_path, 'row', ROW.replace('EFFECT', effect).replace('WAY', way).replace('BAD', body))
        assert built.returncode != 0 and "effect contract violation in 'run'" in built.stderr, (effect, built.stderr)


@pytest.mark.parametrize('run,call', [
    ('(i:int64):>int64 & no panics => twice(x => x // 2 i)', 'run(8)'),
    ('(i:int64):>int64 & no panics => kept(x => x // 4 i)', 'run(8)'),
    ('(i:int64):>int64 & no panics => { let t:int64 = 0; loop v in up(i) { t = v }; return t // 4 }', 'run(8)'),
    ('(g:(int64:>int64 & no panics)):>int64 & no panics => g(8)', 'run(x => x // 4)'),
    ('(i:int64):>int64 & no panics => { let ys = [4 2 i].sorted(key=x => 0 - (x // 2)).map(x => x // 2).filter(x => x >? 0); return if ys.length >? 2 {i // 4} else {0} }', 'run(8)'),
])
def test_row_without_panics_beside_values_that_may(compiler, tmp_path, run, call):
    source = f'''$runtime_checks
let xs:array<int64> = [5]
bad = (i:int64):>int64 => xs[i]
gen = (i:int64):>generator<int64> => lazy {{ xs[i] }}
up = (i:int64):>generator<int64> => lazy {{ i }}
twice = (g:(int64:>int64) x:int64):>int64 => g(g(x))
kept = (g:(int64:>int64) x:int64):>int64 => {{ let k = () => g(x); k() }}
run = {run}
main = () => {{ let k = @bad; printl(k(0)); loop v in gen(0) {{ printl(v) }}; printl({call}) }}
'''
    assert outputs(compiler, tmp_path, 'beside', source) == [['5', '5', '2']] * 3


# With no memory to reserve for its tasks' stacks, a race wrote through a missing group, and a
# body waiting on a task that never started waited forever.
NO_STACKS = '''
slow = ():>int64 | Canceled => { sleep(10ms) or_throw; 1 }
main = (app:BackgroundTasks) => {
    let r = race(@slow @slow)
    printl("race {r is? OutOfMemory}")
    let w = within(1s () => 3)
    printl("within {w is? OutOfMemory}")
    let c = channel<int64>(1)
    concurrent g {
        let a = spawn { c.send(4); 5 }
        let t = c.receive
        printl("receive {t is? Canceled}")
    }
    printl("spawn {a is? OutOfMemory}")
    parallel ( let x = 1 + 1
        let y = 2 + 2 )
    printl("parallel {x + y}")
}
'''


@pytest.mark.parametrize('limit, no', [(100 << 20, 'true'), (4 << 30, 'true'), (None, 'false')])
def test_tasks_without_memory_for_stacks(compiler, tmp_path, limit, no):
    built = build(compiler, tmp_path, 'stacks', NO_STACKS)
    assert built.returncode == 0, built.stderr
    ran = subprocess.run(['prlimit', f'--as={limit or "unlimited"}', str(tmp_path / 'stacks')], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout.split('\n')) == (0, [f'race {no}', f'within {no}', f'receive {no}', f'spawn {no}', 'parallel 6', '']), ran.stderr


# `sort`, `max` and their like are not asked about the checks they make themselves; the program's
# own `__lt__` they run was not asked about either, nor any contract it has on what it is given.
OPERATORS = '''
V:type = [v:array<int64>]
W:type = [w:V]
__lt__ = (a:LEFT b:RIGHT):>bool => { CHECKS a.v[0] <? b.v[0] }
__eq__ = (a:LEFT b:RIGHT):>bool => { CHECKS a.v[0] =? b.v[0] }
__add__ = (a:LEFT b:RIGHT):>V => { CHECKS V[[a.v[0] + b.v[0]]] }
run = (q:array<ELEMENT>):>void ROW => { let ys = q; WAY }
main = () => { run([V[[3]] V[[1]] V[[2]]]) }
'''.replace(' + b.v[0]', '')
OPERATOR_USES = [
    'ys.sort()', 'printl(q.sorted.length)', 'printl(max(q).v.length)', 'printl(min(q).v.length)', 'printl(q.argmax)',
    'printl([2 1].sorted(key=(x) => ys[0]).length)', 'printl(q.count(ys[0]))', 'printl(ys[0] in? q)',
    'printl(sum(q).v.length)', 'printl(q <? q)',
]


def operator_program(way, contract, checks='', row='', element='V'):
    left, right = (f'V<{x}.v.length >? 0>' if contract else 'V' for x in 'ab')
    return (OPERATORS.replace('LEFT', left).replace('RIGHT', right).replace('CHECKS', checks).replace('ROW', row)
            .replace('ELEMENT', element).replace('WAY', f'if ys.length >? 0 {{ {way} }}'))


@pytest.mark.parametrize('way', OPERATOR_USES)
def test_library_call_running_an_operator_that_may_panic(compiler, tmp_path, way):
    built = build(compiler, tmp_path, 'contract', operator_program(way, True))
    assert built.returncode != 0 and 'may panic' in built.stderr and 'the contract `__' in built.stderr, built.stderr
    built = build(compiler, tmp_path, 'row', operator_program(way, False, '$runtime_checks\n', '& no panics'))
    assert built.returncode != 0 and 'may panic' in built.stderr, built.stderr


@pytest.mark.parametrize('way', ['ys.sort(); printl(ys[0].v)', 'printl(max(q).v)', 'printl(q.sorted.length)'])
def test_library_call_running_an_operator_that_cannot_panic(compiler, tmp_path, way):
    source = '''
V:type = [v:array<int64>]
__lt__ = (a:V b:V):>bool => a.v.length <? b.v.length
run = (q:array<V>):>void & no panics => { let ys = q; if ys.length >? 0 { WAY } }
main = () => { run([V[[1 2]] V[[3]] V[[4 5 6]]]) }
'''.replace('WAY', way)
    expected = {'y': '[3]', 'm': '[456]', 's': '3'}['y' if 'ys.sort' in way else 'm' if 'max' in way else 's']
    assert [''.join(x) for x in outputs(compiler, tmp_path, 'total', source)] == [expected] * 3


# `argmax` and `argsort` of records run the program's `__lt__`, which was taken to write nothing.
@pytest.mark.parametrize('call', ['q.argmax', 'q.argmin', 'q.argsort.length'])
def test_order_of_records_may_write(compiler, tmp_path, call):
    source = '''
V:type = [v:int64]
let gs:array<int64> = [1 2 3]
LESS
run = (q:array<V>):>void => { if gs.length >? 2 { let at = CALL; printl(gs[2] + at) } }
main = () => { run([V[2] V[1]]) }
'''.replace('CALL', call)
    built = build(compiler, tmp_path, 'writes', source.replace('LESS', '__lt__ = (a:V b:V):>bool => { gs = []; a.v <? b.v }'))
    assert built.returncode != 0 and 'cannot prove' in built.stderr, built.stderr
    # (a sort of records by any order keeps nothing about a global: the test is made after it)
    fine = source.replace('LESS', '__lt__ = (a:V b:V):>bool => a.v <? b.v')
    if 'argsort' in call:
        fine = fine.replace('if gs.length >? 2 { let at = q.argsort.length; ', 'let at = q.argsort.length; if gs.length >? 2 { ')
    at = {'q.argmax': '3', 'q.argmin': '4', 'q.argsort.length': '5'}[call]
    assert outputs(compiler, tmp_path, 'reads', fine) == [[at]] * 3


# A function value read back from a record or an array may be any that was stored there: one put
# in by `push` or `extend`, or in a field of a record inside a record, was not counted.
STORES = {
    'push': ('let fs = [@ok]; fs.push(@FN)', 'fs[1]', 'if fs.length >? 1 '),
    'extend': ('let fs = [@ok]; fs.extend([@FN])', 'fs[1]', 'if fs.length >? 1 '),
    'push_in_loop': ('let fs = [@ok]; loop i in [0..2) { fs.push(@FN) }', 'fs[1]', 'if fs.length >? 1 '),
    'push_in_field': ('let n = N[1 R[@ok 2] [@ok]]; n.fs.push(@FN)', 'n.fs[1]', 'if n.fs.length >? 1 '),
    'pushed_record': ('let ns = [N[1 R[@ok 2] [@ok]]]; ns.push(N[1 R[@FN 2] [@ok]])', 'ns[1].r.f', ''),
    'inner_field': ('let n = N[1 R[@ok 2] [@ok]]; n.r.f = @FN', 'n.r.f', ''),
    'inner_field_copied': ('let n = N[1 R[@ok 2] [@ok]]; n.r.f = @FN; let r = n.r', 'r.f', ''),
    'second_field': ('let q = Q[@ok @ok]; q.b = @FN', 'q.b', ''),
    'element': ('let fs = [@ok @ok]; fs[1] = @FN', 'fs[1]', ''),
}


@pytest.mark.parametrize('name', STORES)
def test_function_value_stored_in_a_place(compiler, tmp_path, name):
    store, place, guard = STORES[name]
    source = f'''
let gs:array<int64> = [1 2]
R:type = [f:(():>int64) k:int64]
N:type = [k:int64 r:R fs:array<(():>int64)>]
Q:type = [a:(():>int64) b:(():>int64)]
hit = ():>int64 => {{ gs.clear(); 1 }}
ok = ():>int64 => 2
use = (f:(():>int64 & no_effects)):>void => {{ if gs.length >? 0 {{ let k = f(); printl(gs[0] + k) }} }}
main = () => {{ {store}; {guard}{{ use(@{place}) }} }}
'''
    built = build(compiler, tmp_path, 'hidden', source.replace('FN', 'hit'))
    assert built.returncode != 0 and 'effect' in built.stderr, built.stderr
    assert outputs(compiler, tmp_path, 'seen', source.replace('FN', 'ok')) == [['3']] * 3


def test_function_value_of_an_unpacked_name(compiler, tmp_path):
    source = '''
let gs:array<int64> = [1 2]
hit = ():>int64 => { gs.clear(); 1 }
ok = ():>int64 => 2
use = (f:(():>int64 & no_effects)):>void => { if gs.length >? 0 { let k = f(); printl(gs[0] + k) } }
main = () => { let [a b] = [@hit @ok]; if gs.length >? 5 { a = @ok }; use(@a) }
'''
    built = build(compiler, tmp_path, 'unpacked', source)
    assert built.returncode != 0 and 'effect' in built.stderr, built.stderr
