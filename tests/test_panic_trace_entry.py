"""A panic's trace ends at main: the entry the compiler wraps around main is no frame."""
import subprocess
from tests.support import compiler  # noqa: F401


def test_trace_ends_at_main(compiler, tmp_path):
    source = tmp_path / 'entry.dewy'
    source.write_text('$runtime_checks\npick = (xs:array<int> i:int) => xs[i]\n'
                      'let main = () => {\n    printl(pick([1 2] 5))\n}\n')
    binary = tmp_path / 'entry'
    built = subprocess.run([compiler, 'build', source, '-o', binary], capture_output=True, text=True)
    assert built.returncode == 0, built.stderr
    ran = subprocess.run([binary], capture_output=True, text=True)
    frames = [line.strip() for line in ran.stderr.splitlines() if line.startswith('    ')]
    assert ran.returncode == 101, ran.stderr
    assert frames == ['in pick (entry.dewy:2)', 'called from main (entry.dewy:4)'], ran.stderr
