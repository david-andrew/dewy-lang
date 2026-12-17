"""facts_maps publishes validated rows, facts_routes and facts_changes drop them on writes."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps18/neighbors.dewy').read_text()
USE = 'counts[j]'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('counts', 'dict<int int>', '[9 -> 0]', '# write'),
    ('counts', 'dict<int int>', '[9 -> 0]', '# inside'),
    ('edges', 'dict<int array<int>>', '[0 -> [9]]', '# write'),
    ('edges', 'dict<int array<int>>', '[0 -> [9]]', '# inside'),
])
def test_changed_graph(compiler, tmp_path, name, ty, bad, site, write):
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write, site), USE)


@pytest.mark.parametrize('old,new', [
    ('return', 'break'), ('return', 'continue'),
    ('row in edges.values', 'row in edges.values and _ in [0]'), ('k in row', 'k in row and _ in [0]'),
    ('if k not in? counts return', 'if k =? 0 { continue }; if k not in? counts return'),
    ('loop k in row', 'if row.is_empty { return }; if row.length =? 1 { continue }; loop k in row'),
    ('loop k in row', 'row = []; loop k in row'),
    ('# inside', 'counts.clear()'), ('# inside', 'counts.pop(k);'),
    ('# write', 'counts.clear()'), ('# write', 'edges[0] = [9]'),
    ('# write', 'if 0 in? edges { edges[0].push(9) }'),
    ('# write', 'loop u in edges.keys { edges[u] = [9] }'),
    ('# write', 'if 0 in? edges { let a = @edges[0]; a.push(9) }'),
    ('counts[j]', 'counts[j+1]'),
])
def test_incomplete_graph(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'counts[j')


@pytest.mark.parametrize('write', [
    'c[0] = [9]', 'if 0 in? c { c[0].push(9) }',
    'loop u in c.keys { c[u] = [9] }',
    'if 0 in? c { c[0].extend([9]) }',
    'loop i in [0..2) { c[i] = [9] }',
])
def test_changed_copy(compiler, tmp_path, write):
    src = SOURCE.replace('# write', 'let c = edges\n    ' + write)
    rejected(compiler, tmp_path, src.replace('k in edges.keys','k in c.keys')
             .replace('j in edges[k]', 'j in c[k]'), USE)
