"""`a[end] = v` that may be out of bounds is said as written (compiler/witness_ops.dewy):
`a[end]` needs `a.length >? 0`, never "the loop's read of `a`" outside any loop.
The named check compiles and runs."""
import subprocess

from tests.support import compiler

SOURCE = '''g = (@a:array<string>):>void => {{
    if a.length >? 3 {{a.clear()}}
}}
f = (@a:array<string>):>void => {{
    if a.length =? 0 {{return}}
    g(@a)
    {store}
}}
main = () => {{
    let xs = ["a"]
    f(@xs)
    printl(xs)
}}
'''


def test_end_update_is_said_as_written(compiler, tmp_path):
    path = tmp_path / 'e.dewy'
    path.write_text(SOURCE.format(store='a[end] = "y"'))
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert 'error: cannot prove `a[end]` is in bounds: `a[end]` needs `a.length >? 0`' in result.stderr, result.stderr
    assert "loop's read" not in result.stderr, result.stderr
    assert '(`if a.length >? 0 …`)' in result.stderr, result.stderr
    path.write_text(SOURCE.format(store='if a.length >? 0 {a[end] = "y"}'))
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '["y"]\n', ran.stdout + ran.stderr
