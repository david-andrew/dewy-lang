"""float_ops checks every floating field of the record at each key use."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


PAIR = 'Pair:type = [x:float64 y:float64]\n'
ADD = '''add = (input:Pair) => {
    let point = input
    if is_nan(point.x) or is_nan(point.y) return
    # write
    let items:set<Pair> = []
    items.push(point)
    printl(items)
}
add(Pair[1 2])
'''
MISSING = 'set element holds no NaN'


@pytest.mark.parametrize('write', WRITES)
def test_changed_point(compiler, tmp_path, write):
    src = mutation(ADD, 'point', 'Pair', 'Pair[float64.nan 0]', write)
    rejected(compiler, tmp_path, PAIR + src, MISSING)


@pytest.mark.parametrize('old,new', [
    ('is_nan(point.x) or ', ''), (' or is_nan(point.y)', ''),
    ('or', 'and'), ('point.y', 'point.x'), ('is_nan(point.x)', 'point.x.is_inf'),
    ('# write', 'point.x = float64.nan'), ('# write', 'point.y = float64.nan'),
    ('# write', 'let ref = @point.x; ref = float64.nan'),
    ('# write', 'if point.y >? 0 { point.x = float64.nan }'),
    ('# write', 'loop i in [0..2) { point.y = float64.nan }'),
    ('is_nan(point.y)', 'is_nan(point.y) or { point.x = float64.nan; false }'),
    ('items.push(point)', 'items.push(point); point.x = float64.nan; items.push(point)'),
])
def test_each_coordinate(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, PAIR + ADD.replace(old, new), MISSING)


def test_third_field(compiler, tmp_path):
    rejected(compiler, tmp_path, PAIR.replace('y:float64', 'y:float64 z:float64')
             + ADD.replace('Pair[1 2]', 'Pair[1 2 float64.nan]'), MISSING)


ITER = ADD.replace('let point = input', 'loop point in [input] {').replace(
    'printl(items)', 'printl(items) }').replace('return', 'panic("nan")')


@pytest.mark.parametrize('write', [w for w in WRITES if w != 'global'])
def test_changed_binder(compiler, tmp_path, write):
    src = mutation(ITER, 'point', 'Pair', 'Pair[float64.nan 0]', write)
    rejected(compiler, tmp_path, PAIR + src, MISSING)


@pytest.mark.parametrize('old,new', [
    (' or is_nan(point.y)', ''), ('panic("nan")', '{ printl("nan") }'),
    ('panic("nan")', '{ if point.x >? 0 panic("nan") }'),
    ('# write', 'point.y = float64.nan'),
])
def test_unguarded_binder(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, PAIR + ITER.replace(old, new), MISSING)


def test_unguarded_key_reported_before_lookup(compiler, tmp_path):
    src = PAIR + '''lookup = (items:dict<Pair int> keys:array<Pair>) => {
    loop key in keys { printl(items[key]) }
}
lookup([Pair[1 2] -> 9] [Pair[1 2]])
'''
    rejected(compiler, tmp_path, src, 'dictionary key holds no NaN')
