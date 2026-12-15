"""Windows: output collected for a file or pipe is written out when Ctrl-C ends the program, which
then ends as Ctrl-C ends it (lib/core/rt.jo __out_signals, __out_console_ctrl). Run under Wine,
which turns SIGINT to the program's process into the console's Ctrl-C."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401 (fixture)
from tests.test_cross_target_runs import WINE_IMAGE, build, wine_ready
from tests.waiting import patience

pytestmark = pytest.mark.nightly

BUSY = r'''main = () => {
    printl("busy" file=stderr)
    printl("collected")
    print("partial")
    let i = 0
    loop true { i = i + 1 }
}
'''

# (Ctrl-C once the program says it is busy: SIGINT to the Windows program's own process)
SCRIPT = r'''wine /w/main.exe > /w/out.txt 2> /w/err.txt &
bg=$!
for i in $(seq 150); do grep -q busy /w/err.txt 2>/dev/null && break; sleep 0.2; done
sleep 1
for p in /proc/[0-9]*; do
  if tr '\0' ' ' < $p/cmdline 2>/dev/null | grep -q '^/w/main.exe'; then kill -INT ${p#/proc/}; fi
done
wait $bg
echo "status $?"
'''


def test_output_flush_windows_ctrl_c(compiler, tmp_path):
    if not wine_ready():
        pytest.skip(f'needs podman and {WINE_IMAGE}')
    build(compiler, tmp_path, BUSY, 'x86_64-windows')
    (tmp_path / 'run.sh').write_text(SCRIPT)
    ran = subprocess.run(['podman', 'run', '--rm', '-e', 'LANG=C.UTF-8', '-v', f'{tmp_path}:/w:z', WINE_IMAGE,
                          'sh', '/w/run.sh'], capture_output=True, text=True, timeout=patience(240))
    status = [line for line in ran.stdout.splitlines() if line.startswith('status ')]
    assert status and status[-1] != 'status 0', (ran.stdout, ran.stderr[-2000:])
    assert (tmp_path / 'out.txt').read_bytes().replace(b'\r\n', b'\n') == b'collected\npartial'
