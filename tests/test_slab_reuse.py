"""A kept large block becomes the next slab (lib/core/rt.jo, __alloc_slow): it is cleared as the
slab advances, so the small blocks it gives are zero-filled and go back to the free lists. The
compiler releases its running_totals indexes before driver_compile's release pipeline, so the
backend reuses their pages the same way."""

import subprocess
import sys

import pytest

from tests.support import compiler, patience  # noqa: F401


# Each round frees a dirty 24 MB block, then carves 300k small arrays from it and frees them. A
# block given out uncleared leaves stale header words, and its small blocks never return:
# about 20 MB lost a round.
CYCLES = '''
from p"@lib/core/os.jo" import (read_file)

dirty = (n:int):>int => {
    let xs = fill(int64(7) n)
    xs.sum
}
rows = (k:int):>array<array<int>> => {
    let kept:array<array<int>> = []
    loop i in [0..k) {
        let r:array<int> = []
        r.resize(1 + i % 7)
        kept.push(r)
    }
    kept
}
let total = 0
loop round in [0..12) {
    total += dirty(3000000 + round)
    let kept = rows(300000)
    loop r in kept {total += r.sum + r.length}
}
printl(total)
# (the program's own peak: a parent's resource usage counts the forked parent's pages too)
print(read_file("/proc/self/status") ?? "?")
'''


@pytest.mark.skipif(not sys.platform.startswith('linux'), reason='reads its peak through /proc')
def test_small_blocks_from_a_reused_block_are_zeroed_and_freed(compiler, tmp_path):
    source = tmp_path / 'cycles.dewy'
    source.write_text(CYCLES)
    binary = tmp_path / 'cycles'
    subprocess.run([compiler, 'build', '--release', source, '-o', binary], check=True,
                   capture_output=True, timeout=patience(120))
    ran = subprocess.run([binary], capture_output=True, text=True, timeout=patience(120))
    assert ran.returncode == 0, ran.stderr
    rounds = sum(7 * (3000000 + round) for round in range(12))
    rows = sum(1 + i % 7 for i in range(300000))
    lines = ran.stdout.splitlines()
    assert lines[0] == str(rounds + 12 * rows)
    [peak] = [int(line.split()[1]) for line in lines if line.startswith('VmHWM:')]
    # (about 90 MB when every round's blocks come back; over 300 MB when they leak)
    assert peak < 200 * 1024, peak
