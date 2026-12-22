"""Guards and inferred relationships belong to the values that established them."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.test_soft_runtime_preconditions import obligations
from tests.waiting import patience


MODULE_COUNTS = '''
fill_in = (n:int):>dict<int int> => [n -> 3 2 -> 5 3 -> 4]
let counts = fill_in(1)
let other = fill_in(5)
empty = (@d:dict<int int>):>void => d.clear()
wipe = ():>void => counts.clear()
flag = ():>bool => { counts.clear(); false }
'''


def check_case(compiler, tmp_path, source, expected, diagnostic):
    if expected is None:
        rejected(compiler, tmp_path, source, diagnostic)
        return
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    out = tmp_path / 'main'
    build = subprocess.run([compiler, 'build', path, '-o', out], capture_output=True,
                           text=True, timeout=patience(60))
    assert build.returncode == 0, build.stderr + build.stdout
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stderr
    assert run.stdout == expected + '\n'


@pytest.mark.parametrize('write, expected', [
    ('xs[i] += 2', '22'),
    ('let saved = xs; saved.clear()', '20'),
    ('let cursor = @i; cursor = xs.length', None),
    ('if flag { empty(@xs) }', None),
    ('[i j] = [j i]', None),
])
def test_local_index(compiler, tmp_path, write, expected):
    source = f'''
empty = (@a:array<int>):>void => a.clear()
read = (xs:array<int> i:int j:int flag:bool):>int => {{
    if i <? 0 or i >=? xs.length return 0
    {write}
    xs[i]
}}
printl(read([10 20] 1 2 true))
'''
    check_case(compiler, tmp_path, source, expected, 'in bounds: `xs[i]`')


@pytest.mark.parametrize('write, expected', [
    ('if flip { xs.swap(0 1) }', '42'),
    ('if flip { let copy = xs; copy.push(7) }', '42'),
    ('if flip { let alias = @xs; alias.clear() }', None),
    ('if flip { grow(@xs) }', None),
    ('if flip { xs = [4] } else { xs[0] = 4 }', None),
])
def test_unpack_after_branch(compiler, tmp_path, write, expected):
    source = f'''
grow = (@a:array<int>):>void => a.push(0)
pair = (xs:array<int> flip:bool):>int => {{
    if xs.length not=? 2 return 0
    {write}
    let [a b] = xs
    a + b
}}
printl(pair([20 22] true))
'''
    check_case(compiler, tmp_path, source, expected, 'cannot prove the length (unpacking requires exactly 2 elements)')


@pytest.mark.parametrize('write, expected', [
    ('ids[key] = pos', '1'),
    ('ids[key] = 0', '0'),
    ('ids[key] = parent.length', None),
    ('ids[key] = pos; ids[key] = pos + 1', None),
])
def test_record_map_indexes_parent(compiler, tmp_path, write, expected):
    source = f'''
Forest:type = [
    ids:dict<string int64> = []
    parent:array<int64> = []
    add = (key:string):>void => {{
        let pos = parent.length
        parent.push(pos)
        {write}
    }}
    root = (key:string):>int64 => {{
        let i = ids.get(key) ?? return -1
        parent[parent[i]]
    }}
]
main = () => {{
    let f = Forest[]
    f.add("a")
    f.add("b")
    printl(f.root("b"))
}}
'''
    check_case(compiler, tmp_path, source, expected, 'in bounds: `parent[')


@pytest.mark.parametrize('write, expected', [
    ('pending.push(next)', '33'),
    ('pending.push(cur)', '30'),
    ('pending.push(nodes.length)', None),
    ('pending.push(next); if n =? 1 { nodes.clear() }', None),
])
def test_growing_arena(compiler, tmp_path, write, expected):
    source = f'''
main = () => {{
    let nodes = [10]
    let pending:array<int> = [0]
    let total = 0
    loop n in [0..3) {{
        let cur = pending[pending.length - 1]
        total += nodes[cur]
        let next = nodes.length
        nodes.push(nodes[cur] + 1)
        {write}
    }}
    printl(total)
}}
'''
    check_case(compiler, tmp_path, source, expected, 'in bounds: `nodes[cur]`')


@pytest.mark.parametrize('write, expected', [
    ('weights["extra"] = 7', '6'),
    ('let copy = weights; copy.clear()', '6'),
    ('names["extra"] = 7', None),
    ('let alias = @weights; alias.clear()', None),
    ('erase(@weights)', None),
])
def test_parallel_keys(compiler, tmp_path, write, expected):
    source = f'''
erase = (@d:dict<string int>):>void => d.clear()
main = () => {{
    let names:dict<string int> = []
    let weights:dict<string int> = []
    loop s in ["a" "bb" "a"] {{
        let k = s
        names[k] = 1
        weights[k] = k.length * 2
    }}
    {write}
    let total = 0
    loop k in names.keys {{ total += weights[k] }}
    printl(total)
}}
'''
    check_case(compiler, tmp_path, source, expected, 'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('write, expected', [
    ('counts[99] = 8', '5'),
    ('let copy = routes; copy["c"] = 99', '5'),
    ('routes["a"] = 99', None),
    ('let alias = @counts; alias.clear()', None),
    ('erase(@counts)', None),
])
def test_values_are_keys(compiler, tmp_path, write, expected):
    source = f'''
erase = (@d:dict<int int>):>void => d.clear()
main = () => {{
    let routes:dict<string int> = []
    let counts:dict<int int> = []
    loop k in ["a" "bb" "c"] {{
        let dest = int(k.length)
        routes[k] = dest
        counts[dest] = (counts.get(dest) ?? 0) + 1
    }}
    {write}
    let total = 0
    loop [k v] in routes {{ total += counts[v] }}
    printl(total)
}}
'''
    check_case(compiler, tmp_path, source, expected, 'cannot prove the key is in the dictionary')


def test_parallel_keys_from_loop_binding(compiler, tmp_path):
    # Both stores use the same iteration value, even without a separate local.
    source = '''
main = () => {
    let a:dict<string int> = []
    let b:dict<string int> = []
    loop k in ["x" "y"] {
        a[k] = 1
        b[k] = 2
    }
    loop k in a.keys { printl(b[k]) }
}
'''
    check_case(compiler, tmp_path, source, '2\n2', '')


@pytest.mark.parametrize('write, expected', [
    ('let saved = i; print(saved)', '122'),
    ('let copy = i; copy = 2', '22'),
    ('let ref = @i; ref = 2', None),
    ('overwrite(@i)', None),
    ('let change = ($capture @i) => { i = -1 }; change()', None),
])
def test_validated_argument(compiler, tmp_path, write, expected):
    source = f'''
Invalid:type = type of error
validate = (n:int):>void | Invalid => {{
    if n <? 0 or n >=? 2 return Invalid
}}
overwrite = (@n:int):>void => {{ n = 2 }}
lookup = (i:int):>int | Invalid => {{
    validate(i) or_throw
    {write}
    let xs = [20 22]
    xs[i]
}}
printl(lookup(1) ?? 0)
'''
    check_case(compiler, tmp_path, source, expected, 'in bounds: `xs[i]`')


@pytest.mark.parametrize('write, expected', [
    ('let copy = x; reset(@copy)', '3/4'),
    ('let copy = x; x = copy', '3/4'),
    ('reset(@x)', None),
    ('let alias = @x; alias = 1/2', None),
    ('let lower = ($capture @x) => { x = 0 }; lower()', None),
])
def test_rational_order(compiler, tmp_path, write, expected):
    source = f'''
reset = (@q:rational):>void => {{ q = 1/3 }}
above = (q:rational<(>? 1/2)>):>rational => q
f = (x:rational):>rational => {{
    if x >? 2/3 {{
        {write}
        return above(x)
    }}
    return 0
}}
printl(f(3/4))
'''
    check_case(compiler, tmp_path, source, expected, 'refinement')


@pytest.mark.parametrize('write, expected', [
    ('out.push(n)', '21'),
    ('if work.length >=? 2 { work.swap(0 1) }', '10'),
    ('work.clear()', None),
    ('work = [7]', None),
])
def test_recursive_capture_length(compiler, tmp_path, write, expected):
    source = f'''
main = () => {{
    let work = [10 20]
    let out:array<int> = []
    visit = ($capture @work $capture @out n:int):>void => {{
        if n =? 0 {{
            {write}
            return
        }}
        visit(n - 1)
    }}
    visit(2)
    printl(work[1] + out.length)
}}
'''
    check_case(compiler, tmp_path, source, expected, 'in bounds: `work[1]`')


# This rule only removes entries from the obligation report. The build still
# checks every store, so a lost bound must leave a check in the report.
@pytest.mark.parametrize('write, expected', [
    ('let saved = digit; print(saved)', '444'),
    ('let copy = digit; copy = 0', '44'),
    ('digit = int64.max', None),
    ('let alias = @digit; alias = int64.max', None),
    ('replace(@digit)', None),
])
def test_global_update_argument(compiler, tmp_path, write, expected):
    source = f'''$runtime_checks
let trace:int64 = 4
replace = (@x:int64):>void => {{ x = int64.max }}
append = (digit:int64):>void => {{
    {write}
    trace = trace * 10 + digit
}}
main = () => {{
    append(4)
    printl(trace)
}}
'''
    sites = obligations(compiler, tmp_path, source)
    if expected is None:
        assert any('trace' in site and 'digit' in site for site in sites), sites
    else:
        assert sites == []
        check_case(compiler, tmp_path, source, expected, '')


@pytest.mark.parametrize('write, expected', [
    ('', '-1'),
    ('let copy = @other; copy = 5', '-1'),
    ('s = 5', None),
    ('five(@s)', None),
    ('let a = @s; a = 5', None),
    ('global = 5', None),
    ('touch()', None),
    ('loop i in [0..2) { s = 5 }', None),
    ('loop i in [0..2) { loop j in [0..2) { five(@s) } }', None),
    ('if other >? 3 { s = 5 }', None),
])
def test_refuted_branch(compiler, tmp_path, write, expected):
    subject = 'global' if 'global' in write or 'touch' in write else 's'
    source = f'''
let global:int64 = -1
five = (@x:int64):>void => {{x = 5}}
touch = ():>void => {{global = 5}}
read = (n:int64 m:int64):>void => {{
    let s = n
    let other = m
    if {subject} <? 0 {{
        {write}
        if {subject} >=? 0 {{
            let v:uint64 = {subject} - 10
            printl(v)
        }}
    }}
    printl(s)
}}
main = () => read(-1 4)
'''
    check_case(compiler, tmp_path, source, expected, 'fits in uint64')


def test_refuted_branch_revives_in_a_loop(compiler, tmp_path):
    source = '''
read = (n:int64):>void => {
    let s = n
    if s <? 0 {
        loop i in [0..3) {
            if s >=? 0 {
                let v:uint64 = s - 10
                printl(v)
            }
            s = 3
        }
    }
}
main = () => read(-1)
'''
    check_case(compiler, tmp_path, source, None, 'fits in uint64')


# The module dictionary a key callback reads by name must be the one whose keys it walks,
# from the keys' reading to the last call of the callback.
@pytest.mark.parametrize('between', [
    'counts.clear()', 'counts = fill_in(2)', 'counts.remove(1);', 'empty(@counts)', 'wipe()',
    'let a = @counts; a.clear()',
    'let w = () => counts.clear(); w()',
    'if true {\n defer { wipe() }\n printl(1)\n }',
    'loop i in [0..2) { counts.clear() }',
    'loop i in [0..2) { loop j in [0..2) { wipe() } }',
    'if ks.length >? 2 { ks = other.keys }',
    'ks.push(9)',
])
def test_module_dictionary_key_callback(compiler, tmp_path, between):
    source = f'''{MODULE_COUNTS}
main = () => {{
    let ks = counts.keys
    {between}
    printl(ks.sorted(key=k => counts[k]))
}}
'''
    check_case(compiler, tmp_path, source, None, 'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('call', [
    'counts.keys.sorted(key=k => { let v = counts[k]; counts.clear(); v })',
    'counts.keys.sorted(key=k => { let v = counts[k]; wipe(); v })',
    'counts.keys.sorted(key=k => { let v = counts[k]; empty(@counts); v })',
    'counts.keys.sorted(key=k => { let v = counts[k]; let a = @counts; a.clear(); v })',
    'counts.keys.sorted(key=k => { let v = counts[k]; let w = () => counts.clear(); w(); v })',
    'counts.keys.sorted(key=k => {\n defer wipe()\n counts[k]\n})',
    'counts.keys.sorted(key=k => counts[k] reverse=flag())',
    'counts.keys.sorted(key=k => counts[k + 1])',
    'counts.keys.sorted(key=k => other[k])',
    'other.keys.sorted(key=k => counts[k])',
])
@pytest.mark.parametrize('where', ['module', 'main'])
def test_module_dictionary_callback_writes(compiler, tmp_path, call, where):
    body = f'printl({call})'
    if where == 'main':
        body = f'main = () => {{ {body} }}'
    check_case(compiler, tmp_path, MODULE_COUNTS + body + '\n', None,
               'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('write', ['counts.clear()', 'wipe()', 'empty(@counts)'])
@pytest.mark.parametrize('loop', ['loop i in [0..2)', 'loop i in [0..2) { loop j in [0..2)'])
def test_module_dictionary_callback_later_pass(compiler, tmp_path, write, loop):
    source = f'''{MODULE_COUNTS}
ks = counts.keys
{loop} {{
    printl(ks.sorted(key=k => counts[k]))
    {write}
}}{' }' if loop.count('loop') == 2 else ''}
'''
    check_case(compiler, tmp_path, source, None, 'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('body', [
    'f = (d:dict<int int>) => printl(d.keys.sorted(key=k => counts[k]))\nf(counts)\nf([1 -> 1])',
    'f = (@d:dict<int int>) => { let ks = counts.keys; d.clear(); printl(ks.sorted(key=k => counts[k])) }\nf(@counts)',
    'f = (@d:dict<int int>) => { let ks = d.keys; wipe(); printl(ks.sorted(key=k => counts[k])) }\nf(@counts)',
])
def test_module_dictionary_callback_parameter(compiler, tmp_path, body):
    check_case(compiler, tmp_path, MODULE_COUNTS + body + '\n', None,
               'cannot prove the key is in the dictionary')
