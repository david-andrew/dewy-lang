"""D63 (compiler/file_relative_paths.dewy, compiler/path_call_text.dewy): `p"…"` starts at the folder of the file it is written in; `p"{cwd}/…"` at the working
directory. Here: a built program moved away and run from elsewhere keeps the folder it was built
in; a program on standard input and the REPL start in the working directory; the editor's fix for
a command-line path; a Windows drive-relative literal. (Golden cases: tests/cases/file_paths.)"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.repl_pty import run_repl
from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience

WARNING = 'this path comes from the command line'

READER = '''main=(argv:array<string>):>void=>{
    match p"data/greeting.txt".read_text { text:string => print(text)  _ => printl"missing" }
    match p"{cwd}/{argv[1]}".read_text { text:string => print(text)  _ => printl"missing" }
}
'''


def test_built_program_keeps_its_build_folder(compiler, tmp_path):
    source = tmp_path / 'src' / 'main.dewy'
    (source.parent / 'data').mkdir(parents=True)
    source.write_text(READER.replace('argv[1]', 'argv.get(1) ?? "x"'))
    (source.parent / 'data' / 'greeting.txt').write_text('beside the source\n')
    built = tmp_path / 'build' / 'app'
    built.parent.mkdir()
    made = subprocess.run([compiler, 'build', source, '-o', built], capture_output=True, text=True, timeout=patience(300))
    assert made.returncode == 0, made.stdout + made.stderr
    elsewhere = tmp_path / 'bin'
    elsewhere.mkdir()
    shutil.move(built, elsewhere / 'app')
    work = tmp_path / 'work'
    work.mkdir()
    (work / 'mine.txt').write_text('in the working directory\n')
    for typed in ('mine.txt', str(work / 'mine.txt')):
        ran = subprocess.run([elsewhere / 'app', typed], cwd=work, capture_output=True, text=True, timeout=patience(60))
        assert ran.returncode == 0, ran.stdout + ran.stderr
        assert ran.stdout == 'beside the source\nin the working directory\n', ran.stdout


def test_stdin_program_starts_in_the_working_directory(compiler, tmp_path):
    (tmp_path / 'here.txt').write_text('found\n')
    program = 'printl(p"here.txt")\nmatch p"here.txt".read_text { text:string => print(text)  _ => printl"missing" }\n'
    ran = subprocess.run([compiler], input=program, cwd=tmp_path, capture_output=True, text=True, timeout=patience(300),
                         env={**os.environ, 'TMPDIR': str(tmp_path)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout == 'here.txt\nfound\n', ran.stdout


def test_repl_starts_in_the_working_directory(compiler, tmp_path):
    (tmp_path / 'here.txt').write_text('found')
    ran = run_repl(compiler, 'match p"here.txt".read_text { text:string => print(text)  _ => printl"missing" }\n:quit\n', tmp_path, {'TMPDIR': str(tmp_path)})
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert 'found' in ran.stdout, ran.stdout + ran.stderr


@pytest.mark.parametrize('text', ['p(argv[1])', 'p"{argv[1]}"'])
def test_argv_path_warns_and_cwd_does_not(compiler, tmp_path, text):
    source = tmp_path / 'main.dewy'
    guarded = 'main=(argv:array<string>):>void=>{{\n    if argv.length <=? 1 {{return}}\n    printl({}.exists)\n}}\n'
    source.write_text(guarded.format(text))
    ran = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(300))
    assert WARNING in ran.stderr and 'p"{cwd}/{argv[1]}"' in ran.stderr, ran.stderr
    source.write_text(guarded.format('p"{cwd}/{argv[1]}"'))
    ran = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(300))
    assert ran.returncode == 0 and 'warning' not in ran.stderr, ran.stderr


def test_drive_relative_literal_is_an_error_on_windows(compiler, tmp_path):
    source = tmp_path / 'main.dewy'
    source.write_text('main=():>void=>printl(p"C:notes.txt")\n')
    ran = subprocess.run([compiler, 'build', source, '-o', tmp_path / 'app', '--target', 'x86_64-windows'],
                         capture_output=True, text=True, timeout=patience(300))
    assert ran.returncode != 0 and 'current folder on drive C' in ran.stderr, ran.stdout + ran.stderr
    ran = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(300))
    assert ran.returncode == 0, ran.stderr


def test_editor_fixes_an_argv_path(tmp_path):
    value = os.environ.get('DEWY_CORE_COMPILER')
    if not value:
        pytest.skip('set DEWY_CORE_COMPILER for the editor checks')
    source = tmp_path / 'main.dewy'
    source.write_text('main=():>void=>exit(0)')
    client = Client(Path(value).resolve(strict=True), tmp_path)
    try:
        for written, fixed in (('p(argv[1])', 'p"{cwd}/{argv[1]}"'),
                               ('p"{argv.get(1) ?? "in.txt"}"', 'p"{cwd}/{argv.get(1) ?? "in.txt"}"')):
            text = ('main=(argv:array<string>):>void=>{\n    if argv.length <=? 1 {return}\n'
                    f'    let f={written}\n    printl(f)\n}}\n')
            diagnostics = client.set_text(source.as_uri(), text, 1)
            warnings = [d for d in diagnostics if d['severity'] == 2 and WARNING in d['message']]
            assert len(warnings) == 1, diagnostics
            actions = client.request('textDocument/codeAction', {
                'textDocument': {'uri': source.as_uri()}, 'range': warnings[0]['range'],
                'context': {'diagnostics': warnings},
            })
            assert len(actions) == 1, actions
            edits = actions[0]['edit']['changes'][source.as_uri()]
            start, end = {'line': 2, 'character': 10}, {'line': 2, 'character': 10 + len(written)}
            assert edits == [{'range': {'start': start, 'end': end}, 'newText': fixed}], edits
            diagnostics = client.set_text(source.as_uri(), text.replace(written, fixed), 2)
            assert not [d for d in diagnostics if WARNING in d['message'] or d['severity'] == 1], diagnostics
    finally:
        client.close()
