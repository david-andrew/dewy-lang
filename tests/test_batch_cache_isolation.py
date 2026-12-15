"""Regression tests for error-family and one-off-error cache isolation across batched/multi-module programs.

A `cases` batch (or any multi-module program) must compile and run each module identically
to a solo compile: one module's one-off errors (`error"..."`, `e & [...]`) must not alter
`is? exception`, `match`, method lookup, or open-error return types in unrelated modules.
"""
import subprocess
from pathlib import Path

import pytest

from tests.support import compiler  # noqa: F401
from tools import cases
from tests.waiting import patience


def _run_batch_and_solo(compiler: str, names: list[str], tmp_path: Path) -> None:
    chosen = [c for c in cases.discover() if c.name in names]
    assert sorted(c.name for c in chosen) == sorted(names)
    for mode in ('native', 'native-release'):
        batch_dir = tmp_path / f'batch_{mode}'
        batch_dir.mkdir()
        batch_runner = cases.Runner(Path(compiler), batch_dir)
        batch_outcomes = batch_runner.value_batch(chosen, mode)
        assert len(batch_outcomes) == len(chosen)
        for o in batch_outcomes:
            assert o.ok, f'batch {mode} failed for {o.case.name}: {o.detail}'

        for c in chosen:
            solo_dir = tmp_path / f'solo_{mode}_{c.name.replace("/", "_")}'
            solo_dir.mkdir()
            solo_runner = cases.Runner(Path(compiler), solo_dir)
            solo_outcomes = solo_runner.single(c, mode)
            assert len(solo_outcomes) == 1 and solo_outcomes[0].ok, (
                f'solo {mode} failed for {c.name}: {solo_outcomes[0].detail}'
            )


def test_selective_and_queues_forward_batch_matches_solo(compiler, tmp_path):
    """one_off_errors/selective + queues/forward: `r is? exception` on `void | Unsent<int64>`."""
    _run_batch_and_solo(compiler, ['one_off_errors/selective', 'queues/forward'], tmp_path)


def test_selective_and_channels_close_batch_matches_solo(compiler, tmp_path):
    """one_off_errors/selective + channels/close: `c.send(sent) is? exception` must not fold to false and hang."""
    _run_batch_and_solo(compiler, ['one_off_errors/selective', 'channels/close'], tmp_path)


def test_multiple_one_off_and_queue_cases_batch_matches_solo(compiler, tmp_path):
    """Multiple one-off error modules batched with queue/channel generic-exception tests."""
    _run_batch_and_solo(
        compiler,
        ['one_off_errors/selective', 'one_off_errors/shapes', 'queues/forward', 'channels/close'],
        tmp_path,
    )


def _build_and_run(compiler: str, entry: Path, out: Path) -> str:
    built = subprocess.run([compiler, 'build', entry, '-o', out], capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, f'build failed for {entry}:\n{built.stdout}\n{built.stderr}'
    run = subprocess.run([out], capture_output=True, text=True, timeout=patience(15))
    assert run.returncode == 0, f'run failed for {entry}:\n{run.stdout}\n{run.stderr}'
    return run.stdout


@pytest.mark.parametrize('name,module_src,expected', [
    (
        'match_generic_exception',
        '''produce = (out:Channel<int64>):>void | Unsent<int64> => {
    out.send(1) or_throw
}
run = () => {
    let c = channel<int64>(1)
    c.close()
    let r = produce(c)
    let hit = match r {
        _:exception => "matched"
        _ => "missed"
    }
    printl"{r is? exception} {hit}"
}
''',
        'true matched\n',
    ),
    (
        'error_family_method',
        '''AppErr:type = type of error & [tag:string]
SubErr:type = type of AppErr & [extra:int64]
describe = (_e:error):>string => "err"
run = () => {
    let s = SubErr["hi" 42]
    printl"{s.describe}"
}
''',
        'err\n',
    ),
    (
        'leaf_error_method',
        '''NotEnough:type = type of error & [message:string]
describe = (e:NotEnough):>string => e.message
make_ctx = () => NotEnough["few"] & [found=int64(2)]
run = () => {
    let plain = NotEnough["plain"]
    let _ = make_ctx()
    printl"{plain.describe}"
}
''',
        'plain\n',
    ),
    (
        'open_error_return_fnptr',
        '''clean_fn = ():>int64 | error => 7
take = (cb:(():>(int64 | error))):>int64 | error => cb()
relay_source = ():>int64 | error => {
    if false { return 1 }
    return error"from_callee" & [code=int64(9)]
}
relay = ():>int64 | error => {
    let v = relay_source() or_throw
    v
}
run = () => {
    let a = match take(@clean_fn) {
        n:int64 => n
        _:error => -1
    }
    let b = match relay() {
        e:error & [code:int64] => e.code
        _ => -1
    }
    printl"{a} {b}"
}
''',
        '7 9\n',
    ),
])
def test_multi_module_one_off_error_isolation(compiler, tmp_path, name, module_src, expected):
    """Unrelated one-off errors before and after a module must not change its solo behavior."""
    (tmp_path / 'oneoff_before.dewy').write_text(
        'make_before = () => error"before" & [bit=int64(1)]\n'
    )
    (tmp_path / 'oneoff_after.dewy').write_text(
        'make_after = () => error"after" & [note="z"]\n'
    )
    (tmp_path / 'subject.dewy').write_text(module_src)

    solo = tmp_path / f'{name}_solo.dewy'
    solo.write_text('from p"subject.dewy" import (run)\nmain = () => run()\n')
    solo_out = _build_and_run(compiler, solo, tmp_path / f'{name}_solo_bin')
    assert solo_out == expected

    paired = tmp_path / f'{name}_paired.dewy'
    paired.write_text(
        'from p"oneoff_before.dewy" import (make_before)\n'
        'from p"subject.dewy" import (run)\n'
        'from p"oneoff_after.dewy" import (make_after)\n'
        'main = () => {\n'
        '    let _ = make_before()\n'
        '    run()\n'
        '    let _ = make_after()\n'
        '}\n'
    )
    paired_out = _build_and_run(compiler, paired, tmp_path / f'{name}_paired_bin')
    assert paired_out == solo_out
