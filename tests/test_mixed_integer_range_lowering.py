"""Guarded mixed ranges use word lowering in math_ops and x64_baseline."""
import re
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.core_quick
@pytest.mark.parametrize('mode', ['--debug', '--release'])
@pytest.mark.parametrize('policy', ['', '$runtime_checks\n'])
@pytest.mark.parametrize('derived', [False, True])
def test_proven_mixed_range_uses_word_counter(compiler, tmp_path, policy, mode, derived):
    source = tmp_path / 'word_range.dewy'
    parameter = 'offset' if derived else 'n'
    setup = '    let n = offset\n' if derived else ''
    source.write_text(policy + f"count = (xs:array<int64> {parameter}:int):>int64<overflow='wrap'> => {{\n" + setup + '''\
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
        [compiler, 'build', mode, '--ir', source, '-o', binary],
        capture_output=True, text=True, timeout=patience(30),
    )
    assert build.returncode == 0, build.stderr
    assert 'fn f___mi_add_' not in build.stdout
    run = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert (run.returncode, run.stdout) == (0, '7\n'), run.stderr


@pytest.mark.core_quick
def test_stored_range_extrema_require_current_endpoints(compiler, tmp_path):
    # Reuse the mutation scenarios for checked range-to-word conversion.
    cases = Path(__file__).parent / 'cases/mixed_integer_ranges/projection_rejections.dewy'
    unchecked, count = re.subn(
        r'^([ \t]*)return word\(([^\n)]+)\)(?: \+ \w+)?$',
        r'\1let selection = \2\n\1if not selection.is_empty { return selection.max }\n\1return 0',
        cases.read_text(), flags=re.MULTILINE,
    )
    unchecked = re.sub(r'^(via_\w+ = .*):>int =>', r'\1:>int64 =>', unchecked, flags=re.MULTILINE)
    source = tmp_path / 'extrema_projections.dewy'
    source.write_text(unchecked)
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode == 1, result.stderr
    assert result.stderr.count('error: cannot prove `selection.max` fits in int64') == count, result.stderr
