"""File operation handlers may handle Canceled locally or forward it explicitly."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def build(compiler, source):  # noqa: F811
    return subprocess.run([compiler, 'build', source, '-o', source.with_suffix('')],
                          capture_output=True, text=True, timeout=patience(60), check=False)


def test_void_function_handles_canceled(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'void.dewy'
    source.write_text('main = ():>void => {\n    let files = p".".walk ?? []\n    printl(files.length)\n}\n')
    built = build(compiler, source)
    assert built.returncode == 0, built.stderr


def test_declared_canceled_or_inferred_result_works(compiler, tmp_path):  # noqa: F811
    source = tmp_path / 'fine.dewy'
    source.write_text('count = ():>void | Canceled => {\n    let files = p".".walk or_throw<Canceled> ?? []\n    printl(files.length >=? 0)\n}\n'
                      'main = () => {\n    let names = p".".list or_throw<Canceled> ?? []\n    printl(names.length >=? 0)\n}\n')
    built = build(compiler, source)
    assert built.returncode == 0, built.stderr
