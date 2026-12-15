"""Dropping a `reserve or_throw` permit releases its slot for channel deadlock checks.

Exercises compiler/deadlock_channels.dewy and compiler/deadlock_channel_walk.dewy:
`propagate_rewrite` lowers `or_throw` to a `$propagate` block, so permit tracking
must look through that block to avoid false self-wait warnings when a permit is
dropped before a send (including when `select(@ch.reserve ...)` appears later),
while still warning on genuine undecided self-waits and erroring on certain ones.
"""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def check_prog(compiler, tmp_path, program):  # noqa: F811
    source = tmp_path / "main.dewy"
    source.write_text("$runtime_checks\n\n" + program)
    checked = subprocess.run([compiler, "check", source], capture_output=True, text=True, timeout=patience(60), check=False)
    return checked.returncode, checked.stderr


DROPPED_WITH_SELECT = """main = () => {
    let ch = channel<string>(1)
    {
        let p = ch.reserve or_throw
        let _ = 1
    }
    ch.send("after-drop") or_throw
    let got1 = ch.receive or_throw

    let stop = channel<bool>(1)
    let sent_via_select = false
    match select(@ch.reserve @stop.receive timeout=50ms) {
        p:Reserved<string> => { p.send("via-select"); sent_via_select = true }
        _ => {}
    }
    let got2 = ch.receive or_throw
    printl"{got1} {sent_via_select} {got2}"
}
"""

CONDITIONAL_SEND_SELF_WAIT = """run = (flag:bool) => {
    let ch = channel<string>(1)
    {
        let p = ch.reserve or_throw
        if flag { p.send("maybe") }
    }
    ch.send("second") or_throw
    printl"{ch.receive or_throw}"
}
main = () => {
    run(false)
}
"""

CERTAIN_SELF_WAIT = """main = () => {
    let ch = channel<string>(1)
    let p = ch.reserve or_throw
    ch.send("full") or_throw
    p.send("second")
    printl"{ch.receive or_throw}"
}
"""


def test_dropped_reserve_or_throw_with_select_has_no_self_wait_warning(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, DROPPED_WITH_SELECT)
    assert status == 0, stderr
    wait_warnings = [line for line in stderr.splitlines() if "wait" in line]
    assert wait_warnings == [], wait_warnings


def test_conditional_reserve_or_throw_still_warns(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, CONDITIONAL_SEND_SELF_WAIT)
    assert status == 0, stderr
    assert "may wait to send into 'ch'" in stderr, stderr


def test_held_reserve_or_throw_is_certain_deadlock(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, CERTAIN_SELF_WAIT)
    assert status != 0, stderr
    assert "sends more values into 'ch' than the 1 it holds" in stderr, stderr
