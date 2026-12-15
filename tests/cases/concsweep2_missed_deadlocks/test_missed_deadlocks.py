"""Deadlock warnings/errors for missed channel deadlocks and warning-free safe patterns."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_crawler_self_cycle_warned(compiler, tmp_path):
    source = tmp_path / 'crawler_self_cycle.dewy'
    source.write_text('''$runtime_checks
main = () => {
    let frontier = channel<int64>(2)
    frontier.send(0) or_throw
    concurrent {
        loop _ in [0..2) {
            spawn {
                loop item in frontier or_throw {
                    if item >=? 10 {
                        frontier.close()
                        break
                    }
                    frontier.send(item + 1) or_throw
                    frontier.send(item + 2) or_throw
                    frontier.send(item + 3) or_throw
                }
            }
        }
    }
}
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr
    assert 'warning:' in run.stderr and 'may wait for itself forever' in run.stderr, run.stderr


def test_early_break_hang_warned(compiler, tmp_path):
    source = tmp_path / 'early_break_hang.dewy'
    source.write_text('''$runtime_checks
main = () => {
    let ch = channel<int64>(2)
    concurrent {
        spawn {
            loop i in [0..10) { ch.send(i) or_throw }
            ch.close()
        }
        loop true {
            let m = ch.receive
            if m is? Closed { break }
            let _ = m or_throw
            break
        }
    }
}
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr
    assert 'warning:' in run.stderr and 'after breaking early' in run.stderr, run.stderr


def test_safe_patterns_warning_free(compiler):
    for rel in [
        'tests/cases/concsweep2_missed_deadlocks/spsc_closes_on_drop.dewy',
        'tests/cases/concsweep2_missed_deadlocks/early_break_closed_ok.dewy',
        'tests/cases/concsweep2_missed_deadlocks/fixed_count_no_close_ok.dewy',
        'tests/cases/concsweep2_missed_deadlocks/requeue_one_for_one_ok.dewy',
    ]:
        run = subprocess.run([compiler, 'check', rel], capture_output=True, text=True, timeout=patience(60))
        assert run.returncode == 0, f'{rel}: {run.stderr}'
        assert 'warning:' not in run.stderr, f'{rel} warned unexpectedly:\n{run.stderr}'
