"""dewy_reach.dewy resolves implicit receivers in deferred method bodies."""
import subprocess

import pytest

from tests.support import case_source, compiler, patience  # noqa: F401


@pytest.mark.parametrize('cleanup', ['defer path.clear()', 'defer { path.clear() }'])
def test_method_defer_shrinks_stack(compiler, tmp_path, cleanup):
    source = case_source('growing_stack/visit').replace(
        'if depth >? 0 {', f'if depth <? 0 {{ {cleanup}\n return true }}\n        if depth >? 0 {{')
    program = tmp_path / 'visit.dewy'
    program.write_text(source)
    result = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(30))
    assert result.returncode and 'cannot prove pop()' in result.stderr and 'path.pop()' in result.stderr, result.stderr
