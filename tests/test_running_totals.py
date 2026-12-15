"""Narrowing in facts_ranges uses the private running_totals write index.
exact_lifecycle discards the index between compilation requests.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def rejects(compiler, tmp_path, source, subject='count'):
    path = tmp_path / 'total.dewy'
    path.write_text(source)
    process = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    assert process.returncode != 0, process.stdout
    assert f'cannot prove `{subject}` fits in int64' in process.stderr, process.stderr


@pytest.mark.parametrize('body', [
    'count += value',
    'count += 1; count += value',
    'let copy = count; count += 1; count = copy * 2 + 1',
    'let other = 0; [count other] = [value 1]',
    'change(@count)',
    'let update = @change; update(@count)',
    'let update = ($capture @count) => { count = value }; update()',
    'defer change(@count)',
    'later(count @count)',
    'loop _ in xs { count += 1 }',
    'count += 32769',
])
def test_counted_write_rejections(compiler, tmp_path, body):
    rejects(compiler, tmp_path, f'''change=(@n:int)=>{{ n=2^70 }}
later=(before:int @after:int)=>{{after=before*2}}
f=(xs:array<int> value:int):>int64=>{{
    let count=0
    loop x in xs {{ {body} }}
    count
}}
printl(f([1 2] 2^70))
''')


def test_extra_inclusive_visit_cannot_fit_a_strict_counter(compiler, tmp_path):
    rejects(compiler, tmp_path, """$no_assumed_bounds
f=(xs:array<int> choose:bool):>int64=>{
    let count=0
    loop i in [0..xs.length] { if choose {count+=1} else {count=1} }
    count
}
printl(f([] true))
""")


def test_scaled_count_needs_address_limit(compiler, tmp_path):
    rejects(compiler, tmp_path, '''$no_assumed_bounds
f=(xs:array<int>):>int64=>{
    let count=0
    loop x in xs { if x >? 0 { count+=2 } else { count=1 } }
    count
}
printl(f([1]))
''')


WRAP = '''f=(xs:array<string> width:int64):>int64=>{
    let words:array<string>=[]
    let total=0
    loop word in xs {
        if not words.is_empty and total + words.length + word.length >? width {
            words.clear()
            total=0
        }
        words.push(word)
        total+=word.length
    }
    total
}
printl(f(["abc" "x"] 2))
'''


@pytest.mark.parametrize('old,new', [
    ('total + words.length', 'width + words.length'),
    ('+ word.length >?', '+ 1 >?'),
    ('total=0\n        }', 'if width >? 4 { total=0 }\n        }'),
    ('total+=word.length', 'total+=word.length; words.clear()'),
    ('words.clear()', 'words.clear(); if width >? 4 { continue }'),
    ('words.push(word)', 'words.push(word); words.extend(words)'),
    ('words.push(word)', 'words.push(word); change(@words)'),
    ('words.push(word)', 'words.push(word); let f=@change; f(@words)'),
    ('total+=word.length', 'loop other in xs { total+=word.length }'),
    ('total+=word.length', 'total+=word.length; total+=word.length'),
    ('word.length >? width', 'word.length >? 2^70'),
    ('let words:array<string>=[]', ''),
])
def test_guarded_total_rejections(compiler, tmp_path, old, new):
    source = WRAP.replace(old, new)
    if not new:
        source = source.replace('loop word in xs {', 'loop word in xs { let words:array<string>=[]')
    rejects(compiler, tmp_path, 'change=(@a:array<string>)=>{a.clear()}\n' + source, 'total')


TOKENS = '''Token:type=[cost:int64 text:string]
tokens:array<Token>=[[10 "X"] [1 "I"]]
f=(input:string):>int64=>{
    let rest=input
    let count=0
    loop token in tokens {
        loop rest.startswith(token.text) {
            rest=rest.remove_prefix(token.text)
            count+=token.cost
        }
    }
    count
}
printl(f("XII"))
'''


@pytest.mark.parametrize('old,new', [
    ('[1 "I"]', '[1 ""]'),
    ('[10 "X"]', '[32769 "X"]'),
    ('rest.remove_prefix(token.text)', 'rest.remove_prefix("I")'),
    ('rest.startswith', 'input.startswith'),
    ('count+=token.cost', 'count+=token.cost; rest=input'),
    ('count+=token.cost', 'let copy=input; count+=token.cost; [rest copy]=[copy rest]'),
    ('count+=token.cost', 'count+=token.cost; change(@rest)'),
    ('count+=token.cost', 'count+=token.cost; let action=@change; action(@rest)'),
    ('count+=token.cost', 'count+=token.cost; defer change(@rest)'),
    ('count+=token.cost', 'count+=token.cost; later(rest @rest)'),
    ('count+=token.cost', 'count+=token.cost; let put=($capture @rest)=>{rest=input}; put()'),
    ('count+=token.cost', 'loop _ in tokens {count+=token.cost}'),
    ('loop token in tokens {', 'loop token in tokens { rest=input'),
    ('rest=rest.remove_prefix(token.text)', 'if token.cost >? 1 { rest=rest.remove_prefix(token.text) }'),
    ('printl(f("XII"))', 'mutate=()=>{tokens.push([9223372036854775807 "Z"])}\nmutate()\nprintl(f("ZZ"))'),
    ('printl(f("XII"))', 'tokens.extend(tokens)\ntokens[0]=[9223372036854775807 "Z"]\nprintl(f("ZZ"))'),
    ('printl(f("XII"))', 'loop @t in tokens { t.cost=9223372036854775807 }\nprintl(f("XX"))'),
    ('Token:type', '$no_assumed_bounds\nToken:type'),
])
def test_consumption_requires_stable_nonempty_tokens(compiler, tmp_path, old, new):
    helpers = 'change=(@text:string)=>{text="XII"}\nlater=(before:string @after:string)=>{after="{before}{before}"}\n'
    source = TOKENS.replace(old, new)
    if source.startswith('$no_assumed_bounds'):
        helpers = '$no_assumed_bounds\n' + helpers
        source = source.split('\n', 1)[1]
    rejects(compiler, tmp_path, helpers + source)


@pytest.mark.parametrize('template,subject,addition', [
    (WRAP, 'total', 'total+=word.length'),
    (TOKENS, 'count', 'count+=token.cost'),
])
@pytest.mark.parametrize('write', [
    'overwrite(@SUBJECT)',
    'let action=@overwrite; action(@SUBJECT)',
    'let action=($capture @SUBJECT)=>{SUBJECT=2^70}; action()',
    'let spare=2^70; [SUBJECT spare]=[spare SUBJECT]',
    'defer overwrite(@SUBJECT)',
    'later(SUBJECT @SUBJECT)',
    'let copy=SUBJECT; SUBJECT=copy+2^70',
])
def test_accumulator_cannot_be_replaced(template, subject, addition, write, compiler, tmp_path):
    helpers = 'overwrite=(@n:int)=>{n=2^70}\nlater=(x:int @n:int)=>{n=x+2^70}\n'
    source = template.replace(addition, addition + '; ' + write.replace('SUBJECT', subject))
    rejects(compiler, tmp_path, helpers + source, subject)


@pytest.mark.parametrize('directive', ['', '$no_assumed_bounds'])
def test_arbitrary_signed_word_is_not_a_bounded_step(compiler, tmp_path, directive):
    rejects(compiler, tmp_path, directive + """
f=(xs:array<int64>):>int64=>{
    let count=0
    loop x in xs {count+=x}
    count
}
printl(f([9223372036854775807 1]))
""")


# facts_slice_prep retains the allocation's normal edge. nd_contract_ops
# attaches its product to the dimensions evaluated on that edge.
SQUARE = '''mutate=(@a:int64 v:int64)=>{a=v}
later=(before:int64 @after:int64 v:int64)=>{after=v}
f=(dim:int64<(>=? 0)> next:int64<(>=? 0)> choose:bool):>int64=>{
    let n:int64=dim
    let grid=fill(1 n n)
    WRITE
    let cells=n*n
    cells
}
printl(f(3 4000000000 true))
'''


@pytest.mark.parametrize('write', [
    'n=next',
    'mutate(@n next)',
    'let set_it=@mutate; set_it(@n next)',
    'let set_it=($capture @n)=>{n=next}; set_it()',
    'let another=next; [n another]=[another n]',
    'if choose { defer mutate(@n next) }',
    'later(n @n next)',
    'let snapshot=n; n=next; if choose {n=snapshot}',
])
def test_allocation_bounds_evaluated_dimensions(compiler, tmp_path, write):
    rejects(compiler, tmp_path, SQUARE.replace('WRITE', write), 'cells')


@pytest.mark.parametrize('allocation', [
    'if choose { let grid=fill(1 n n) }',
    'let grid=fill(1 n 0)',
    'let grid=fill(1 n n 0)',
    'let grid=fill(1 next next)',
    'defer { let grid=fill(1 n n) }',
    'loop _ in [0..next) { let grid=fill(1 n n) }',
])
def test_missing_allocation_edge(compiler, tmp_path, allocation):
    source = SQUARE.replace('WRITE', '').replace('let grid=fill(1 n n)', allocation)
    rejects(compiler, tmp_path, source, 'cells')


@pytest.mark.parametrize('flags', [[], ['--release']])
def test_oversize_allocation_exits_before_narrowing(compiler, tmp_path, flags):
    path = tmp_path / 'exhaust.dewy'
    path.write_text(SQUARE.replace('WRITE', '').replace('f(3 4000000000 true)', 'f(4000000000 0 true)'))
    binary = tmp_path / 'exhaust'
    built = subprocess.run([compiler, 'build', path, *flags, '-o', binary], capture_output=True)
    assert built.returncode == 0, built.stderr
    proc = subprocess.run([binary], capture_output=True, timeout=patience(10))
    assert proc.returncode != 0 and b'out of memory' in proc.stderr, (proc.stdout, proc.stderr)


def test_rectangular_allocation_has_an_inclusive_endpoint(compiler, tmp_path):
    rejects(compiler, tmp_path, """$no_assumed_bounds
f=(h:int64<(>=? 0)> w:int64<(>=? 0)>):>int64=>{
    let grid=fill(1 h w)
    let cells=h*w+1
    cells
}
printl(f(2 3))
""", 'cells')


@pytest.mark.parametrize('change', [
    'loop @d in dims { d=next }',
    'dims.extend(dims); dims[0]=next',
])
def test_allocation_does_not_bound_replaced_element(compiler, tmp_path, change):
    source = SQUARE.replace('let grid=fill(1 n n)', 'let dims=[n]\n    let grid=fill(1 dims[0] dims[0])')
    source = source.replace('WRITE', change).replace('let cells=n*n', 'let side=dims[0]; let cells=side*side')
    rejects(compiler, tmp_path, source, 'cells')


def test_allocation_does_not_bound_global_after_call(compiler, tmp_path):
    rejects(compiler, tmp_path, """side:int64=1
change=(next:int64)=>{side=next}
f=(n:int64<(>=? 0)> next:int64<(>=? 0)>):>int64=>{
    side=n
    let grid=fill(1 side side)
    change(next)
    let cells=side*side
    cells
}
printl(f(3 4000000000))
""", 'cells')
