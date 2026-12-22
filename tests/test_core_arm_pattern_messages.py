"""Messages for a match arm written as an object pattern without field names, and for a union called.

compiler/dewy_reader.dewy: an object pattern part with no field name (`[e:error _]`) is reported at
that part, pointing to `( )` for positions, not as "could not parse" at the `match`.
compiler/unresolved_call_names.dewy: `Value(2)` for a union `Value` says the union is not a function
and that `2` is already a Value (no article for a member's name, no `int[...]` suggestion).
"""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

FALLIBLE = 'f = (x:int64):>int64 | error => if x >? 0 {x} else {error"neg"}\n'
UNNAMED = ('error: each part of an object pattern `[...]` names a field (`field:pattern`), and this one '
           'names none; to take a sequence\'s or a tuple\'s positions, write the pattern with `( )`')

CASES = {
    'sequence_arm': (FALLIBLE + '''main = () => {
    let r = match (f(1) f(-1)) {
        (a:int64 b:int64) => a + b
        [e:error _] => 0
        _ => 1
    }
    printl(r)
}
''', '5:18', UNNAMED),
    'single_value_arm': (FALLIBLE + '''main = () => {
    let r = match f(1) {
        [e:error _] => 0
        n:int64 => n
    }
    printl(r)
}
''', '4:18', UNNAMED),
    'union_called_with_literal': ('''Value:type = int | array<Value>
main = () => {
    let m:Value = [Value(2) Value(3)]
    printl(m)
}
''', '3:20', "error: 'Value' is a union (int | array<Value>), not a function: a value of any of its members "
             'is already a Value, so write `2` rather than `Value(2)`'),
    'union_called_with_name': ('''Value:type = int | array<Value>
main = () => {
    let x = 4
    let m:Value = Value(x)
    printl(m)
}
''', '4:19', 'so write the value itself rather than `Value(...)`'),
}


@pytest.mark.parametrize('name', sorted(CASES))
def test_message(compiler, tmp_path, name):  # noqa: F811
    source, place, message = CASES[name]
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    run = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=patience(30))
    text = run.stderr + run.stdout
    assert run.returncode != 0, text
    assert f'main.dewy:{place}: ' in text and message in text, text
    assert 'could not parse' not in text and ' a int ' not in text, text
