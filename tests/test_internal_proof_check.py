"""Exercise driver_cli, driver_compile, lower_group and proof_check through a native build."""
import subprocess

from tests.support import compiler  # noqa: F401


def test_bounds_self_check(compiler, tmp_path, monkeypatch):  # noqa: F811
    program = tmp_path / 'bounds.dewy'
    program.write_text(
        'pick_value=(xs:array<int64> i:int64):>int64=>{\n'
        '    if i >=? 0 and i <? xs.length {return xs[i]}\n'
        '    -1\n}\n'
        'printl("{pick_value([int64(11) int64(12)] 1)}")\n'
    )
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    marker = f'proof violated at {program}:2: index bounds'.encode()
    for checked in (False, True):
        binary = tmp_path / f'bounds-{checked}'
        options = ['--internal-proof-check'] if checked else []
        subprocess.run([compiler, *options, 'build', program, '-o', binary],
                       capture_output=True, check=True, timeout=90)
        assert (marker in binary.read_bytes()) == checked
        assert report.exists() == checked
        run = subprocess.run([binary], capture_output=True, check=True, timeout=15)
        assert (run.stdout, run.stderr) == (b'12\n', b'')
    assert 'index bounds' in report.read_text().splitlines()
