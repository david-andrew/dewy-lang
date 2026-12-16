"""Check the write paths excluded by facts_pushes and facts_slice_prep."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def reject(compiler, tmp_path, source, access):
    path = tmp_path / 'write.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', path], text=True, capture_output=True,
                            timeout=patience(30))
    output = result.stdout + result.stderr
    assert result.returncode != 0 and f'`{access}` needs' in output, output


# The bad value must never inherit the good push's guard. Exercise both
# private queues and indexed rows through the same mutations.
@pytest.mark.parametrize('nested', [False, True])
@pytest.mark.parametrize('write', [
    'q.push(2)',
    'q[0] = 2',
    'poison(@q)',
    'let fn = @poison; fn(@q)',
    'let change = ($capture @items) => { q.push(2) }; change()',
    'defer q.push(2)',
    'loop @x in q { x = 2 }',
    'let copy = q; copy.push(2); q = copy',
    'q.push(2); q.extend(q)',
    'later(0 @q)',
    'let z = 1; [items z] = [bad 3]',
])
def test_invalidated_push(compiler, tmp_path, nested, write):
    init = 'array<array<int64>> = fill([] 1)' if nested else 'array<int64> = []'
    queue = 'items[0]' if nested else 'items'
    bad = "array<array<int64>> = [[2]]" if nested else "array<int64> = [2]"
    read = 'loop v in items { printl(dst[v]) }'
    if nested:
        read = 'loop row in items { loop v in row { printl(dst[v]) } }'
    if nested and write.startswith("loop @"):
        write = "loop @row in items { row = [2] }"
    write = write.replace('q', queue).replace('; ', '\n        ')
    setup = f"let bad:{bad}" if "bad" in write else ""
    guard = "if items.length =? 0 continue" if nested else ""
    reject(compiler, tmp_path, f'''
poison = (@a:array<int64>):>void => {{ a.push(2) }}
later = (_:int64 @a:array<int64>):>void => {{ poison(@a) }}
main = () => {{
    let items:{init}
    {setup}
    let dst:array<int64> = [1 2]
    loop i in [0..2) {{
        {guard}
        {queue}.push(i)
        {write}
    }}
    {read}
}}
''', 'dst[v]')


@pytest.mark.parametrize('seed, bound, size', [
    ('[2]', '<?', 2), ('[]', '<=?', 2), ('[]', '<=?', 0),
])
def test_entry_and_endpoints(compiler, tmp_path, seed, bound, size):
    reject(compiler, tmp_path, f'''
main = () => {{
    let items:array<int64> = {seed}
    let dst:array<int64> = fill(0 {size})
    loop i in [0..3) {{
        if i {bound} dst.length items.push(i)
    }}
    loop v in items {{ printl(dst[v]) }}
}}
''', 'dst[v]')


def test_global_call(compiler, tmp_path):
    reject(compiler, tmp_path, '''
let items:array<int64> = []
change = ():>void => { items.push(2) }
main = () => {
    let dst:array<int64> = [1 2]
    loop i in [0..2) { items.push(i); change() }
    loop v in items { printl(dst[v]) }
}
''', 'dst[v]')
