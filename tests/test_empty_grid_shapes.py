"""Shape-directed construction in checks_value_hooks, facts_capture, nd_contract_ops and proof_check."""

import subprocess
from textwrap import indent

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.test_core_editor_diagnostic_help import messages
from tests.test_core_editor_features import Client, hover_text, position
from tests.waiting import patience


CASES = ROOT / 'tests/cases/empty_grid'


@pytest.mark.parametrize('source', sorted(CASES.glob('*.dewy')), ids=lambda p: p.stem)
@pytest.mark.parametrize('mode', ['--debug', '--release'])
def test_empty_grid_shapes_with_proof_checks(compiler, tmp_path, source, mode, monkeypatch):
    executable = tmp_path / source.stem
    report = tmp_path / 'proof-sites'
    monkeypatch.setenv('DEWY_PROOF_REPORT', str(report))
    subprocess.run([compiler, '--internal-proof-check', 'build', source, mode, '-o', executable],
                   capture_output=True, check=True, timeout=patience(90))
    run = subprocess.run([executable], capture_output=True, check=True, timeout=patience(15))
    assert run.stdout == source.with_suffix('.out').read_bytes()
    assert run.stderr == b''
    if source.stem == 'stacked_shapes':
        line = next(i for i, text in enumerate(source.read_text().splitlines(), 1) if 'stack(no_frames)' in text)
        assert f'shape contract\t{source}:{line}' in report.read_text().splitlines()


FRAME_WRITERS = """
replace = <T>(@xs:array<T> value:T):>void => {
    if xs.length >? 0 { xs[0] = value }
}
invoke = (g:(():>void)):>void => { g() }
append = <T>(@xs:array<T> x:T):>void => { xs.push(x) }
replace_later = <T>(value:T @xs:array<T>):>void => { replace(@xs value) }
"""


@pytest.mark.parametrize(('write', 'frames'), [
    ('replace(@frames wrong)', 'frames'),
    ('let change = ($capture @frames) => { replace(@frames wrong) }\nchange()', 'frames'),
    ('invoke(($capture @frames):>void => { replace(@frames wrong) })', 'frames'),
    ('let ignored = 0\n[frames ignored] = [[wrong] 1]', 'frames'),
    ('append(@frames wrong)', 'frames'),
    ('{ defer { frames[0] = wrong } }', 'frames'),
    ('loop @frame in frames { frame = wrong }', 'frames'),
    ('frames[0] = wrong\nlet saved = frames\nframes[0] = original', 'saved'),
    ('frames.extend(frames)', 'frames'),
    ('replace_later(wrong @frames)', 'frames'),
    ('loop i in [0..0] { frames[i] = wrong }', 'frames'),
    ('frames.clear()', 'frames'),
], ids=['place', 'capture', 'handle', 'unpack', 'callee', 'defer', 'place-loop',
        'copy', 'self-extend', 'later-argument', 'inclusive-bound', 'empty'])
def test_declared_stack_checks_current_frames(compiler, tmp_path, write, frames):
    source = tmp_path / 'stack.dewy'
    source.write_text(FRAME_WRITERS + """\
main = () => {
    let original = fill(int64(0) 0 4)
    let wrong = fill(int64(0) 0 5)
    let frames = [original]
""" + indent(write, '    ') + f"""
    let grid:array<int64 length=[1 0 4]> = stack({frames})
    printl(grid.length)
}}
""")
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(90))
    errors = [line for line in result.stderr.splitlines() if 'error:' in line]
    assert result.returncode == 1 and len(errors) == 1, result.stderr
    assert 'array shape/index contract' in errors[0] and 'stack' in errors[0]


def test_declared_stack_checks_frames_after_global_write(compiler, tmp_path):
    source = tmp_path / 'stack.dewy'
    source.write_text("""\
let frames = [fill(int64(0) 0 4)]
replace_global = ():>void => { frames.clear(); frames.push(fill(int64(0) 0 5)) }
main = () => {
    replace_global()
    let grid:array<int64 length=[1 0 4]> = stack(frames)
    printl(grid.length)
}
""")
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(90))
    errors = [line for line in result.stderr.splitlines() if 'error:' in line]
    assert result.returncode == 1 and len(errors) == 1, result.stderr
    assert 'array shape/index contract' in errors[0] and 'stack' in errors[0]


def test_inferred_grid_width_requires_a_row(compiler, tmp_path):
    source = tmp_path / 'rows.dewy'
    source.write_text("""\
make = (keep:bool):>void => {
    let rows = ["a b".split(" ")]
    let selected = [loop row in rows if keep and row.length =? 2 row]
    let inferred:array<string length=[_ _]> = selected
    let n = inferred.length[0]
    let grid:array<string length=[n 2]> = inferred
    printl(grid.length)
}
main = () => { make(false) }
""")
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(90))
    assert result.returncode == 1, result.stderr
    assert 'inferred.length[1] matches its declared extent' in result.stderr


@pytest.mark.parametrize(('write', 'rows', 'height'), [
    ('append(@rows item)', 'rows', 0),
    ('let change = ($capture @rows) => { rows.push(item) }\nchange()', 'rows', 0),
    ('invoke(($capture @rows):>void => { rows.push(item) })', 'rows', 0),
    ('let ignored = 0\n[rows ignored] = [[item] 1]', 'rows', 0),
    ('append_and_clear(@rows item)', 'rows', 0),
    ('{ defer { rows.push(item) } }', 'rows', 0),
    ('let lists = [rows]\nloop @xs in lists { xs.push(item) }\nrows = lists[0]', 'rows', 0),
    ('rows.push(item)\nlet saved = rows\nrows.clear()', 'saved', 0),
    ('rows.push(item)\nrows.extend(rows)', 'rows', 0),
    ('append_later(item @rows)', 'rows', 0),
    ('loop _ in [0..0] { rows.push(item) }', 'rows', 0),
    ('rows.clear()', 'rows', 1),
], ids=['place', 'capture', 'handle', 'unpack', 'callee', 'defer', 'place-loop',
        'copy', 'self-extend', 'later-argument', 'inclusive-bound', 'empty'])
def test_comprehension_checks_current_source(compiler, tmp_path, write, rows, height):
    source = tmp_path / 'comprehension.dewy'
    source.write_text(FRAME_WRITERS + """
append_later = <T>(x:T @xs:array<T>):>void => { xs.push(x) }
append_and_clear = <T>(@xs:array<T> x:T):>void => { xs.clear(); xs.push(x) }
main = () => {
    let item = [int64(1)]
    let rows:array<array<int64>> = []
""" + indent(write, '    ') + f"""
    let grid:array<int64 length=[{height} 1]> = [loop p in {rows} if p.length =? 1 p]
    printl(grid.length)
}}
""")
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(90))
    errors = [line for line in result.stderr.splitlines() if 'error:' in line]
    assert result.returncode == 1 and len(errors) == 1, result.stderr
    assert f'it needs {height} rows' in errors[0]


def test_comprehension_checks_source_after_global_write(compiler, tmp_path):
    source = tmp_path / 'comprehension.dewy'
    source.write_text("""
let rows:array<array<int64>> = []
start_rows = ():>void => { rows.push([int64(1)]) }
main = () => {
    start_rows()
    let grid:array<int64 length=[0 1]> = [loop p in rows if p.length =? 1 p]
    printl(grid.length)
}
""")
    result = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(90))
    errors = [line for line in result.stderr.splitlines() if 'error:' in line]
    assert result.returncode == 1 and len(errors) == 1, result.stderr
    assert 'it needs 0 rows' in errors[0]


def test_declared_stack_shape_diagnostic_reaches_hover(compiler, tmp_path):
    source = """
main = () => {
    let frames = [fill(int64(0) 0 5)]
    let grid:array<int64 length=[1 0 4]> = stack(frames)
    printl(grid.length)
}
"""
    path = tmp_path / 'frames.dewy'
    client = Client(compiler, tmp_path)
    try:
        diagnostics = messages(client, tmp_path, source, name=path.name, later=True)
        message = 'the stacked frames have the declared shape'
        assert any(message in diag for diag in diagnostics), diagnostics
        hovered = hover_text(client, {
            'textDocument': {'uri': path.as_uri()},
            'position': position(source, 'stack(frames)', 0),
        })
        assert hovered and message in hovered, hovered
    finally:
        client.close()
