"""facts_loops checks exit strides and facts_capture links matching parity."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


PAIR = (Path(__file__).parent / 'cases/provergaps23/pairs.dewy').read_text()
PAIR = PAIR.replace('(src:', '(arg:').replace('    let j', '    let src = arg\n    let j')
BITS = '''width = (arg:uint8):>uint8 => {
    let n = 0
    let v = int(arg) + 1000
    loop v >? 0 {
        v = v >> 1
        n += 1
        # write
    }
    uint8(n)
}
main = () => printl(width(255))
'''


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,ty,bad,site', [
    ('j', 'int', '7', '        j += 2'),
    ('src', 'array<uint8>', '[uint8(7)]', '        j += 2'),
    ('j', 'int', '7', 'return src[j-1]'),
    ('src', 'array<uint8>', '[]', 'return src[j-1]'),
])
def test_broken_pair(compiler, tmp_path, write, subject, ty, bad, site):
    src = PAIR.replace(site, '# write\n' + site)
    rejected(compiler, tmp_path, mutation(src, subject, ty, bad, write), 'in bounds')


@pytest.mark.parametrize('old,new', [
    ('j += 2', 'j += 3'), ('j += 2', 'j += 2; if j >? 3 { j += 2; break }'),
    ('j += 2', 'j += 2; if j >? 3 { j += 2; continue }'),
    ('let j = 1', 'let j = 3'), ('% 2 =? 1', '% 2 =? 0'), ('% 2 =? 1', '% 3 =? 1'),
    ('return src[j-1]', 'return src[j]'), ('j <? src.length', 'j <=? src.length'),
    ('j += 2', 'j += 2; src = []'),
])
def test_not_last(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, PAIR.replace(old, new), 'in bounds')


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('subject,bad', [('n', '256'), ('v', '2')])
def test_broken_counter(compiler, tmp_path, write, subject, bad):
    src = BITS.replace('# write', 'if n <? 256 { # write\n }')
    rejected(compiler, tmp_path, mutation(src, subject, 'int', bad, write), 'fit')


@pytest.mark.parametrize('old,new', [
    ('v >> 1', 'v - 1'), ('v >> 1', 'v >> (if n <? 256 {0} else {1})'), ('n += 1', 'n += 40'),
    ('let n = 0', 'let n = 255'),
    ('# write', 'if v =? 1 { n = 999; break }'),
    ('# write', 'if v =? 2 { n = 999; continue }'),
])
def test_other_step(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, BITS.replace(old, new), 'fit')
