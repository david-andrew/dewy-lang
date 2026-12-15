"""Token-bucket rate limiter passes deadlock analysis warning-free; unclosed select still warns."""
import subprocess

from tests.support import compiler  # noqa: F401
from tests.waiting import patience


def test_token_bucket_warning_free(compiler):
    for rel in [
        'tests/cases/concsweep2_token_bucket/token_bucket_clean.dewy',
        'tests/cases/concsweep2_token_bucket/rate_crawler_pattern.dewy',
    ]:
        run = subprocess.run([compiler, 'check', rel], capture_output=True, text=True, timeout=patience(60))
        assert run.returncode == 0, f'{rel}: {run.stderr}'
        assert 'warning:' not in run.stderr, f'{rel} warned:\n{run.stderr}'


def test_unclosed_select_before_close_still_warns(compiler, tmp_path):
    source = tmp_path / 'unclosed_select_warns.dewy'
    source.write_text('''$runtime_checks
main = () => {
    let tokens = channel<bool>(2)
    let a = channel<bool>(1)
    let b = channel<bool>(1)
    concurrent {
        spawn {
            let _ = tokens.try_send(true)
            loop true {
                match select(@a.receive @b.receive) {
                    _:bool => break
                    <Closed> => break
                    <Canceled> => break
                }
            }
            tokens.close()
        }
        let _ = tokens.receive
    }
}
''')
    run = subprocess.run([compiler, 'check', source], capture_output=True, text=True, timeout=patience(60))
    assert run.returncode == 0, run.stderr
    assert 'warning:' in run.stderr and "queue wait on 'tokens' after non-waiting attempts" in run.stderr, run.stderr
