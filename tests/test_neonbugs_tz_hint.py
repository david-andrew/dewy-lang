"""Generic error unions do not emit the time-zone fold/gap hint (checks_compare_hints, checks_place_updates)."""
import subprocess
from pathlib import Path

from tests.support import compiler  # noqa: F401
from tests.test_core_editor import Client
from tests.waiting import patience


def test_error_union_arithmetic_has_no_timezone_hint(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'parse_add.dewy'
    text = (
        'parse = (s:string):>int | error => int(s)\n'
        'f = ():>int | error => parse("10") + 1 or_throw\n'
        'main = () => printl(f())\n'
    )
    source.write_text(text)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode != 0
    assert 'it may hold a failure instead of the int' in checked.stderr, checked.stderr
    assert 'fold=' not in checked.stderr, checked.stderr
    assert 'clock change' not in checked.stderr, checked.stderr
    assert 'zoned time' not in checked.stderr, checked.stderr

    client = Client(Path(compiler).resolve(strict=True), tmp_path)
    try:
        diags = client.set_text(source.as_uri(), text, 1)
        msgs = [d['message'] for d in diags]
        assert any('it may hold a failure instead of the int' in m for m in msgs), msgs
        assert all('fold=' not in m and 'clock change' not in m for m in msgs), msgs
    finally:
        client.close()


def test_error_union_assign_has_no_timezone_hint(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'parse_assign.dewy'
    source.write_text(
        'parse = (s:string):>int | error => int(s)\n'
        'main = () => { let x = 0; x = parse("10"); printl(x) }\n'
    )
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30), check=False)
    assert checked.returncode != 0
    assert 'fold=' not in checked.stderr, checked.stderr
    assert 'clock change' not in checked.stderr, checked.stderr
