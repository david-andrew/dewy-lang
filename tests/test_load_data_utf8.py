"""load_data gives InvalidUtf8 for kept data that is not UTF-8 text, as read_text does for a file
(lib/std/save.jo load_data); `?? fallback` covers it, and valid text reads as it was kept."""
import os
import subprocess

from tests.support import compiler  # noqa: F401 (fixture)
from tests.waiting import patience

PROGRAM = '''main=()=>{
    let kept=load_data("raw")
    if kept is? InvalidUtf8 printl"raw: InvalidUtf8" else printl"raw: {kept ?? "none"}"
    printl"fallback: {load_data("raw") ?? "fallback"}"
    printl"missing: {load_data("missing") ?? "none"}"
    save_data("text" "café");
    printl"text: {load_data("text") ?? "?"}"
}
'''


def test_load_data_not_utf8(compiler, tmp_path):
    source = tmp_path / 'kept.dewy'
    source.write_text(PROGRAM)
    binary = tmp_path / 'kept'
    built = subprocess.run([compiler, 'build', source, '-o', binary], capture_output=True, text=True, timeout=patience(120))
    assert built.returncode == 0, built.stdout + built.stderr
    saves = tmp_path / 'saves'
    (saves / 'kept').mkdir(parents=True)
    (saves / 'kept' / 'raw').write_bytes(b'a\xffb')
    ran = subprocess.run([binary], capture_output=True, timeout=patience(20), env=dict(os.environ, DEWY_SAVE_DIR=str(saves)))
    assert ran.returncode == 0, ran.stdout + ran.stderr
    assert ran.stdout.decode().splitlines() == ['raw: InvalidUtf8', 'fallback: fallback', 'missing: none', 'text: café']
