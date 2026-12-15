"""(provisional) A tuple type called on an array (compiler/tuple_reader.dewy): its parts as a
tuple, or a ValidationError naming the count, which `or_throw` reports."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def run(compiler, tmp_path, text):
    source = tmp_path / 'tuple.dewy'
    source.write_text(text)
    return subprocess.run([compiler, 'run', source], capture_output=True, text=True, timeout=patience(120))


def test_tuple_reader_parts_and_failure(compiler, tmp_path):
    ran = run(compiler, tmp_path, '''main = () => {
    let [a b] = [string string]("k v".split) or_throw
    printl("{a}={b}")
    printl([string string]("x".split))
}
''')
    assert ran.returncode == 0, ran.stderr
    assert ran.stdout == 'k=v\nValidationError[message="expected 2 parts, found 1" input="1 parts"]\n', ran.stdout


def test_tuple_reader_leaves_other_calls(compiler, tmp_path):
    # (an array of values is still not callable)
    ran = run(compiler, tmp_path, 'main = () => printl([1 2](3))\n')
    assert ran.returncode != 0 and 'cannot call' in ran.stderr, ran.stderr
