"""lower_group checks a type test's narrowing as a proof in the proof-check build."""
import subprocess

from tests.support import compiler  # noqa: F401

PROGRAM = '''let current:int64 | string = 4
main = () => {
    if current is? int64 {
        printl(current + 1)
    }
}
'''


def test_union_narrowing_is_a_checked_proof(compiler, tmp_path, monkeypatch):  # noqa: F811
    program = tmp_path / 'narrowed.dewy'
    program.write_text(PROGRAM)
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    marker = f'proof violated at {program}:3: type-test narrowing'.encode()
    for checked in (False, True):
        binary = tmp_path / f'narrowed-{checked}'
        options = ['--internal-proof-check'] if checked else []
        subprocess.run([compiler, *options, 'build', program, '-o', binary], capture_output=True, check=True,
                       timeout=90)
        # A normal build keeps the runtime's narrowing panic; only the checked build names a proof.
        assert (marker in binary.read_bytes()) == checked
        run = subprocess.run([binary], capture_output=True, check=True, timeout=15)
        assert run.stdout == b'5\n'
    assert f'type-test narrowing\t{program}:3' in report.read_text().splitlines()
