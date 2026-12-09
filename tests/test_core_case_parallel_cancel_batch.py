"""Fork-join worker drops must not corrupt batched cancellation state."""
import pytest

from tests.support import compiler  # noqa: F401
from tools import cases


@pytest.mark.core_quick
@pytest.mark.parametrize('mode', ['native', 'native-release'])
def test_parallel_mutex_then_unsent_batch_matches_solo(compiler, tmp_path, mode):
    pair = [
        cases.parse(cases.CASES / 'deadlock/mutex_tasks.dewy'),
        cases.parse(cases.CASES / 'queues/unsent.dewy'),
    ]
    runner = cases.Runner(compiler, tmp_path, cases.clean_environment())
    solo = [runner.single(case, mode)[0] for case in pair]
    assert all(outcome.ok for outcome in solo), solo

    batched = runner.value_batch(pair, mode)
    assert len(batched) == len(pair)
    assert all(outcome.ok for outcome in batched), batched
    for solo_out, batch_out in zip(solo, batched):
        assert batch_out.case.name == solo_out.case.name
        assert batch_out.stdout == solo_out.stdout
