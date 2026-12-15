"""The debug adapter gives Dewy the source path as its first argument."""

import os
import subprocess

import pytest

from tests.test_debug_adapter import debug  # noqa: F401
from tests.support import compiler  # noqa: F401
from tests.waiting import patience

PRINT_ARGS = """main = () => {
    loop arg in args() { printl(arg) }
}
"""


@pytest.mark.parametrize('no_debug', [False, True])
def test_debug_args_start_with_the_source(debug, no_debug):
    editor = debug(PRINT_ARGS, args=['two words', '--flag'], noDebug=no_debug)
    editor.dap.event('terminated')
    output = ''.join(event['body']['output'] for event in editor.dap.events
                     if event['event'] == 'output' and event['body'].get('category') == 'stdout')
    assert output.splitlines() == [str(editor.source), 'two words', '--flag']


def test_inherited_debug_environment_is_for_the_original_binary(compiler, tmp_path):
    source = tmp_path / 'child.dewy'
    source.write_text(PRINT_ARGS)
    child = tmp_path / 'child'
    subprocess.run([compiler, 'build', source, '-g', '-o', child], check=True, capture_output=True, timeout=patience(60))
    env = dict(os.environ, __DEWY_DEBUG_EXE=str(tmp_path / 'parent'),
               __DEWY_DEBUG_SOURCE=str(tmp_path / 'parent.dewy'))
    result = subprocess.run([child, 'argument'], env=env, check=True, capture_output=True, text=True, timeout=patience(10))
    assert result.stdout.splitlines() == [str(child), 'argument']
