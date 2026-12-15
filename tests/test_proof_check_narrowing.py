"""lower_group checks a type test's narrowing as a proof in the proof-check build."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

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
                       timeout=patience(90))
        # A normal build keeps the runtime's narrowing panic; only the checked build names a proof.
        assert (marker in binary.read_bytes()) == checked
        run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
        assert run.stdout == b'5\n'
    assert f'type-test narrowing\t{program}:3' in report.read_text().splitlines()


def test_optional_narrowing_is_a_checked_proof(compiler, tmp_path, monkeypatch):  # noqa: F811
    """proof_check collects the unwraps narrowed names stand for; lower_group checks them."""
    program = tmp_path / 'optional.dewy'
    program.write_text('pick = (k:int64):>int64? => if k >? 0 { k } else { none }\n'
                       'main = () => {\n    let b = pick(3)\n    if b isnt? none {\n        printl(b + 1)\n    }\n'
                       '    printl(pick(4) ?? 2)\n}\n')
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    binary = tmp_path / 'optional'
    subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', binary], capture_output=True,
                   check=True, timeout=patience(90))
    assert f'proof violated at {program}:4: type-test narrowing'.encode() in binary.read_bytes()
    run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
    assert run.stdout == b'4\n4\n'
    assert f'type-test narrowing\t{program}:4' in report.read_text().splitlines()


def test_string_set_narrowing_is_a_checked_proof(compiler, tmp_path, monkeypatch):  # noqa: F811
    """lower_group checks the members a narrowed string-set conversion (lower_primitives) lacks."""
    program = tmp_path / 'sets.dewy'
    program.write_text("Color:type = 'r' | 'g' | 'b'\nWarm:type = 'r' | 'g'\n"
                       'warm = (w:Warm):>string => "{w}"\n'
                       "main = () => {\n    let cs:array<Color> = ['b' 'g']\n    loop c in cs {\n"
                       '        if c is? Warm {\n            printl(warm(c))\n        }\n    }\n}\n')
    report = tmp_path / 'sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    binary = tmp_path / 'sets'
    subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', binary], capture_output=True,
                   check=True, timeout=patience(90))
    run = subprocess.run([binary], capture_output=True, check=True, timeout=patience(15))
    assert run.stdout == b'g\n'
    assert f'type-test narrowing\t{program}:7' in report.read_text().splitlines()
