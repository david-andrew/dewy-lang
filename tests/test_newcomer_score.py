"""tools/newcomer.py: the newcomer first-draft score, its record and its output checks."""
import hashlib
import json
import shutil

import pytest

from tests.support import compiler  # noqa: F401  (fixture)
from tools import newcomer
from tools.cases import clean_environment

GOOD = 'main = () => printl"hello"\n'
REJECTED = 'main = () => {\n    let from = 1\n    printl(from)\n}\n'
WRONG = 'main = () => printl"goodbye"\n'
CRASHES = 'main = () => exit(3)\n'


def sweep(root, name, drafts, expected=None):
    directory = root / name
    (directory / 'expected').mkdir(parents=True)
    lines = []
    for stem, text in drafts.items():
        (directory / f'{stem}.dewy').write_text(text)
        lines.append(f'{hashlib.sha256(text.encode()).hexdigest()}  {stem}.dewy')
    (directory / 'first.sha256').write_text('\n'.join(lines) + '\n')
    for stem, text in (expected or {}).items():
        (directory / 'expected' / f'{stem}.out').write_text(text)
    return directory


def record(root, compiles):
    (root / 'record.json').write_text(json.dumps({'compiles': compiles}))


def test_the_tracked_drafts_match_their_frozen_hashes():
    sweeps = newcomer.sweeps(newcomer.NEWCOMER)
    assert [s.name for s in sweeps] == ['rosetta', 'sweep2']
    assert sum(len(list(s.glob('*.dewy'))) for s in sweeps) == 60
    assert [e for s in sweeps for e in newcomer.hash_errors(s)] == []


def test_the_record_names_only_tracked_drafts():
    drafts = {f'{s.name}/{p.stem}' for s in newcomer.sweeps(newcomer.NEWCOMER) for p in s.glob('*.dewy')}
    recorded = newcomer.load_record(newcomer.NEWCOMER)
    assert recorded and set(recorded) <= drafts


def test_an_edited_draft_is_reported(tmp_path):
    directory = sweep(tmp_path, 'one', {'a': GOOD, 'b': GOOD})
    (directory / 'a.dewy').write_text(GOOD + '\n')
    (directory / 'c.dewy').write_text(GOOD)
    (directory / 'b.dewy').unlink()
    assert newcomer.hash_errors(directory) == [
        'one/a.dewy: changed since it was frozen (sha256 differs)',
        'one/c.dewy: not in first.sha256',
        'one/b.dewy: listed in first.sha256 but missing',
    ]


def test_first_error_keeps_the_position_and_message():
    output = 'note: building\n/some/dir/x.dewy:3:14: error: `from` is a keyword\n/some/dir/x.dewy:9:1: error: later\n'
    assert newcomer.first_error(output) == '3:14: `from` is a keyword'
    assert newcomer.first_error('linker failed\n') == 'linker failed'
    assert newcomer.first_error('') == '(no output)'


def test_property_checks_accept_the_sweeps_outputs_and_reject_others():
    assert newcomer.monte_carlo_pi('3.1412\n') and not newcomer.monte_carlo_pi('3.3\n')
    assert not newcomer.monte_carlo_pi('pi\n')
    assert newcomer.running_statistics('5.0\n4.571428571428571\n')
    assert not newcomer.running_statistics('5.0\n4.0\n')
    perfect = '#########\n#.#.....#\n#.#.###.#\n#.#.#...#\n#.#.#.###\n#...#...#\n#########\n'  # sweep 2's
    assert newcomer.maze(perfect)
    assert not newcomer.maze(perfect.replace('#.#.#...#', '#...#...#'))  # a cycle
    assert not newcomer.maze(perfect.replace('#...#...#\n###', '#.#.#...#\n###'))  # a cut-off column
    rows = ['rolls: 3600'] + [f'{n} {(6 - abs(7 - n)) * 100} {"#" * (6 - abs(7 - n))}' for n in range(2, 13)]
    assert newcomer.dice('\n'.join(rows) + '\n')
    assert not newcomer.dice('\n'.join(rows[:-1]) + '\n')


def test_equivalent_exact_numbers_compare_equal(tmp_path):
    directory = sweep(tmp_path, 'sweep2', {}, {'csv_stats': 'mean: 13.5\n'})
    assert newcomer.output_problem('sweep2/csv_stats', directory, 'mean: 27/2\n', '') == ''
    assert newcomer.output_problem('sweep2/csv_stats', directory, 'mean: 13\n', '') != ''
    (directory / 'expected' / 'csv_stats.err').write_text('replacements: 2\n')
    assert 'stderr' in newcomer.output_problem('sweep2/csv_stats', directory, 'mean: 13.5\n', '')


def test_the_score_passes_and_a_new_compile_is_reported_then_recorded(compiler, tmp_path, capsys):
    sweep(tmp_path, 'one', {'good': GOOD, 'rejected': REJECTED}, {'good': 'hello\n'})
    assert newcomer.run(compiler, root=tmp_path) == 0
    out = capsys.readouterr().out
    assert 'one/rejected' in out and '2:9: `from` is a keyword' in out
    assert 'Newcomer score: 1/2 first drafts compile as written' in out
    assert 'Now compiling, not in record.json (1): one/good' in out
    assert newcomer.run(compiler, root=tmp_path, record=True) == 0
    assert json.loads((tmp_path / 'record.json').read_text()) == {'compiles': {'one/good': 'correct'}}
    capsys.readouterr()
    assert newcomer.run(compiler, root=tmp_path) == 0
    assert 'Now compiling' not in capsys.readouterr().out


def test_a_recorded_draft_that_stops_compiling_fails_with_its_new_error(compiler, tmp_path, capsys):
    sweep(tmp_path, 'one', {'good': GOOD, 'rejected': REJECTED})
    record(tmp_path, {'one/good': 'correct', 'one/rejected': 'correct'})
    assert newcomer.run(compiler, root=tmp_path) == 1
    assert 'one/rejected no longer compiles: 2:9: `from` is a keyword' in capsys.readouterr().err
    # A deliberate drop is recorded by name, and the score check passes again.
    assert newcomer.run(compiler, root=tmp_path, record=True) == 0
    assert 'Recorded: one/rejected no longer compiles' in capsys.readouterr().out
    assert newcomer.load_record(tmp_path) == {'one/good': 'correct'}
    assert newcomer.run(compiler, root=tmp_path) == 0


def test_a_wrong_run_fails_unless_recorded(compiler, tmp_path, capsys):
    sweep(tmp_path, 'one', {'wrong': WRONG, 'crashes': CRASHES}, {'wrong': 'hello\n', 'crashes': '4\n'})
    record(tmp_path, {'one/wrong': 'correct'})
    assert newcomer.run(compiler, root=tmp_path) == 1
    err = capsys.readouterr().err
    assert 'one/wrong compiles but its run is wrong: output differs from expected/wrong.out' in err
    assert 'one/crashes compiles but its run is wrong: exit status' in err
    # A draft whose own bug is the wrong output is recorded as such and then passes.
    assert newcomer.run(compiler, root=tmp_path, record=True) == 0
    recorded = newcomer.load_record(tmp_path)
    assert recorded['one/wrong'] == 'output differs from expected/wrong.out'
    assert recorded['one/crashes'].startswith('exit status')
    assert newcomer.run(compiler, root=tmp_path) == 0


def test_an_edited_draft_fails_the_score(compiler, tmp_path, capsys):
    directory = sweep(tmp_path, 'one', {'good': GOOD})
    (directory / 'good.dewy').write_text(GOOD.replace('hello', 'hi'))
    assert newcomer.run(compiler, root=tmp_path) == 1
    assert 'one/good.dewy: changed since it was frozen' in capsys.readouterr().err
    assert newcomer.run(compiler, root=tmp_path, record=True) == 1
    assert not (tmp_path / 'record.json').exists()


def test_runs_see_the_sweeps_input_files_and_arguments(compiler, tmp_path, monkeypatch):
    reader = ('main = (argv:array<string>):>void | Canceled => {\n'
              '    let name = argv.get(1) ?? return\n'
              '    printl(p"{cwd}/{name}".read_text ?? "unreadable")\n'
              '}\n')
    directory = sweep(tmp_path, 'one', {'reader': reader}, {'reader': 'data\n\n'})
    (directory / 'fixtures').mkdir()
    (directory / 'fixtures' / 'in.txt').write_text('data\n')
    monkeypatch.setitem(newcomer.ARGUMENTS, 'one/reader', ['fixtures/in.txt'])
    result = newcomer.evaluate(compiler, directory / 'reader.dewy', tmp_path / 'scratch', clean_environment())
    assert (result.compiles, result.run) == (True, 'correct'), result
