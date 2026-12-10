"""The facts_joins and facts_maps worklist proof is present in checked code."""

import subprocess

from tests.support import ROOT, compiler, patience  # noqa: F401


def test_worklist_guarded_seed_runs(compiler):  # noqa: F811
    case = ROOT / 'tests/cases/worklist_guarded_seed/bfs.dewy'
    result = subprocess.run([compiler, 'run', case], capture_output=True, text=True,
                            timeout=patience(60), check=False)
    assert result.returncode == 0, result.stderr
    assert result.stdout == case.with_suffix('.out').read_text()
