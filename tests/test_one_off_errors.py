"""Exercise compiler/one_off_errors.dewy through the compiler and editor entry points."""
import subprocess

import pytest

from tests.support import ROOT, compiler
from tests.test_core_editor_diagnostic_help import client, messages
from tests.test_core_editor_features import at, hover_text
from tests.waiting import patience

PROGRAMS = ROOT / 'docs/design/proposals/advent-of-code/day01-round2-programs'
CASES = ROOT / 'tests/cases/one_off_errors'


def test_impossible_selector_help(client, tmp_path):
    source = (CASES / 'selector_type.dewy').read_text()
    diagnostics = messages(client, tmp_path, source)
    assert any('no error in this program matches error & [bit:string]' in message
               and '\nhelp: ' in message and 'has bit:int64' in message
               for message in diagnostics), diagnostics


def test_inferred_shape_in_editor(client, tmp_path):
    source = '''read=(bit:int64)=>error"end" & [bit=bit]
main=()=>{ printl(read(3)) }
'''
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    diagnostics = client.set_text(path.as_uri(), source, 1)
    assert not [d for d in diagnostics if d['severity'] == 1], diagnostics
    shape = 'error & [bit:int64 message:string]'
    assert shape in hover_text(client, at(path, source, 'read(3)'))
    help_result = client.request('textDocument/signatureHelp', at(path, source, 'read(3)', 5))
    assert shape in help_result['signatures'][0]['label']


def test_exit_code_table_groups_shapes(compiler, tmp_path):
    source = tmp_path / 'main.dewy'
    source.write_text('''Offline:type = type of error
main = () => {
    if args.length =? 1 return error"usage"
    if args.length =? 2 return error & [bit=3]
    return Offline
}
''')
    result = subprocess.run([compiler, 'build', '--exit-codes', source, '-o', tmp_path / 'program'],
                            check=True, capture_output=True, text=True, timeout=patience(60))
    assert result.stdout.splitlines() == [
        '0 success', '1 error (one-off: error"…", error & […])', '2 Offline', '101 a panic',
    ]


@pytest.mark.parametrize('name,input_name,data,argv,code,output', [
    ('cli1_wc', None, '', [], 1, 'error: no files given (try --help)'),
    ('cli3_column', 'data.csv', 'item,qty,price\napple,2,3\n', ['data.csv', 'cost'], 1,
     '''error: no column 'cost' (columns=["item" "qty" "price"])'''),
    ('day01', 'input', '12\n7\n12\n7\n', [], 1, 'error: need 3 distinct values, found 2 (counts='),
    ('p01_calories', 'inputs/p01.txt', '9\n', [], 1, 'error: need at least 3 elves, found 1'),
    ('ctx_sumfiles', None, '', [], 2, 'error: usage: sumfiles FILE...'),
    ('ctx_sumfiles', 'bad.txt', '2x\n', ['bad.txt'], None,
     '''error: NotAnInteger: '2x' is not a whole number (file="bad.txt")'''),
    ('p09_bits', 'inputs/p09.txt', '8A004A801A8002F478\nD2\n', [], 0, 'D2: bad packet at bit 6: packet truncated'),
    ('p03_binary', 'inputs/p03.txt', '0110\n010\n', [], 1, 'error: row 2 has 3 bits, expected 4'),
    ('p05_passwords', 'inputs/p05.txt', 'a b c\n1-3 a: abcde\n', [], 0, "line 1, field 1: bad range 'a'"),
    ('p07_sections', 'inputs/p07.txt', '1-3,4-6\nwrong\n', [], 1, "error: 'wrong' is not two ranges (line=2)"),
    ('p11_trebuchet', 'inputs/p11.txt', '1x3\neightwothree\n', [], 0,
     'part 1: skipped, no digits (line=2 text="eightwothree")'),
])
def test_round_two_program(compiler, tmp_path, name, input_name, data, argv, code, output):
    if input_name:
        path = tmp_path / input_name
        path.parent.mkdir(exist_ok=True)
        path.write_text(data)
    binary = tmp_path / 'program'
    source = PROGRAMS / f'{name}.dewy'
    if name in ('p01_calories', 'ctx_sumfiles'):
        text = source.read_text()
        source = tmp_path / source.name
        if name == 'p01_calories':
            # The length proof for `totals` does not transfer to `sizes`.
            text = '$runtime_checks\n' + text
        else:
            # File reads can also return Canceled, a sibling of error.
            text = text.replace('            e:error =>',
                                '            c:Canceled => return c\n            e:error =>')
        source.write_text(text)
    else:
        # (built beside its input: a relative path starts at the program's own folder)
        copy = tmp_path / source.name
        copy.write_text(source.read_text())
        source = copy
    subprocess.run([compiler, 'build', source, '-o', binary],
                   check=True, capture_output=True, text=True, timeout=patience(60))
    run = subprocess.run([binary, *argv], cwd=tmp_path, capture_output=True, text=True, timeout=patience(15))
    if code is None:
        # The forwarded kind must keep the code it had before adding the filename.
        bare = tmp_path / 'bare.dewy'
        bare.write_text(source.read_text().replace('return e & [file=name]', 'return e'))
        subprocess.run([compiler, 'build', bare, '-o', binary],
                       check=True, capture_output=True, text=True, timeout=patience(60))
        original = subprocess.run([binary, *argv], cwd=tmp_path, capture_output=True, timeout=patience(15))
        code = original.returncode
        assert 1 < code < 101, original.stderr
    assert run.returncode == code, (run.stdout, run.stderr)
    if name == 'p09_bits':
        assert '8A004A801A8002F478: versions 16, value 15' in run.stdout
    assert output in (run.stderr + run.stdout)
