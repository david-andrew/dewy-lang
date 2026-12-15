"""Pre-generated prelude unit scan index coverage and custom-lib fallback."""
import os
import shutil
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.core_quick
def test_prelude_scan_spec_fallback_on_modified_core_file(compiler, tmp_path):
    """Modifying a prelude file invalidates the hash and falls back to scan_source."""
    custom_lib = tmp_path / 'lib'
    shutil.copytree(ROOT / 'lib', custom_lib)
    # 1) Length-changing edit: add a brand-new declaration to lib/core/math.jo
    math_path = custom_lib / 'core' / 'math.jo'
    orig = math_path.read_text(encoding='utf-8')
    math_path.write_text(orig + '\n__b72_probe_add = (x: int) -> int: x + 41\n', encoding='utf-8')

    prog = tmp_path / 'p.jo'
    prog.write_text('main = ():\n    print(__b72_probe_add(1))\n', encoding='utf-8')
    out_bin = tmp_path / 'p'
    env = dict(os.environ, DEWY_CORE_LIB=str(custom_lib), DEWY_NO_AUDIO='1')
    res = subprocess.run([compiler, 'build', str(prog), '-o', str(out_bin)], capture_output=True, text=True, env=env, timeout=patience(60))
    assert res.returncode == 0, res.stdout + res.stderr
    run_res = subprocess.run([str(out_bin)], capture_output=True, text=True, env=env, timeout=patience(30))
    assert run_res.returncode == 0, run_res.stdout + run_res.stderr
    assert run_res.stdout.strip() == '42'

    # 2) Same-length edit: rename an existing declaration in place (tests sc_fast_hash, not just length)
    target_path = custom_lib / 'core' / 'str.jo'
    str_orig = target_path.read_text(encoding='utf-8')
    assert 'is_alnum =' in str_orig
    str_mod = str_orig.replace('is_alnum =', 'is_a1num =', 1)
    assert len(str_mod.encode('utf-8')) == len(str_orig.encode('utf-8'))
    target_path.write_text(str_mod, encoding='utf-8')

    prog2 = tmp_path / 'p2.jo'
    prog2.write_text('main = ():\n    if is_a1num(\'7\'):\n        print(99)\n', encoding='utf-8')
    out_bin2 = tmp_path / 'p2'
    res2 = subprocess.run([compiler, 'build', str(prog2), '-o', str(out_bin2)], capture_output=True, text=True, env=env, timeout=patience(60))
    assert res2.returncode == 0, res2.stdout + res2.stderr
    run_res2 = subprocess.run([str(out_bin2)], capture_output=True, text=True, env=env, timeout=patience(30))
    assert run_res2.returncode == 0, run_res2.stdout + run_res2.stderr
    assert run_res2.stdout.strip() == '99'
