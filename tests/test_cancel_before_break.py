"""A fail-fast `cancel(g)` then `break` out of a receive loop is no bounded channel cycle: the
cancel ends g's tasks, so its join waits for no blocked sender. An exit that cancels nothing,
or cancels another group, or only on some paths, still warns. (The deadlock analysis runs in
`dewy check`, not in the editor, so its warning is checked there.)"""
# Covers compiler/deadlock_channel_walk.dewy and compiler/deadlock_channel_graph.dewy.
import subprocess

import pytest

from tests.support import compiler  # noqa: F401


FAIL_FAST = (
    'produce = (n:int64 out:Channel<int64>):>void | Unsent<int64> | Canceled => {\n'
    '    loop i in [0..n) { out.send(i) or_throw }\n'
    '}\n'
    'first_big = (n:int64):>int64 => {\n'
    '    let results = channel<int64>(2)\n'
    '    let found:int64 = -1\n'
    '    concurrent g {\n'
    '        spawn(g) {\n'
    '            concurrent {\n'
    '                loop w in [0..3) { spawn produce(n results) }\n'
    '            }\n'
    '            results.close()\n'
    '        }\n'
    '        loop r in results {\n'
    '            if r is? Canceled break\n'
    '            if r >? 5 {\n'
    '                found = r\n'
    '                cancel(g)\n'
    '                break\n'
    '            }\n'
    '        }\n'
    '    }\n'
    '    found\n'
    '}\n'
    'main = () => printl(first_big(10))\n'
)

CYCLE = 'bounded channel cycle'


def cycle_warnings(compiler, path, source):  # noqa: F811
    path.write_text(source)
    checked = subprocess.run([compiler, 'check', path], capture_output=True, text=True, timeout=120, check=False)
    assert checked.returncode == 0, checked.stdout + checked.stderr
    return [line for line in checked.stderr.splitlines() if CYCLE in line]


def test_cancel_before_break_is_no_cycle(compiler, tmp_path):  # noqa: F811
    assert cycle_warnings(compiler, tmp_path / 'fail_fast.dewy', FAIL_FAST) == []


@pytest.mark.parametrize('name, before, after', [
    # (no cancel: the senders stay blocked)
    ('plain', '                cancel(g)\n', ''),
    # (a cancel on only some paths)
    ('conditional', '                cancel(g)\n', '                if found >? 7 {cancel(g)}\n'),
    # (another exit that cancels nothing)
    ('mixed', '            if r is? Canceled break\n', '            if r is? Canceled break\n            if r =? 3 break\n'),
    # (a cancel of a group this join is not)
    ('other_group', '    concurrent g {\n', '    concurrent other { }\n    concurrent g {\n'),
])
def test_uncanceled_exit_still_warns(compiler, tmp_path, name, before, after):  # noqa: F811
    source = FAIL_FAST.replace(before, after, 1)
    if name == 'other_group':
        source = source.replace('cancel(g)', 'cancel(other)')
    warnings = cycle_warnings(compiler, tmp_path / f'{name}.dewy', source)
    assert len(warnings) == 1, warnings
