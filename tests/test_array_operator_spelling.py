"""Diagnostics keep the spelling of the selected logical or bitwise operation."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


@pytest.mark.parametrize(("expression", "spelling"), [
    ("xs xor ys", "xor"),
    ("xs xnor ys", "xnor"),
    ("xs & ys", "&"),
    ("xs | ys", "|"),
    ("1 and true", "and"),
    ("1 & true", "&"),
    ("1 or true", "or"),
    ("1 | true", "|"),
    ("xs xor= ys", "xor="),
])
def test_array_operator_spelling(compiler, tmp_path, expression, spelling):
    source = tmp_path / "spelling.dewy"
    source.write_text(f"let xs = [false]\nlet ys = [true]\n{expression}\n")
    result = subprocess.run([compiler, "check", source], capture_output=True, text=True)
    assert result.returncode
    diagnostic = next(line for line in result.stderr.splitlines() if "error:" in line)
    assert f"operator {spelling} is not defined" in diagnostic or f"`{spelling}` joins" in diagnostic
