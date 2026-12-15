"""Value-generic field errors and generic-method overflows carry instantiation notes."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

ROOT = Path(__file__).resolve().parents[1]


def test_generic_instantiation_notes(compiler):  # noqa: F811
    cases = [
        ('value_generic_field_inst.dewy', 'fixed-size array must be at least 1 (found 0)', ':3:', 'note: in Buf<int64 0>, instantiated here'),
        ('value_generic_annotation_inst.dewy', 'fixed-size array must be at least 1 (found 0)', ':3:', 'note: in Buf<int64 0>, instantiated here'),
        ('generic_method_overflow_inst.dewy', 'cannot prove `a + b*c` fits in int64', ':9:', 'note: in scale_add with <int64>, instantiated here'),
    ]
    for filename, err_text, line_marker, note_text in cases:
        src = ROOT / 'tests/cases/dssweep2_generic_inst_notes' / filename
        res = subprocess.run([compiler, 'check', str(src)], capture_output=True, text=True, timeout=patience(60))
        out = res.stdout + res.stderr
        assert res.returncode != 0, f'{filename} unexpectedly succeeded'
        assert err_text in out, out
        assert note_text in out, out
        assert line_marker in out, out
