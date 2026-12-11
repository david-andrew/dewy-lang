"""A guarded mixed range uses word lowering in checker_for_loops and math_ops."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.core_quick
@pytest.mark.parametrize('policy', ['', '$runtime_checks\n'])
def test_proven_mixed_range_uses_word_counter(compiler, tmp_path, policy):
    source = tmp_path / 'word_range.dewy'
    source.write_text(policy + '''count = (xs:array<int64> n:int):>int64<overflow='wrap'> => {
    let result:int64<overflow='wrap'> = 0
    if 0 <=? n <=? 500000 {
        loop i in [xs.length..n) {result += 1}
    }
    result
}
main = () => printl(count([1 2 3] 10))
''')
    binary = tmp_path / 'word_range'
    build = subprocess.run(
        [compiler, 'build', '--release', '--ir', source, '-o', binary],
        capture_output=True, text=True, timeout=30,
    )
    assert build.returncode == 0, build.stderr
    assert 'fn f___mi_add_' not in build.stdout
    run = subprocess.run([binary], capture_output=True, text=True, timeout=30)
    assert (run.returncode, run.stdout) == (0, '7\n'), run.stderr
