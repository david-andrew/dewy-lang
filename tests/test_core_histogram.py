"""facts_histogram and facts_scanners verify the store and result for facts_routes and facts_capture."""
from pathlib import Path
import subprocess

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases/provergaps19'
BINS = (CASES / 'bins.dewy').read_text()
ORDER = (CASES / 'histogram.dewy').read_text()
BAD = '9223372036854775808'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,bad,site', [
    ('xs', '[0 0 0 0]', '# between'), ('out', '[]', '# place'),
    ('counts', '[0 0]', '# count'), ('counts', '[0 0]', '# prefix'),
    ('counts', '[0 0]', '# between'), ('counts', '[0 0]', '# place'),
    ('counts', '[0 0]', '# consume'),
])
def test_clobbered_pass(compiler, tmp_path, write, name, bad, site):
    src = mutation(BINS, name, 'array<int>', bad, write, site)
    rejected(compiler, tmp_path, src, 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('[0 0]', '[0 1]'), ('[0 0]', '[]'), ('xs.length', 'xs.length - 1'),
    ('counts[x] += 1', 'counts[x] += 2'), ('# count', 'if x =? 1 continue'),
    ('counts[x] += 1', 'counts[0] += 1'), ('counts[1] += counts[0]', 'counts[1] += counts[1]'),
    ('# between', 'counts.extend(counts); counts[0] = 0'), ('# between', 'xs.extend(xs)'),
    ('# between', 'loop @v in counts { v = 0 }'), ('# between', 'out.clear()'),
    ('# place', 'counts[x] -= 1'), ('# place', 'defer counts[x] -= 1'),
    ('counts[x] - 1', 'counts[x]'), ('counts[x] - 1', 'counts[0] - 1'),
    ('counts[x] -= 1', 'counts[x] -= 2'), ('counts[x] -= 1', 'counts[0] -= 1'),
    ('counts[x] -= 1', 'counts[x] += 1'), ('# consume', 'counts[x] -= 1'),
    ('xs.reversed', '[1 1 1 1]'), ('x >=? 2', 'x >? 2'),
])
def test_count_not_conserved(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, BINS.replace(old, new), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('1..width)', '1..width]'), ('j - 1', 'j'), ('counts[j] +', 'counts[0] +'),
    ('size-1,', 'size,'), ('items[i] - low', 'items[0] - low'),
    ('counts[bin] - 1', 'counts[bin] - 2'), ('counts[bin] - 1', 'counts[0] - 1'),
    ('result[slot]', 'result[slot + 1]'), ('counts[bin] -=', 'counts[0] -='),
    ('counts[bin] += 1', 'counts[bin] += 18446744073709551617'),
])
def test_bad_translated_pass(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, ORDER.replace(old, new), 'in bounds')


@pytest.mark.parametrize('name,site', [('result', '# output'), ('codes', '# input')])
@pytest.mark.parametrize('write', WRITES)
def test_clobbered_hull(compiler, tmp_path, write, name, site):
    src = mutation(ORDER, name, 'array<int>', f'[{BAD}]', write, site)
    rejected(compiler, tmp_path, src, 'chr(x)')


@pytest.mark.parametrize('old,new', [
    ('return []', 'return [' + BAD + ']'), ('# output', 'result.push(' + BAD + ')'),
    ('# output', 'result[0] = ' + BAD), ('# input', 'codes.push(' + BAD + ')'),
    ('if x <? 65 or x >? 90 return', ''),
])
def test_no_unjustified_range(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, ORDER.replace(old, new), 'chr(x)')


def test_scattered_codepoints(compiler, tmp_path):
    # Exercise the three summaries together, with inline selectors.
    src = ORDER.split('restore =')[0].replace(
        '        let bin = item - low\n        counts[bin]', '        counts[item - low]').replace(
        '        let bin = items[i] - low\n        let slot = counts[bin] - 1\n        result[slot]',
        '        result[counts[items[i] - low] - 1]').replace('counts[bin] -=', 'counts[items[i] - low] -=')
    src += (CASES / 'byte_fold.dewy').read_text().replace(
        'in values chr(n)', 'in order(values) chr(n)').replace('aëα★🐙', '🐙αëa★ë')
    path = tmp_path / 'sort.dewy'
    path.write_text(src)
    run = subprocess.run([compiler, 'run', path], capture_output=True, text=True, timeout=patience(30))
    assert run.returncode == 0, run.stderr
    assert run.stdout == 'aëëα★🐙\nz\n'


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('name,ty,bad,site', [
    ('low', 'int', '42', '# consumed'),
    ('size', 'int64', '0', '# consumed'),
    ('width', 'int', '0', '# allocated'),
    ('bin', 'int', '0', '# bucket'),
    ('slot', 'int', '-1', '# destination'),
])
def test_mutated_position_inputs(compiler, tmp_path, name, ty, bad, site, write):
    src = ORDER.replace('    loop j', '    # allocated\n    loop j').replace(
        '    let result =', '    # consumed\n    let result =').replace(
        '        counts[bin] += 1', '        # bucket\n        counts[bin] += 1').replace(
        '        result[slot]', '        # destination\n        result[slot]')
    if name == 'size':
        # Keep the original traversal, but allocate a too-small output.
        src = src.replace('size-1, size-2', 'items.length-1, items.length-2')
        bad = 'int64(0)'
    rejected(compiler, tmp_path, mutation(src, name, ty, bad, write, site), 'in bounds')
