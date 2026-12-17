"""facts_maps proves only entries read before the current counter store."""
import pytest

from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


@pytest.mark.parametrize('write', [
    'seen[key] = t+1', 'seen = [key -> t+1]', 'bad(@seen)', 'late(t @seen)',
    'let f = @bad; f(@seen)', 'let a = @seen; a[key] = t+1',
    'let f = ($capture @seen) => { seen["a"] = 10 }; f()', 'defer bad(@seen)',
    'let other:Table = [key -> t+1]; [seen other] = [other seen]',
    'let copy = seen; copy[key] = t+1; seen = copy',
    'let tables = [seen]; loop @v in tables { bad(@v) }; seen = tables[0]',
    'let tables:array<Table> = [[key -> 10]]; tables.extend(tables); seen = tables[1]',
    't = 0', 't -= 1', 'reset(@t)', 'let ref = @t; ref = 0', 'defer reset(@t)',
    'let f = @reset; f(@t)', 'let f = ($capture @t) => { t = 0 }; f()',
    'let other = 0; [t other] = [other t]', 'if key =? "a" continue',
    'global', 'initial', 'prior', 'alias', 'negative', 'empty', 'inclusive', 'current',
    'wrong step', 'conditional step', 'read after store', 'wrong value',
])
def test_prior_tick(compiler, tmp_path, write):
    init, tick = 'let seen:Table = []', 'let t = 0'
    store, step, pre = 'seen[key] = t', 't += 1', ''
    if write == 'global':
        init, write = 'seen = []', 'mutate()'
    elif write == 'initial':
        init, write = 'let seen:Table = ["a" -> 0]', ''
    elif write == 'prior':
        init, write = init + '; seen["a"] = 0', ''
    elif write == 'alias':
        init, write = init + '; let a = @seen', 'a[key] = t+1'
    elif write == 'negative':
        tick, write = 'let t = -1', ''
    elif write == 'empty':
        write = 'let xs:array<int> = []; t = xs.get(0) ?? 0'
    elif write == 'inclusive':
        pre, write = 'if t <=? 1 { seen[key] = t }', ''
    elif write == 'current':
        pre, write = store, ''
    elif write == 'wrong step':
        step, write = 't += 0', ''
    elif write == 'conditional step':
        step, write = 'if key not=? "a" { t += 1 }', ''
    elif write == 'read after store':
        pre, store, write = store, '', ''
    elif write == 'wrong value':
        store, write = 'seen[key] = t+1', ''
    rejected(compiler, tmp_path, f'''
Table:type = dict<string int>
let seen:Table = []
mutate = ():>void => {{ seen["a"] = 10 }}
bad = (@v:Table):>void => {{ v["a"] = 10 }}
late = (_:int @v:Table):>void => {{ bad(@v) }}
reset = (@n:int):>void => {{ n = 0 }}
visit = (keys:iterable<string>) => {{
    {init}
    {tick}
    loop key in keys {{
        {pre}
        if key in? seen {{
            let earlier = seen[key]
            $assert 0 <=? earlier <? t
            return
        }}
        {store}
        {write}
        {step}
    }}
}}
visit(["a" "a"])
''', 'assertion')
