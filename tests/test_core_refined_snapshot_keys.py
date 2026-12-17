"""facts_maps keeps a refined key's bound only on an actual snapshot entry."""
import pytest

from tests.prover_writes import WRITES, mutation
from tests.support import compiler  # noqa: F401
from tests.test_core_euclid import rejected


SOURCE = '''show = (input:array<string>) => {
    let words = input
    const n = words.length
    let counts:dict<addr<(<? n)> int> = []
    loop i in [0..n) { counts[i] = 1 }
    # write
    loop [k count] in counts { printl(words[k]) }
}
show(["a" "b"])
show([])
'''


@pytest.mark.parametrize('write', WRITES)
def test_key_bound_is_for_old_length(compiler, tmp_path, write):
    rejected(compiler, tmp_path, mutation(SOURCE, 'words', 'array<string>', '[]', write), 'words[k]')


def test_no_witness_from_empty_snapshot(compiler, tmp_path):
    src = SOURCE.replace('printl(words[k]) }', 'printl(words[k]) }\n    printl(words[0])')
    rejected(compiler, tmp_path, src, 'words[0]')


def test_inclusive_end_is_not_an_index(compiler, tmp_path):
    src = SOURCE.replace('<? n', '<=? n').replace('[0..n)', '[0..n]')
    rejected(compiler, tmp_path, src, 'words[k]')
