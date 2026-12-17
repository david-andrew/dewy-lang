"""parser_loops.dewy guards the steps that intrinsic_expressions.dewy types as char."""
import subprocess
from textwrap import indent

import pytest

from tests.support import compiler, patience  # noqa: F401


# A saved copy of a cursor value is an ordinary string. Replacing it with
# two graphemes must invalidate its length fact however the write happens.
WRITES = {
    'unchanged': '',
    'borrow': 'let other = @x\nother = "ab"',
    'private_capture': 'let f = ($capture x):>string => { x = "ab"; x }\nx = f()',
    'shared_capture': 'let f = ($capture @x):>void => { x = "ab" }\nf()',
    'function_value': 'let f:<(@v:string):>void> = @replace_pair\nf(@x)',
    'unpack': 'let y = 7\n[x y] = ["ab" 8]',
    'callee': 'replace_pair(@x)',
    'defer': 'if true { defer x = "ab" }',
    'place_loop': 'let xs = ["ab"]\nloop @v in xs { x = v }',
    'copy_between_writes': 'x = "a"\nlet copy = x\nx = "{copy}b"',
    'self_extend': 'let xs = ["a"]\nxs.extend(xs)\nx = xs.join("")',
    'later_argument': 'use(x @x)',
    'global_call': 'let ignored = write_global()',
}


@pytest.mark.parametrize('path', WRITES)
def test_zip_text_char_writes(compiler, tmp_path, path):
    setup = 'let x:string = c' if path != 'global_call' else 'x = c'
    glob = '' if path != 'global_call' else 'let x = "ok"\nwrite_global = ():>int => { x = "ab"; 1 }'
    p = tmp_path / 'writes.dewy'
    p.write_text(f'''{glob}
one = (v:char) => v
replace_pair = (@v:string) => {{ v = "ab" }}
use = (old:string @v:string) => {{ v = "{{old}}b" }}
check = (s:string t:string) => {{
    loop c in s and d in t {{
        {setup}
        let before = one(x)
{indent(WRITES[path], '        ')}
        let after = one(x)
        printl([before after d])
    }}
}}
check("a" "b")
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    if path == 'unchanged':
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0 and 'error:' in result.stderr, result.stderr
        assert 'let after = one(x)' in result.stderr, result.stderr


@pytest.mark.parametrize('source', ['[]', '["ab"]'])
def test_zip_text_char_array_partner(compiler, tmp_path, source):
    p = tmp_path / 'other.dewy'
    p.write_text(f'''one = (v:char) => v
check = (items:array<string>) => {{
    loop c in "tea" and word in items {{ printl(one(word)) }}
}}
check({source})
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode != 0 and 'word.length' in result.stderr, result.stderr


def test_zip_text_char_inclusive_partner(compiler, tmp_path):
    p = tmp_path / 'inclusive.dewy'
    p.write_text('''read = (items:array<int> s:string) => {
    loop i in [0..items.length] and c in s { printl([items[i] c]) }
}
read([] "a")
''')
    result = subprocess.run([compiler, 'check', p], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode != 0 and 'cannot prove index' in result.stderr, result.stderr
