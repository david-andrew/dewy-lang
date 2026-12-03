"""Check finite key coverage across the public checker entry point."""
import subprocess

import pytest

from tests.support import ROOT, compiler  # noqa: F401


@pytest.mark.parametrize('keys,accepted', [("'a' 'b'", True), ("'a' 'a'", False)])
def test_constant_key_coverage(compiler, tmp_path, keys, accepted):
    program = tmp_path / 'table.dewy'
    program.write_text(
        "Key:type = 'a' | 'b'\n"
        f"const order:array<Key> = [{keys}]\n"
        "d:totaldict<Key int> = [loop k in order k -> 1]\n"
        "printl(d['b'])\n"
    )
    result = subprocess.run([compiler, 'check', program], cwd=ROOT, capture_output=True, text=True)
    assert (result.returncode == 0) == accepted, result.stderr
    if not accepted:
        assert 'may be missing keys' in result.stderr
