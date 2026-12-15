"""A built program's relative paths keep the folder it was built in (decisions.md, 2026-12-06).
Run where that folder is missing, a file failure reaching main explains it
(lib/std/error_detail.jo, __error_path_help; lib/std/files.jo, __path_missing_base); where the
folder exists, as for `dewy file.dewy`, the error is unchanged."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PROGRAM = r'''main = () => {
    let argv = args
    let what = if argv.length >? 1 argv[1] else "read"
    if what =? "read" { let t = p"data/input.txt".read_text or_throw; printl(t) }
    if what =? "write" { p"out/x.txt".write_text("hi") or_throw; }
    if what =? "append" { append_file(p"log/x.txt".path "hi") or_throw; }
    if what =? "list" { let l = p"assets".list or_throw; printl(l.length) }
    if what =? "cwd" { let t = p"{cwd}/nope.txt".read_text or_throw; printl(t) }
    printl"done"
}
'''

HELP = '    help: relative paths in a built program start at the folder it was built in ({folder}), which is not on this machine; to start at the working directory write p"{{cwd}}/...", or embed the file with $include_bytes or embed_dir'


def run(program, what, cwd):
    return subprocess.run([str(program), what], cwd=cwd, capture_output=True, text=True, timeout=patience(60))


def test_missing_build_folder_explains_relative_paths(compiler, tmp_path):
    src = tmp_path / 'src'
    src.mkdir()
    (src / 'prog.dewy').write_text(PROGRAM)
    program = tmp_path / 'prog'
    built = subprocess.run([compiler, 'build', src / 'prog.dewy', '-o', program],
                           capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stderr

    # Where it was built, the folder is there: the error names the file and nothing more.
    here = run(program, 'read', tmp_path)
    assert here.returncode != 0
    assert 'reading file' in here.stderr and 'help:' not in here.stderr, here.stderr

    src.rename(tmp_path / 'moved')
    help_line = HELP.format(folder=src)
    for what, op, name in [('read', 'reading file', 'data/input.txt'), ('write', 'writing file', 'out/x.txt'),
                           ('append', 'appending to file', 'log/x.txt'), ('list', 'listing directory', 'assets')]:
        gone = run(program, what, tmp_path)
        assert gone.returncode != 0, (what, gone.stdout)
        lines = gone.stderr.splitlines()
        assert lines[-2] == f'    {op} {src}/{name}', (what, gone.stderr)
        assert lines[-1] == help_line, (what, gone.stderr)

    # A path from the working directory is not about the build folder.
    from_cwd = run(program, 'cwd', tmp_path)
    assert from_cwd.returncode != 0
    assert 'reading file' in from_cwd.stderr and 'help:' not in from_cwd.stderr, from_cwd.stderr
