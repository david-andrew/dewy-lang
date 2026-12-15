"""Refinements on `rational` (refine_rational resolves them, facts_rational proves them,
refine_ops ref_rational_gen checks them when they run): comparisons with integer, decimal and
fraction literals, compared exactly. The checked build re-checks every proven one; every way of
writing the value after its guard leaves the contract unproven."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tools.compiler import proof_matrix as pmx
from tools.compiler import proof_mutants as pm
from tests.waiting import patience

PROVEN = '''half = (q:rational<(>? 1/2)>):>rational => q
unit = (q:rational<0 <=? q <? 1>):>rational => q
cents = (q:rational<(>=? 0.01)>):>rational => q
main = (argv:array<string>) => {
    let x:rational = rational(int(argv.length + 4) int(7))
    if x >? 1/2 { printl(half(x)) }
    if 0 <=? x and x <? 1 { printl(unit(x)) }
    printl(cents(1/100))
    printl(half(2/3))
}
'''


def build(compiler, source, tmp_path, name, *, checked, monkeypatch):  # noqa: F811
    monkeypatch.setenv('DEWY_SOFTWARE', '1')
    program = tmp_path / f'{name}.dewy'
    program.write_text(source)
    binary = tmp_path / f'{name}-{checked}'
    report = tmp_path / f'{name}-{checked}.sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    subprocess.run([compiler, *(['--internal-proof-check'] if checked else []), 'build', program, '-o', binary],
                   capture_output=True, check=True, timeout=patience(120))
    run = subprocess.run([binary], capture_output=True, timeout=patience(15))
    return program, binary, run, (report.read_text().splitlines() if report.exists() else [])


def test_proven_rational_refinements_are_checked_proofs(compiler, tmp_path, monkeypatch):  # noqa: F811
    program, binary, run, report = build(compiler, PROVEN, tmp_path, 'proven', checked=True, monkeypatch=monkeypatch)
    assert (run.returncode, run.stdout) == (0, b'5/7\n5/7\n1/100\n2/3\n'), run.stderr
    plain = build(compiler, PROVEN, tmp_path, 'proven', checked=False, monkeypatch=monkeypatch)
    assert plain[2].stdout == run.stdout
    for line in (6, 7, 8, 9):
        # each proven contract is a checked proof site, compared exactly when it runs
        assert f'refinement\t{program}:{line}' in report, (line, report)
        assert f'proof violated at {program}:{line}: refinement'.encode() in binary.read_bytes()


@pytest.mark.parametrize('source, message', [
    ('half = (q:rational<(>? 1/2)>):>rational => q\nmain = () => printl(half(0.5))\n',
     'refinement refuted: 1/2 violates the declared contract'),
    ('half = (q:rational<(>? x)>):>rational => q\nlet x = 1\nmain = () => printl(half(2))\n',
     'a refinement on rational compares the value with literals'),
    ('f = (q:rational<(>=? -1/3)>):>rational => q\nmain = () => printl(f(-0.34))\n',
     'refinement refuted: -17/50 violates the declared contract'),
])
def test_rejected_rational_contracts(compiler, tmp_path, source, message):  # noqa: F811
    program = tmp_path / 'bad.dewy'
    program.write_text(source)
    built = subprocess.run([compiler, 'build', program, '-o', tmp_path / 'bad'], capture_output=True, text=True,
                           timeout=patience(120))
    assert built.returncode != 0 and message in built.stderr, built.stderr


def test_every_write_after_a_rational_guard_is_caught(compiler, tmp_path):  # noqa: F811
    # each write style the proof matrix knows, on the value and on each of its fields: the
    # compiler rejects the use, or (a deferred write, after the use) its checks hold
    runner = pm.Runner(compiler, tmp_path)
    seen = 0
    for index, (name, source) in enumerate(pmx.programs()):
        if not name.startswith('rational guard/'):
            continue
        status, detail = runner.check(pm.Program(f'r{index}', source, None, 'r.dewy'), source)
        expected = 'ok' if '/defer/' in name and name.endswith('/straight') else 'rejected'
        assert status == expected, (name, detail)
        seen += 1
    assert seen > 60


def test_rational_refinement_diagnostics_reach_the_editor(tmp_path):
    from tests.test_core_editor_diagnostic_help import messages
    from tests.test_core_editor_features import Client, compiler_path
    client = Client(compiler_path(), tmp_path)
    try:
        source = ('half = (q:rational<(>? 1/2)>):>rational => q\n'
                  'main = () => {\n'
                  '    let x:rational = rational(int(5) int(7))\n'
                  '    if x >=? 1/2 { printl(half(x)) }\n'
                  '}\n')
        text = '\n'.join(messages(client, tmp_path, source, later=True))
        assert 'cannot prove refinement `x >? 1/2` for `half(x)`' in text, text
        assert 'help: check it first (`if x >? 1/2' in text, text
    finally:
        client.close()
