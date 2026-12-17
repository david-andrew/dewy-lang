"""facts_maps checks every source of heap elements and every loss of a key."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', [
    'best.clear()', 'let old = best.pop(k)', 'best = []', 'erase(@best)',
    'let a = @best; a.clear()', 'let f = @erase; f(@best)', 'last(k @best)',
    'let f = ($capture @best) => { best.clear() }; f()', 'defer erase(@best)',
    'let tmp = best; tmp.clear(); best = tmp', 'let empty:Table = []; [best empty] = [empty best]',
    'let tables = [best]; loop @v in tables { erase(@v) }; best = tables[0]',
    'let xs:array<Table> = [[]]; xs.extend(xs); best = xs[1]',
    'q.push(k+1 0)', 'q.items.push(k+1)', 'q.items.extend(q.items); q.items.push(k+1)',
    'q.items[0] = k+1', 'let a = @q; a.push(k+1 0)', 'sneak(@q)', 'late(k @q)',
    'let f = @sneak; f(@q)', 'let f = ($capture @q) => { q.push(99 0) }; f()',
    'defer sneak(@q)', 'let copy = q; copy.push(99 0); q = copy',
    'let other = Heap<int>[]; other.push(99 0); [q other] = [other q]',
    'let queues = [q]; loop @v in queues { sneak(@v) }; q = queues[0]',
    'global', 'missing', 'inclusive', 'overwritten', 'empty', 'wrong', 'reversed',
])
def test_heap_write(compiler, tmp_path, write):
    init, store, push, after = 'let best:Table = []', 'best[k] = k', 'q.push(k float64(k))', ''
    if write == 'global':
        init, write = 'best = []', 'mutate()'
    elif write == 'missing':
        store, write = 'if k >? 0 { best[k] = k }', ''
    elif write == 'inclusive':
        store, write = 'if k <? 3 { best[k] = k }', 'if k <=? 3 { q.push(k 0) }'
    elif write == 'overwritten':
        write, after = '', 'k += 1'
    elif write == 'empty':
        write = 'let xs:array<int> = []; q.push(xs.get(0) ?? 99 0)'
    elif write == 'wrong':
        push, write = 'q.push(k+1 0)', ''
    elif write == 'reversed':
        store, push, write = push, 'if k >? 1 { best[k] = k }', ''
    elif write == 'q.items[0] = k+1':
        write = 'if q.items.length >? 0 { q.items[0] = k+1 }'
    rejected(compiler, tmp_path, f'''
Table:type = dict<int int>
let best:Table = []
mutate = ():>void => {{ best.clear() }}
erase = (@v:Table):>void => {{ v.clear() }}
last = (_:int @v:Table):>void => {{ erase(@v) }}
sneak = (@q:Heap<int>):>void => {{ q.push(99 0) }}
late = (_:int @q:Heap<int>):>void => {{ sneak(@q) }}
visit = (keys:iterable<int>) => {{
    let q = Heap<int>[]
    {init}
    loop k in keys {{
        {store}
        {push}
        {write}
    }}
    loop q.length >? 0 {{
        let k = q.pop()
        {after}
        printl(best[k])
    }}
}}
visit([0 1])
''', 'cannot prove the key is in the dictionary')


@pytest.mark.parametrize('change', [
    'let start = 1', 'q.push(Node[2 start+1] 0)', 'node.key = 9', 'k += 1', 'best.clear()',
])
def test_heap_field(compiler, tmp_path, change):
    init, push, edit, after = 'let start = 0', 'q.push(Node[2 start] 0)', '', ''
    if change.startswith('let'):
        init = change
    elif change.startswith('q.'):
        push = change
    elif change.startswith('node.'):
        edit = change
    else:
        after = change
    rejected(compiler, tmp_path, f'''
Node:type = [price:int key:int]
visit = () => {{
    {init}
    let best = [{"0" if change.startswith("let") else "start"} -> 1]
    let q = Heap<Node>[]
    {push}
    loop q.length >? 0 {{
        let node = q.pop()
        {edit}
        let k = node.key
        {after}
        printl(best[k])
    }}
}}
visit()
''', 'cannot prove the key is in the dictionary')
