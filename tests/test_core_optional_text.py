"""facts_capture copies a length only for the evaluated present payload."""
from textwrap import indent

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.test_zip_text_char import WRITES


@pytest.mark.parametrize('path', [k for k in WRITES if k != 'unchanged'] + [
    'empty', 'inclusive', 'fallback', 'second arm', 'loop', 'shadow',
])
def test_optional_payload(compiler, tmp_path, path):
    setup = 'let x:string | none = c'
    glob = ''
    write = WRITES.get(path, '')
    if path == 'global_call':
        glob = 'let x:string | none = none\nwrite_global = ():>int => { x = "ab"; 1 }'
        setup = 'x = c'
    elif path == 'function_value':
        write = 'let f = @replace_pair\nf(@x)'
    elif path == 'private_capture':
        write = 'let f = ($capture x):>string | none => { x = "ab"; x }\nx = f()'
    elif path == 'empty':
        write = 'let xs:array<string> = []; x = xs.get(0) ?? ""'
    elif path == 'inclusive':
        write = 'loop i in [0..t.length] { if i =? t.length { x = "ab" } }'
    elif path == 'fallback':
        write = 'x = c ?? "ab"'
    elif path == 'second arm':
        setup = 'let x = if t.length >? 1 {"ab"} else {c}'
    elif path == 'loop':
        write = 'loop t.length >? 1 { x = "ab"; break }'
    elif path == 'shadow':
        write = 'let old = x; x = "ab"; if old =? none continue'
    rejected(compiler, tmp_path, f'''{glob}
one = (v:char) => v
replace_pair = (@v:string | none) => {{ v = "ab" }}
use = (_old:string | none @v:string | none) => {{ v = "ab" }}
check = (s:string t:string) => {{
    loop c in s or d in t {{
        {setup}
{indent(write, '        ')}
        if x not=? none {{ printl(one(x)) }}
    }}
}}
check("a" "bc")
''', 'refinement')


@pytest.mark.parametrize('items', ['[]', '["ab"]'])
def test_no_assumption_on_array_iterator(compiler, tmp_path, items):
    rejected(compiler, tmp_path, f'''one = (v:char) => v
check = (xs:array<string>) => {{
    loop x in xs or c in "a" {{
        if x not=? none {{ printl(one(x)) }}
    }}
}}
check({items})
''', 'refinement')
