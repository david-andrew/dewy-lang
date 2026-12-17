"""facts_maps checks membership before every push as well as the popped key."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', [
    'stack.push("!")', 'stack.extend(["!"])', 'stack.insert("!" 0)',
    'if not stack.is_empty { stack[0] = "!" }',
    'let a = @stack; a.push("!")', 'bad(@stack)', 'late(c @stack)',
    'let f = @bad; f(@stack)', 'let f = ($capture @stack) => { stack.push("!") }; f()',
    'defer bad(@stack)', 'let copy = stack; copy.push("!"); stack = copy',
    'let extra = ["!"]; [stack extra] = [extra stack]',
    'loop @x in stack { x = "!" }', 'stack.push("!"); stack.extend(stack)',
    'table.clear()', 'let a = @table; a.clear()', 'erase(@table)',
    'let f = @erase; f(@table)', 'let f = ($capture @table) => { table.clear() }; f()',
    'defer erase(@table)', 'let empty:Table = []; [table empty] = [empty table]',
    'let copy = table; copy.clear(); table = copy',
    'let tables = [table]; loop @v in tables { erase(@v) }; table = tables[0]',
    'let tables:array<Table> = [[]]; tables.extend(tables); table = tables[1]',
    'global', 'wrong key', 'initial', 'empty', 'inclusive', 'negative guard', 'pop write',
])
def test_stack_write(compiler, tmp_path, write):
    init, arr, test, push, after = 'let table:Table = ["(" -> ")"]', '[]', 'c in? table', 'c', ''
    if write == 'global':
        init, write = 'table = ["(" -> ")"]', 'mutate()'
    elif write == 'wrong key':
        push, write = '"!"', ''
    elif write == 'initial':
        arr, write = '["!"]', ''
    elif write == 'empty':
        write = 'let xs:array<string> = []; stack.push(xs.get(0) ?? "!")'
    elif write == 'inclusive':
        test, write = 'c =? "!" and line.length <=? 2', ''
    elif write == 'negative guard':
        test, write = 'c not in? table', ''
    elif write == 'pop write':
        after, write = 'top = "!"', ''
    rejected(compiler, tmp_path, f'''
Table:type = dict<string string>
let table:Table = []
mutate = ():>void => {{ table.clear() }}
erase = (@v:Table):>void => {{ v.clear() }}
bad = (@v:array<string>):>void => {{ v.push("!") }}
late = (_:string @v:array<string>):>void => {{ bad(@v) }}
read = (line:string) => {{
    {init}
    let stack:array<string> = {arr}
    loop c in line {{
        if {test} {{
            stack.push({push})
            {write}
        }} else if not stack.is_empty {{
            let top = stack.pop()
            {after}
            printl(table[top])
        }}
    }}
}}
read("()")
''', 'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('write', [
    'stack[0].op = "!"', 'stack[0] = Frame["!" []]',
    'let p = @stack[0]; p.op = "!"', 'let a = @stack[0]; change(@a.op)',
    'loop @f in stack { f.op = "!" }', 'change(@stack[0].op)',
    'let f = ($capture @stack) => { if not stack.is_empty { stack[0].op = "!" } }; f()',
    'frame.op = "!"', 'other field', 'global',
])
def test_stack_field(compiler, tmp_path, write):
    field, after, extra = 'c', '', ''
    if write == 'other field':
        field, write = '"!"', 'stack[0].children.push(c)'
    elif write == 'global':
        write, extra = 'mutate()', 'mutate = () => { closing.clear() }'
    elif write == 'frame.op = "!"':
        after, write = 'frame.op = "!"', ''
    rejected(compiler, tmp_path, f'''
Frame:type = [op:string children:array<string>]
closing = ["(" -> ")"]
{extra}
change = (@op:string) => {{ op = "!" }}
read = (line:string) => {{
    let stack:array<Frame> = []
    loop c in line {{
        if c in? closing {{
            stack.push(Frame[{field} []])
            if not stack.is_empty {{ {write} }}
        }} else if not stack.is_empty {{
            let frame = stack.pop()
            {after}
            printl(closing[frame.op])
        }}
    }}
}}
read("()")
''', 'cannot prove the key is in the dictionary')
