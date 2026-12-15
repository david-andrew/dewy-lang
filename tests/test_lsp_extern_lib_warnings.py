"""A foreign function's library for another system: the warning a native build prints reaches the
editor too, from its lowering pass (compiler/driver_compile.dewy runs extern_lib_check under
lower_only; compiler/driver_cli.dewy)."""
import subprocess
import sys

import pytest

from tests.test_core_editor_features import Client, compiler_path
from tests.test_lsp_deadlock_channel_diagnostics import CLI_LINE
from tests.waiting import patience

pytestmark = pytest.mark.skipif(sys.platform == 'win32', reason='a Windows build expects the DLL')

SOURCE = '''$extern(lib='msvcrt.dll')
abs_c = (x:int32):>int32

main = () => $unsafe {
    printl"{abs_c(int32(-3))}"
}
'''


def test_other_systems_library_warning_reaches_the_editor(tmp_path):
    path = tmp_path / 'dll.dewy'
    path.write_text(SOURCE)
    build = subprocess.run([str(compiler_path()), 'build', str(path), '-o', str(tmp_path / 'out')],
                           capture_output=True, text=True, timeout=patience(120))
    want = [m for m in map(CLI_LINE.match, build.stderr.splitlines()) if m and m.group(4) == 'warning']
    assert len(want) == 1 and "another system's library" in want[0].group(5), build.stderr
    client = Client(compiler_path(), tmp_path)
    try:
        diags = client.set_text(path.as_uri(), SOURCE, 1)
        # (the editor lowers the program when it is quiet, and publishes again)
        while not diags:
            message = client.receive()
            if message.get('method') == 'textDocument/publishDiagnostics':
                diags = message['params']['diagnostics']
        assert [(d['severity'], d['range']['start']['line'], d['range']['start']['character'], d['message'])
                for d in diags] == [(2, int(want[0].group(2)) - 1, int(want[0].group(3)) - 1, want[0].group(5))]
    finally:
        client.close()
