"""Windows x64 $export adapters support stack-passed parameters (>6 ints, >8 floats).

Exercises compiler/x64_ops.dewy and compiler/x64_module.dewy so building
x86_64-windows executables with high-arity $export functions succeeds in both
default and release builds and emits valid PE images.
"""
import subprocess

import pytest

from tests.support import ROOT
from tests.test_core_editor_features import compiler_path
from tests.waiting import patience


CASE = ROOT / "tests/cases/cover10b_win_export_arity/export_high_arity.dewy"


@pytest.mark.parametrize("release", [False, True], ids=["default", "release"])
def test_windows_export_high_arity_builds_pe(tmp_path, release):
    out_exe = tmp_path / "export_high_arity.exe"
    cmd = [compiler_path(), "build", "--target", "x86_64-windows", str(CASE), "-o", str(out_exe)]
    if release:
        cmd.append("--release")
    built = subprocess.run(cmd, capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    assert out_exe.exists() and out_exe.read_bytes()[:2] == b"MZ"
