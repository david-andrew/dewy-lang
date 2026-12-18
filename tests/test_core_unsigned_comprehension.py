"""facts_elements, facts_pushes, facts_routes and facts_values keep biased uint64 intervals separate."""
from pathlib import Path

import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = (Path(__file__).parent / 'cases/provergaps21/words.dewy').read_text()


@pytest.mark.parametrize('write', WRITES)
@pytest.mark.parametrize('access', ['loop word in words { printl(uint32(word)) }',
                                    'if words.length >? 0 { printl(uint32(words[0])) }'])
def test_overwritten_words(compiler, tmp_path, write, access):
    src = SOURCE.split('    loop word')[0] + f'''    # write
    {access}
}}
read(0x"00000000")
'''
    rejected(compiler, tmp_path, mutation(src, 'words', 'array<uint64>', '[uint64.max]', write), 'uint32')


@pytest.mark.parametrize('write', [
    'words.push(uint64.max)', 'words.extend([uint64.max])',
    'if words.length >? 0 { words[0] = uint64.max }',
    'loop @v in words { v = uint64.max }',
    'words.extend(words); if words.length >? 0 { words[0] = uint64.max }',
])
def test_changed_contents(compiler, tmp_path, write):
    rejected(compiler, tmp_path, SOURCE.replace('    loop word', '    ' + write + '\n    loop word'), 'uint32')


@pytest.mark.parametrize('old,new,reason', [
    ('b.get_be(i 4)', 'if i =? 0 { uint64.max } else { b.get_be(i 4) }', 'uint32'),
    ('i + 4 <=? b.length b.get_be(i 4)', 'i + 8 <=? b.length b.get_be(i 8)', 'uint32'),
    ('uint32(word)', 'int32(word)', 'int32'),
    ('uint16(half)', 'uint8(half)', 'uint8'),
    ('if words.length >? 0', 'if words.length >=? 0', 'in bounds'),
    ('words[0]', 'words[words.length]', 'in bounds'),
])
def test_missing_evidence(compiler, tmp_path, old, new, reason):
    rejected(compiler, tmp_path, SOURCE.replace(old, new), reason)
