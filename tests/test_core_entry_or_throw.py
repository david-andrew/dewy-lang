"""Top-level propagation uses the same entry reporting and editor diagnostics as main."""
import subprocess
from pathlib import Path

from tests.support import compiler
from tests.test_core_editor_diagnostic_help import client, messages
from tests.waiting import patience


CASES = Path(__file__).parent / 'cases' / 'entry_or_throw'


def test_check_fallible_initializer(compiler, tmp_path):
    source = tmp_path / 'script.dewy'
    source.write_text('E:type=type of error\nf=():>int64|E=>E\n'
                      'let x=f() or_throw\nmain=():>void=>{printl(x)}\n')
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(30))
    assert checked.returncode == 0, checked.stdout + checked.stderr


def test_debug_error_payload_and_exit_code(compiler, tmp_path):
    binary = tmp_path / 'fields'
    subprocess.run([compiler, 'build', CASES / 'fields.dewy', '-g', '-o', binary],
                   capture_output=True, text=True, check=True, timeout=patience(60))
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(30))
    assert (ran.returncode, ran.stdout, ran.stderr) == (
        42, '', 'error: BadRow[message="missing column" row=7 exit_code=42]\n')


def test_import_help_reaches_the_editor(client, tmp_path):
    (tmp_path / 'success.dewy').write_text((CASES / 'success.dewy').read_text())
    found = messages(client, tmp_path, (CASES / 'import_rejected.dewy').read_text())
    assert any('cannot import success' in message and 'success.dewy:9:' in message and
               'help: move the code using `or_throw` into a function' in message.split('\n')[-1]
               for message in found), found


def test_script_and_explicit_main_share_exit_codes(compiler, tmp_path):
    source = tmp_path / 'mixed.dewy'
    source.write_text('''Setup:type=type of error & [message:string]
Missing:type=type of error
read_value=(bad:bool):>int64|Setup=>{
    if bad return Setup["setup failed"]
    return 12
}
value=read_value(args.length >? 1) or_throw
main=():>void|Missing=>{
    printl(value)
    return Missing
}
''')
    binary = tmp_path / 'mixed'
    subprocess.run([compiler, 'build', source, '-o', binary], check=True, timeout=patience(60))
    for args, expected in [([], (1, '12\n', 'error: Missing\n')),
                           (['bad'], (2, '', 'error: Setup: setup failed\n'))]:
        ran = subprocess.run([binary, *args], capture_output=True, text=True, timeout=patience(30))
        assert (ran.returncode, ran.stdout, ran.stderr) == expected
    table = subprocess.check_output([compiler, 'build', source, '--exit-codes'], text=True, timeout=patience(60))
    assert table.splitlines() == ['0 success', '1 Missing', '2 Setup', '101 a panic']
