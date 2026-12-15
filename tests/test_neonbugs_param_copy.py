"""Record/array value parameter writes warn with the @param:Type place form (checker_local_warnings, checks_thin)."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def test_record_param_copy_write_suggests_place_param(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'move.dewy'
    text = (
        'Point:type = [x:int y:int]\n'
        'move = (p:Point) => { p.x += 1 }\n'
        'main = () => { let p = Point[1 2]; move(p); printl(p.x) }\n'
    )
    source.write_text(text)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert "'p' is changed here but never read" in checked.stderr, checked.stderr
    assert '@p:Point' in checked.stderr, checked.stderr
    assert 'loop @e in xs' not in checked.stderr, checked.stderr

    # Verify the same diagnostic is reported through LSP.
    client = Client(Path(compiler).resolve(strict=True), tmp_path)
    try:
        diags = client.set_text(source.as_uri(), text, 1)
        msgs = [d['message'] for d in diags]
        assert any('@p:Point' in m and 'loop @e in xs' not in m for m in msgs), msgs
    finally:
        client.close()


def test_record_param_by_place_or_returned_has_no_copy_warning(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'ok.dewy'
    source.write_text(
        'Point:type = [x:int y:int]\n'
        'move_in_place = (@p:Point) => { p.x += 1 }\n'
        'moved = (p:Point):>Point => { p.x += 1; p }\n'
        'main = () => { let p = Point[1 2]; move_in_place(@p); let q = moved(p); printl(q.x) }\n'
    )
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    assert 'is changed here but never read' not in checked.stderr, checked.stderr
