"""Looking up a path's size does not open a FIFO for blocking input."""

import os
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='requires POSIX named pipes')
@pytest.mark.core_quick
def test_path_size_of_fifo_without_writer(compiler, tmp_path):
    os.mkfifo(tmp_path / 'pipe')
    (tmp_path / 'regular').write_bytes(b'abc')
    source = tmp_path / 'size.dewy'
    source.write_text('''main = () => {
    printl(p"pipe".size is? FileError)
    printl(p"regular".size or_throw)
}
''')

    binary = tmp_path / 'size'
    built = subprocess.run([compiler, 'build', source, '-o', binary],
                           capture_output=True, text=True, timeout=patience(30))
    assert built.returncode == 0, built.stderr
    run = subprocess.run([binary], capture_output=True, text=True, timeout=patience(10))
    assert run.returncode == 0, run.stderr
    assert run.stdout == 'true\n3\n'
