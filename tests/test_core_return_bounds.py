"""facts_guards, facts_summaries and facts_library attach bounds to evaluated values."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


VALIDATOR = (Path(__file__).parent / 'cases/provergaps20/validate.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
def test_stale_validation(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(VALIDATOR, 'i', 'int', '3', write), 'index')


@pytest.mark.parametrize('old,new', [
    ('validate(i) or_throw', 'let r = validate(i); if r is? Bad { printl(0) }'),
    ('validate(i) or_throw', 'let r = validate(i); if r isnt? Bad { return 0 }'),
    ('validate(i) or_throw', 'validate(1) or_throw'),
    ('if not 1', 'if n =? 3 { return }; if not 1'),
    ('if not 1', 'n = 1; if not 1'),
    ('<=? 2', '<=? 3'),
    ('1 <=?', '-1 <=?'),
])
def test_only_validated_success(compiler, tmp_path, old, new):
    rejected(compiler, tmp_path, VALIDATOR.replace(old, new), 'error: cannot prove')


@pytest.mark.parametrize('write', WRITES)
def test_stale_read(compiler, tmp_path, write):
    src = '''read = (b:array<uint8>) => {
    if b.length >=? 4 {
        let word = b.get_be(0 4)
        # write
        printl(uint32(word))
    }
}
read(0x"ffffffff")
'''
    rejected(compiler, tmp_path, mutation(src, 'word', 'uint64', 'uint64.max', write), 'uint32')


@pytest.mark.parametrize('reader', ['get_be', 'get_le'])
@pytest.mark.parametrize('width,ty', [(8, 'uint32'), (4, 'uint16'), (2, 'uint8'), (1, 'int8')])
def test_wider_read(compiler, tmp_path, reader, width, ty):
    src = f'''let b = 0x"ffffffffffffffff"
printl({ty}(b.{reader}(0 {width})))
'''
    rejected(compiler, tmp_path, src, 'fits in ' + ty)
