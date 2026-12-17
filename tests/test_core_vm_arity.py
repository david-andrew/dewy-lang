"""facts_capture ties literal membership and integer choices to evaluated IDs.
proof_ops activates the two implications in dependency order.
"""
import re

import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


WRITES = [
    'x = bad', 'let p = @x; p = bad', 'replace(@x)', 'late(x @x)',
    'let f = @replace; f(@x)', 'let f = ($capture @x) => { x = bad }; f()',
    'let f = ($capture x) => { x = bad; x }; x = f()',
    'if words.length >=? 0 { defer replace(@x) }', 'let other = bad; [x other] = [other x]',
    'let copy = x; copy = bad; x = copy', 'let a = [x]; loop @item in a { item = bad }; x = a[0]',
    'let a = [x]; a.extend(a); a[1] = bad; x = a[1]', 'global',
]


@pytest.mark.parametrize('subject,ty,bad', [
    ('opcode', 'string', '"push"'), ('flag', 'bool', 'true'),
    ('arity', 'int', '1'), ('words', 'array<string>', '["bad"]'),
])
@pytest.mark.parametrize('write', WRITES)
def test_stale_inputs(compiler, tmp_path, subject, ty, bad, write):
    source = f'''Value:type = {ty}
let {subject}:Value = {bad}
hidden = ():>void => {{ {subject} = {bad} }}
replace = (@v:Value) => {{ v = {bad} }}
late = (_old:Value @v:Value) => replace(@v)
inspect = (op:string items:array<string>) => {{
    let opcode = op
    let words = items
    let flag = opcode in? ["push" "jmp"]
    let arity = if flag {{2}} else {{1}}
    # before
    if words.length not=? arity return
    # after
    if opcode =? "push" {{ printl(words[1]) }}
}}
inspect("dup" ["dup"])
'''
    if subject == 'flag':
        source = source.replace('if opcode =? "push"', 'if flag')
    elif subject in ('arity', 'words'):
        source = source.replace('inspect("dup" ["dup"])',
                                'inspect("push" ["push"])' if subject == 'arity' else 'inspect("push" ["push" "x"])')
    if write == 'global':
        source = source.replace(f'    let {subject} =', f'    {subject} =')
        write = 'hidden()'
    write = re.sub(r'\bx\b', subject, write).replace('bad', bad)
    rejected(compiler, tmp_path, source.replace('# before' if subject == 'arity' else '# after', write),
             'words.length >? 1')


@pytest.mark.parametrize('test,choice,guard,branch', [
    ('op in? ["jmp"]', 'if flag {2} else {1}', 'not=?', 'op =? "push"'),
    ('op not in? ["push"]', 'if flag {2} else {1}', 'not=?', 'op =? "push"'),
    ('op in? ["push"]', 'if flag {1} else {2}', 'not=?', 'op =? "push"'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'op not=? "push"'),
    ('op in? ["push"]', 'if flag {2} else {1}', '>?', 'op =? "push"'),
    ('op in? ["push"]', 'if flag {2} else {1}', '>=?', 'op =? "push"'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'op =? "push" or op =? "dup"'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'other =? "push"'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'other =? op'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'not flag'),
    ('op in? ["push"]', 'if flag {2} else {1}', 'not=?', 'op =? "Push"'),
])
def test_unsupported_implications(compiler, tmp_path, test, choice, guard, branch):
    rejected(compiler, tmp_path, f'''inspect = (op:string other:string words:array<string>) => {{
    let flag = {test}
    let arity = {choice}
    if words.length {guard} arity return
    if {branch} {{ printl(words[1]) }}
}}
inspect("dup" "push" [])
''', 'words.length >? 1')
