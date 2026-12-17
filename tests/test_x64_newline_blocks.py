"""Block boundaries and full output buffers in compiler/x64_emit.dewy."""
import os
import subprocess

from tests.support import compiler  # noqa: F401
from tests.test_selfhost_line_table import FIXTURES, build, oracle
from tests.waiting import patience


def test_release_newline_blocks(compiler, tmp_path):
    binary = build(compiler, FIXTURES / 'line_table_dewy.dewy', tmp_path / 'lines', True)
    texts = []
    for width in (32, 64):
        for length in (width - 1, width, width + 1, 2 * width, 2 * width + 15):
            texts.extend(('x' * length, '\n' * length, 'x' * (length - 1) + '\n'))
        # Leave room for the unchecked loop, then exercise each pair count
        # and odd tail. The following block must start at the right slot.
        for hits in range(width + 1):
            texts.append('x' * (width - hits) + '\n' * hits + 'x\n' + 'z' * 2048)
        # Resume with a nonzero input offset after filling the line table.
        texts.append('\n' * (5 * width + 3) + 'x' * width + '\n' + 'ab\n' * width)
        texts.append(('\n' + 'z' * (width - 2) + '\n') * 7)
    paths = []
    for i, text in enumerate(texts):
        path = tmp_path / f'input{i}'
        path.write_bytes(text.encode())
        paths.append(path)
    expected = oracle(texts)
    env = os.environ.copy()
    env.pop('DEWY_NO_AVX', None)
    for mode in ('native', 'sse2'):
        if mode == 'sse2':
            env['DEWY_NO_AVX'] = '1'
        ran = subprocess.run([binary, *paths], capture_output=True, text=True,
                             env=env, timeout=patience(60))
        assert ran.returncode == 0, ran.stderr
        assert ran.stdout == expected, mode
