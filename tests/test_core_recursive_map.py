"""effect_classifiers may keep the parent key only across the child loan."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.parametrize('write', [
    'root = Trie[]', 'root.edges.clear()', 'clear(@root)', 'later(1 @root)',
    'let f = @clear; f(@root)',
    'let tmp = root; let f = ($capture @tmp) => { tmp.edges.clear() }; f(); root = tmp',
    'if true { defer clear(@root) }',
    'let copy = root; copy.edges.clear(); root = copy',
    'let t = Trie[]; [root t] = [t root]',
    'let xs = [root]; loop @v in xs { v.edges.clear() }; root = xs[0]',
    'let xs = [root]; xs.extend(xs); root = xs[1]; root.edges.clear()',
    'mutate()', 'root.edges.remove(ch);', 'inclusive',
])
def test_recursive_map_write(compiler, tmp_path, write):
    path = tmp_path / 'drop.dewy'
    read = 'root.edges[ch].edges.length'
    if write == 'inclusive':
        write, read = '', 'word[word.length]'
    path.write_text(f'''
Trie:type = [edges:dict<char Trie>=[]]
let tree = Trie[]
mutate = ():>void => {{ tree.edges.clear() }}
clear = (@t:Trie):>void => {{ t.edges.clear() }}
later = (_:int64 @t:Trie):>void => {{ clear(@t) }}
drop = (@root:Trie word:string):>void => {{
    if word.is_empty return
    let ch = word[0]
    if ch not in? root.edges return
    drop(@root.edges[ch] word[1..])
    {write}
    printl({read})
}}
tree.edges['a'] = Trie[]
drop(@tree "a")
''')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True,
                            timeout=patience(30))
    text = result.stdout + result.stderr
    assert result.returncode != 0 and ('cannot prove the key' in text or 'index is not in bounds' in text) and f'printl({read})' in text, text
