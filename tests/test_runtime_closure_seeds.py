"""A closure's body under `$runtime_checks` is seeded with its creator's facts about the values
it captures by snapshot, as a body owing proofs is (compiler/facts_lifecycle.dewy, the seeds
before the decide loop; compiler/facts_forks.dewy fact_seed_creator): a spawn's argument
`shares[0]`, on a `shares` of known length, keeps no run-time check. Seeds are only taken where
such a body is decided, when its checks are listed or asked about (`check --obligations`, the
editor, a panic analysis), and give only facts: an index the facts refute stays, and a capture
of unknown length keeps its check.
"""
import subprocess

from tests.support import compiler  # noqa: F401

SPAWNS = '''$runtime_checks
work = (xs:array<int>):>int => xs.length
main = () => {
    let shares = [loop k in [0..2) [k k]]
    concurrent {
        let t0 = spawn work(shares[0])
        let t1 = spawn work(shares[1])
    }
    let f = () => shares[1].length
    printl((t0 or_throw) + (t1 or_throw) + f())
}
'''

REJECTED = '''$runtime_checks
work = (xs:array<int>):>int => xs.length
run = (shares:array<array<int>>):>int => {
    concurrent {
        let t0 = spawn work(shares[0])
    }
    t0 ?? 0
}
main = () => {
    let shares = [loop k in [0..2) [k k]]
    concurrent {
        let t1 = spawn work(shares[2])
    }
    let g = () => {
        let more = shares
        more.pop();
        more[1].length
    }
    printl((t1 ?? 0) + run(shares) + g())
}
'''


def obligations(compiler, tmp_path, source):
    path = tmp_path / 'main.dewy'
    path.write_text(source)
    result = subprocess.run([compiler, 'check', '--obligations', path], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    return [line.rsplit('/', 1)[-1] for line in result.stdout.splitlines() if 'runtime check' in line]


def test_spawn_arguments_and_closures_keep_their_creators_facts(compiler, tmp_path):
    assert obligations(compiler, tmp_path, SPAWNS) == []


def test_unknown_or_refuted_lengths_keep_their_checks(compiler, tmp_path):
    lines = obligations(compiler, tmp_path, REJECTED)
    assert lines == [
        'main.dewy:5:29: runtime check: index is in bounds: `shares[0]` needs `shares.length >? 0` ($runtime_checks)',
        'main.dewy:12:29: runtime check: index is not in bounds: `shares[2]` needs `shares.length >? 2` ($runtime_checks)',
        'main.dewy:17:9: runtime check: index is not in bounds: `more[1]` needs `more.length >? 1` ($runtime_checks)',
    ], lines


def test_the_program_runs(compiler, tmp_path):
    path = tmp_path / 'main.dewy'
    path.write_text(SPAWNS)
    result = subprocess.run([compiler, path], capture_output=True, text=True, cwd=tmp_path)
    assert result.returncode == 0, result.stderr
    assert result.stdout == '6\n'
