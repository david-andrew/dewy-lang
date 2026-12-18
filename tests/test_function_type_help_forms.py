"""A bare function type in a parameter names both forms at once (compiler/dewy_reader.dewy):
one parameter, `f:(int:>int)`, and several, `f:((string int):>int)`; each compiles."""
import subprocess

from tests.support import compiler


def test_function_type_help_names_both_forms(compiler, tmp_path):
    path = tmp_path / 'f.dewy'
    path.write_text('scan = (f:(string int):>int s:string):>int => f(s 0)\nmain = () => printl(scan((t i) => i + t.length "ab"))\n')
    result = subprocess.run([compiler, 'check', path], capture_output=True, text=True)
    assert '`f:(int:>int)`, or with several parameters `f:((string int):>int)`' in result.stderr, result.stderr
    path.write_text('scan = (f:((string int):>int) s:string):>int => f(s 0)\nmain = () => printl(scan((t i) => i + t.length "ab"))\n')
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '2\n', ran.stdout + ran.stderr
    path.write_text('inc = (f:(int:>int) x:int):>int => f(x)\nmain = () => printl(inc((v) => v + 1 2))\n')
    ran = subprocess.run([compiler, 'run', path], capture_output=True, text=True)
    assert ran.returncode == 0 and ran.stdout == '3\n', ran.stdout + ran.stderr
