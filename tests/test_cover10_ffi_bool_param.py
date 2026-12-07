"""$export callbacks normalize bool parameters with undefined upper register bits."""
# Covers compiler/lower_functions.dewy and compiler/x64_baseline.dewy.
import subprocess
from pathlib import Path
from tests.test_core_editor_features import compiler_path


def test_export_bool_param_normalizes_upper_bits(tmp_path):
    src = Path('tests/cases/cover10_ffi_bool_param/export_bool_upper_bits.dewy').resolve()
    comp = compiler_path()
    for name, flags in (('default', []), ('release', ['--release'])):
        out_bin = tmp_path / f'bool_param_{name}'
        built = subprocess.run([str(comp), 'build', str(src), *flags, '-o', str(out_bin)],
                               capture_output=True, text=True)
        assert built.returncode == 0, built.stderr
        ran = subprocess.run([str(out_bin)], capture_output=True, text=True)
        assert (ran.returncode, ran.stdout) == (0, '0 1 0 1\n15 115\n'), ran.stderr
