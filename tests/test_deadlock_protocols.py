"""Prelude protocols (`pipeline`, `serve`) do not trigger spurious channel
deadlock warnings when used beside other channel operations
(compiler/deadlock_graph.dewy, compiler/deadlock_channel_walk.dewy), while
genuine deadlocks in the same program still warn or fail."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def check_prog(compiler, tmp_path, program):  # noqa: F811
    source = tmp_path / 'main.dewy'
    source.write_text('$runtime_checks\n\n' + program)
    checked = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60), check=False)
    return checked.returncode, checked.stderr


PIPELINE_WITH_SPAWN_CHANNEL = '''helper = () => {
    let ch = channel<int64>(2)
    concurrent {
        spawn { let _ = ch.send(1) }
        let _ = ch.receive
    }
}
main = () => {
    helper()
    let seeds:array<int64> = [1 2]
    let pipe_res = pipeline(2 seeds (n:int64):>int64 => n * 2 (r:int64):>array<int64> => if r <? 8 [r] else [])
    printl"{pipe_res}"
}
'''

PIPELINE_WITH_CHANNEL_CALLBACK = '''main = () => {
    let ch = channel<int64>(2)
    ch.send(10) or_throw
    ch.send(20) or_throw
    let seeds:array<int64> = [1 2]
    let pipe_res = pipeline(2 seeds (n:int64):>int64 => {
        let v = ch.receive
        match v { x:int64 => n + x  _ => n }
    } (r:int64):>array<int64> => [])
    printl"{pipe_res}"
}
'''

PIPELINE_WITH_LOCK_CALLBACK_AND_CHANNEL = '''main = () => {
    let ch = channel<int64>(2)
    ch.send(1) or_throw
    let _ = ch.receive or_throw
    let m = mutex<int64>(0)
    let seeds:array<int64> = [1 2]
    let pipe_res = pipeline(2 seeds (n:int64):>int64 => {
        let g = @(m.lock())
        g += n
        g
    } (r:int64):>array<int64> => [])
    printl"{pipe_res}"
}
'''

PIPELINE_BESIDE_WARNING_DEADLOCK = '''ping = (out:Channel<int64> back:Channel<int64> n:int64):>void | Unsent<int64> | Closed<int64> | Canceled => {
    loop i in [0..n) { out.send(i) or_throw }
    loop i in [0..n) { back.receive or_throw; }
}
main = () => {
    let seeds:array<int64> = [1 2]
    let _ = pipeline(2 seeds (n:int64):>int64 => n * 2 (r:int64):>array<int64> => [])
    let a = channel<int64>(4)
    let b = channel<int64>(4)
    concurrent {
        spawn ping(a b "abc".length)
        spawn ping(b a "abc".length)
    }
}
'''

PIPELINE_BESIDE_CERTAIN_DEADLOCK = '''helper = () => {
    let ch = channel<int64>(2)
    concurrent {
        spawn { let _ = ch.send(1) }
        let _ = ch.receive
    }
}
main = () => {
    helper()
    let seeds:array<int64> = [1 2]
    let _ = pipeline(2 seeds (n:int64):>int64 => n * 2 (r:int64):>array<int64> => [])
    let c = channel<int64>(1)
    let _ = c.send(1)
    let _ = c.send(2)
}
'''

PIPELINE_WITH_HELD_LOCK_DEADLOCK = '''main = () => {
    let m = mutex<int64>(0)
    let outer = @(m.lock())
    let seeds:array<int64> = [1 2]
    let pipe_res = pipeline(2 seeds (n:int64):>int64 => {
        let g = @(m.lock())
        g += n
        g
    } (r:int64):>array<int64> => [])
    printl"{outer} {pipe_res}"
}
'''


def test_pipeline_beside_channels_has_no_spurious_warnings(compiler, tmp_path):  # noqa: F811
    for program in (
        PIPELINE_WITH_SPAWN_CHANNEL,
        PIPELINE_WITH_CHANNEL_CALLBACK,
        PIPELINE_WITH_LOCK_CALLBACK_AND_CHANNEL,
    ):
        status, stderr = check_prog(compiler, tmp_path, program)
        assert status == 0, stderr
        warnings = [line for line in stderr.splitlines() if 'warning:' in line]
        assert warnings == [], warnings


def test_pipeline_does_not_silence_real_deadlock_warnings(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, PIPELINE_BESIDE_WARNING_DEADLOCK)
    assert status == 0, stderr
    warnings = [line for line in stderr.splitlines() if 'warning:' in line]
    assert any("may wait to send into 'a'" in w for w in warnings), warnings
    assert not any('protocols.dewy' in w for w in warnings), warnings


def test_pipeline_does_not_downgrade_certain_deadlocks(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, PIPELINE_BESIDE_CERTAIN_DEADLOCK)
    assert status != 0, stderr
    assert "sends more values into 'c' than the 1 it holds" in stderr, stderr
    assert 'protocols.dewy' not in stderr, stderr


def test_pipeline_still_catches_lock_held_across_stage(compiler, tmp_path):  # noqa: F811
    status, stderr = check_prog(compiler, tmp_path, PIPELINE_WITH_HELD_LOCK_DEADLOCK)
    assert status != 0, stderr
    assert "already lends the place 'outer'" in stderr, stderr
