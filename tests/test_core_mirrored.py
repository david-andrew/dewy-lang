"""facts_capture requires a complete, pure traversal of each half."""
from pathlib import Path
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / "cases/provergaps18/mirrored.dewy").read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('prior', 'array<string>', '["x"]', '# write'),
    ('out', 'array<string>', '["x"]', '# exit'),
    ('size', 'int', '20', '# write'),
])
def test_unsafe_mirror(compiler, tmp_path, write, name, ty, bad, site):
    rejected(compiler, tmp_path, mutation(SOURCE, name, ty, bad, write, site), 'prior[i]')


@pytest.mark.parametrize('old,new', [
    ('["a" "b"]', '["a"]'), ('["x"]', '[]'),
    ('n =? 1', 'n =? 2'), ('n =? 0', 'n =? 1'), ('n-1', 'n-2'),
    ('size//2-1', 'size//2'), ('size//2-2', 'size//2-3'),
    ('size//2-1', 'size//4-1'), ('size//2-2', 'size//4-2'),
    ('..0]', '..0)'), ('..0]', '..1]'), ('[0..', '[1..'),
    ('out.push(next)', 'if i >? 0 { out.push(next) }'),
    ('out.push("R', 'if i =? 0 { break }; out.push("R'),
    ('# exit', 'out = prior'), ('# exit', 'out.pop();'),
    ('# write', 'size = size + 2'), ('# write', 'prior.clear()'),
    ('let next', 'if i =? 0 { return [] }; let next'),
    ('"R{prior[i]}"', '"R{ { out.clear(); prior[i] } }"'),
])
def test_short_traversal(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), 'prior[')
