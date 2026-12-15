"""Behavior tests for demand-driven self-index invariants (`facts_record_invs`)."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_facts_record_invs_union_find_and_patterns(compiler, tmp_path):  # noqa: F811
    positives = [
        ROOT / 'tests/cases/dssweep3_union_find/union_find.dewy',
        ROOT / 'tests/cases/dssweep3_self_index_patterns/parent_chain_and_fill.dewy',
        ROOT / 'tests/cases/dssweep3_self_index_patterns/two_array_union_by_size.dewy',
    ]
    for src in positives:
        out_bin = tmp_path / src.stem
        built = subprocess.run([compiler, 'build', str(src), '-o', str(out_bin)],
                               capture_output=True, text=True, timeout=patience(60))
        assert built.returncode == 0, built.stdout + built.stderr
        ran = subprocess.run([str(out_bin)], capture_output=True, text=True, timeout=patience(30))
        assert ran.returncode == 0, ran.stderr
        assert ran.stdout == src.with_suffix('.out').read_text()


def test_facts_record_invs_negatives(compiler):  # noqa: F811
    neg_dir = ROOT / 'tests/cases/dssweep3_self_index_negatives'
    cases = sorted(neg_dir.glob('*.dewy'))
    assert len(cases) >= 8
    for src in cases:
        res = subprocess.run([compiler, 'check', str(src)],
                             capture_output=True, text=True, timeout=patience(60))
        out = res.stdout + res.stderr
        assert res.returncode != 0, f'{src.name} unexpectedly passed'
        expected = src.with_suffix('.err').read_text().strip()
        assert expected in out, f'{src.name}: expected {expected!r} in:\n{out}'
