"""Narrowing in facts_ranges uses the private running_totals write index.
exact_lifecycle discards the index between compilation requests.
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


def rejects(compiler, tmp_path, source, subject='count'):
    path = tmp_path / 'total.dewy'
    path.write_text(source)
    process = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=30)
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
