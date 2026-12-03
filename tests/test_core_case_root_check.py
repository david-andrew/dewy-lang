"""A case that builds as an import can still fail as the program root."""
from tests.support import compiler  # noqa: F401 (fixture)
from tools import cases


def test_batch_requires_standalone_check(compiler, tmp_path, monkeypatch, capsys):
    root = tmp_path / 'cases'
    root.mkdir()
    sources = {
        'a_elo': (
            "expected=(mine:float64 theirs:float64):>float64=>1.0 / (1.0 + 10.0 ^ ((theirs - mine) / 400.0))\n"
            "main=()=>printl(fmt'.2f'(expected(1500 1400)))\n",
            '0.64\n',
        ),
        'integer_main': ('main=()=>{let zero=0 zero}\n', ''),
        'z_neighbor': ('main=()=>{let a=1/3 printl(a) printl(max(1 2))}\n', '1/3\n2\n'),
    }
    for name, (source, expected) in sources.items():
        (root / f'{name}.dewy').write_text('# modes: native\n' + source)
        (root / f'{name}.out').write_text(expected)
    chosen = cases.discover(root)
    monkeypatch.setenv('TMPDIR', str(tmp_path))
    monkeypatch.setenv('XDG_CACHE_HOME', str(tmp_path))
    monkeypatch.setattr(cases.tempfile, 'tempdir', None)
    runner = cases.Runner(compiler, tmp_path, cases.clean_environment())
    outcomes = runner.value_batch(chosen, 'native')
    assert len(outcomes) == len(chosen) and all(outcome.ok for outcome in outcomes), outcomes

    assert cases.run(compiler, chosen, workers=2) == 1
    report = capsys.readouterr().out
    # (a_elo once failed only standalone through an order-dependent overload cache; it now
    # resolves the same way in both, so only the entry-point check separates batch from root)
    assert 'FAIL a_elo' not in report
    assert 'FAIL integer_main [native]' in report and 'main gives back no exit code' in report
    assert '2 passed, 1 failed' in report


def test_root_check_uses_the_selected_build_configuration(compiler, tmp_path):
    path = tmp_path / 'mode.dewy'
    path.write_text('main=()=>{\n'
                    '    if $target =? "wasm32" and $build.mode =? "release" { printl("web") }\n'
                    '    else { missing() }\n'
                    '}\n')
    case = cases.parse(path, tmp_path)
    runner = cases.Runner(compiler, tmp_path, cases.clean_environment())
    assert runner.check_root(case, 'web-release')
    assert not runner.check_root(case, 'web')
    assert not runner.check_root(case, 'native-release')
    assert set(tmp_path.iterdir()) == {path}
