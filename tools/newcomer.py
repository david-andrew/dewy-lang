"""Score the frozen newcomer first drafts in tests/newcomer (see its README).

    python3 -m tools.core newcomer [--record] [-n N] [--compiler PATH]

Each sweep directory holds first drafts exactly as a newcomer wrote them,
before any compile, with their hashes in `first.sha256`. The command builds
every draft (native, default mode) and prints each one's status and first
error, then the score: how many compile as written.

`record.json` names the drafts that compile today and what their run gives.
A drafted program that compiles also runs: it must give the output the sweep
checked (`expected/NAME.out`, `expected/NAME.err`, or a property check below).
The command fails when a draft's hash no longer matches, when a recorded draft
stops compiling, or when a draft's run differs from its record (a newly
compiling draft must be correct, or be recorded). A draft that starts
compiling is reported. `--record` rewrites record.json with today's results
(naming any draft it drops), so a deliberate change of the score is a commit
that updates the record.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import hashlib
import json
import math
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
NEWCOMER = ROOT / 'tests' / 'newcomer'
BUILD_TIMEOUT = 120
RUN_TIMEOUT = 10
CORRECT = 'correct'
ERROR = re.compile(r'^(?:.*?):(\d+):(\d+): error: (.*)$')


# How the sweeps ran and checked their programs (their runners, verbatim in effect).
ARGUMENTS = {'sweep2/replace': ['fixtures/replace.txt', 'blue', 'gold']}
# Exact numbers may print as a decimal or a fraction.
EQUIVALENT = {'sweep2/csv_stats': ('mean: 27/2', 'mean: 13.5'),
              'sweep2/units': ('= 9/2 cm', '= 4.5 cm')}


def monte_carlo_pi(stdout: str) -> bool:
    lines = stdout.splitlines()
    try:
        return len(lines) == 1 and abs(float(lines[0]) - math.pi) < 0.08
    except ValueError:
        return False


def running_statistics(stdout: str) -> bool:
    values = (2, 4, 4, 4, 5, 5, 7, 9)
    lines = stdout.splitlines()
    try:
        return (len(lines) == 2 and math.isclose(float(lines[0]), statistics.mean(values))
                and math.isclose(float(lines[1]), statistics.variance(values)))
    except ValueError:
        return False


def maze(stdout: str) -> bool:
    """A 9x7 perfect maze: walls round the edge, every odd cell open, connected and acyclic."""
    grid = stdout.splitlines()
    if len(grid) != 7 or any(len(row) != 9 or set(row) - {'#', '.'} for row in grid):
        return False
    cells = {(x, y) for y, row in enumerate(grid) for x, c in enumerate(row) if c == '.'}
    centers = {(x, y) for x in range(1, 8, 2) for y in range(1, 6, 2)}
    if not centers <= cells or any(x in (0, 8) or y in (0, 6) for x, y in cells):
        return False
    seen, todo, edges = {(1, 1)}, deque([(1, 1)]), 0
    while todo:
        x, y = todo.popleft()
        for point in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if point in cells:
                edges += 1
                if point not in seen:
                    seen.add(point)
                    todo.append(point)
    return seen == cells and edges == 2 * (len(seen) - 1)


def dice(stdout: str) -> bool:
    """3600 rolls of two dice: each total near its expected count, with one `#` per hundred."""
    lines = stdout.splitlines()
    if len(lines) != 12 or lines[0] != 'rolls: 3600':
        return False
    total = 0
    for number, line in enumerate(lines[1:], 2):
        match = re.fullmatch(rf'{number} (\d+) (#*)', line)
        if not match:
            return False
        count = int(match[1])
        if abs(count - (6 - abs(7 - number)) * 100) > 120 or len(match[2]) != count // 100:
            return False
        total += count
    return total == 3600


CHECKS = {'rosetta/26-monte-carlo-pi': monte_carlo_pi, 'rosetta/30-running-statistics': running_statistics,
          'sweep2/maze': maze, 'sweep2/dice': dice}


@dataclass
class Result:
    name: str              # sweep/stem
    compiles: bool
    error: str = ''        # the first error, when it does not compile
    run: str = ''          # CORRECT or what went wrong, when it compiles


def sweeps(root: Path) -> list[Path]:
    return sorted(path.parent for path in root.glob('*/first.sha256'))


def hash_errors(sweep: Path) -> list[str]:
    """The drafts whose bytes differ from the frozen hashes (or lack one)."""
    listed = {}
    for line in (sweep / 'first.sha256').read_text().splitlines():
        if line.strip():
            want, name = line.split(maxsplit=1)
            listed[name.lstrip('*')] = want
    errors = []
    for path in sorted(sweep.glob('*.dewy')):
        want = listed.pop(path.name, None)
        if want is None:
            errors.append(f'{sweep.name}/{path.name}: not in first.sha256')
        elif hashlib.sha256(path.read_bytes()).hexdigest() != want:
            errors.append(f'{sweep.name}/{path.name}: changed since it was frozen (sha256 differs)')
    errors.extend(f'{sweep.name}/{name}: listed in first.sha256 but missing' for name in sorted(listed))
    return errors


def first_error(output: str) -> str:
    """`LINE:COLUMN: message` for the first error, else the first line of output."""
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    for line in lines:
        match = ERROR.match(line)
        if match:
            return f'{match[1]}:{match[2]}: {match[3]}'
    return lines[0] if lines else '(no output)'


def output_problem(name: str, sweep: Path, stdout: str, stderr: str) -> str:
    """'' when the run's output is what the sweep checked, else what differs."""
    if name in CHECKS:
        return '' if CHECKS[name](stdout) else 'output fails the sweep\'s check'
    stem = name.split('/', 1)[1]
    if name in EQUIVALENT:
        stdout = stdout.replace(*EQUIVALENT[name])
    expected = sweep / 'expected' / f'{stem}.out'
    if expected.is_file() and stdout != expected.read_text():
        return 'output differs from expected/' + expected.name
    expected = expected.with_suffix('.err')
    if expected.is_file() and stderr != expected.read_text():
        return 'stderr differs from expected/' + expected.name
    return ''


def evaluate(compiler: Path, source: Path, scratch: Path, env: dict) -> Result:
    sweep = source.parent
    name = f'{sweep.name}/{source.stem}'
    work = scratch / sweep.name / source.stem
    # The run's directory holds the sweep's input files (every file that is not a draft or a record).
    shutil.copytree(sweep, work, ignore=shutil.ignore_patterns('*.dewy', 'first.sha256', 'expected'))
    binary = work / f'{source.stem}.bin'
    try:
        built = subprocess.run([str(compiler), 'build', str(source), '-o', str(binary)], cwd=work, env=env,
                               capture_output=True, text=True, timeout=BUILD_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return Result(name, False, f'build timed out after {BUILD_TIMEOUT} s')
    if built.returncode != 0:
        return Result(name, False, first_error(built.stderr + built.stdout))
    try:
        ran = subprocess.run([str(binary), *ARGUMENTS.get(name, [])], cwd=work, env=env, stdin=subprocess.DEVNULL,
                             capture_output=True, text=True, timeout=RUN_TIMEOUT, check=False)
    except subprocess.TimeoutExpired:
        return Result(name, True, run=f'timed out after {RUN_TIMEOUT} s')
    except UnicodeDecodeError:
        return Result(name, True, run='output is not UTF-8')
    if ran.returncode != 0:
        return Result(name, True, run=f'exit status {ran.returncode}: {first_error(ran.stderr + ran.stdout)}')
    return Result(name, True, run=output_problem(name, sweep, ran.stdout, ran.stderr) or CORRECT)


def load_record(root: Path) -> dict[str, str]:
    path = root / 'record.json'
    return json.loads(path.read_text())['compiles'] if path.is_file() else {}


def write_record(root: Path, results: list[Result]):
    compiles = {r.name: r.run for r in sorted(results, key=lambda r: r.name) if r.compiles}
    (root / 'record.json').write_text(json.dumps({'compiles': compiles}, indent=2, ensure_ascii=False) + '\n')


def shorten(text: str, width: int = 140) -> str:
    return text if len(text) <= width else text[:width - 1] + '…'


def run(compiler: Path, *, root: Path = NEWCOMER, workers: int = 2, record: bool = False) -> int:
    from tools.cases import clean_environment
    started = time.monotonic()
    groups = sweeps(root)
    problems = [error for sweep in groups for error in hash_errors(sweep)]
    sources = [source for sweep in groups for source in sorted(sweep.glob('*.dewy'))]
    env = clean_environment()
    with tempfile.TemporaryDirectory(prefix='newcomer-') as scratch:
        with concurrent.futures.ThreadPoolExecutor(max(1, workers)) as pool:
            results = list(pool.map(lambda source: evaluate(compiler, source, Path(scratch), env), sources))
    recorded = load_record(root)
    width = max((len(r.name) for r in results), default=0)
    for result in results:
        status = ('compiles' if result.run == CORRECT else 'compiles, run') if result.compiles else 'rejected'
        detail = '' if result.run == CORRECT else result.run or result.error
        print(f'  {result.name:<{width}}  {status:<13}  {shorten(detail)}'.rstrip())
    started_compiling, stopped, wrong_runs = [], [], []
    for result in results:
        before = recorded.get(result.name)
        if before is not None and not result.compiles:
            stopped.append(f'{result.name} no longer compiles: {result.error}')
        elif result.compiles and result.run != CORRECT and result.run != before:
            wrong_runs.append(f'{result.name} compiles but its run is wrong: {result.run}')
        elif result.compiles and before is None:
            started_compiling.append(result.name)
    print()
    for sweep in groups:
        mine = [r for r in results if r.name.startswith(sweep.name + '/')]
        correct = sum(r.run == CORRECT for r in mine)
        print(f'{sweep.name}: {sum(r.compiles for r in mine)}/{len(mine)} first drafts compile, {correct} give the checked output')
    print(f'Newcomer score: {sum(r.compiles for r in results)}/{len(results)} first drafts compile as written '
          f'({time.monotonic() - started:.1f} s)')
    if started_compiling:
        print(f'Now compiling, not in record.json ({len(started_compiling)}): {", ".join(started_compiling)}')
        if not record:
            print('Record them with `python3 -m tools.core newcomer --record` and commit record.json.')
    if record:
        # A changed draft is never recorded; a drop or a wrong run is, deliberately and by name.
        if problems:
            print('\n'.join(['Not recorded:', *problems]), file=sys.stderr)
            return 1
        write_record(root, results)
        for line in stopped + wrong_runs:
            print(f'Recorded: {line}')
        print(f'Recorded {sum(r.compiles for r in results)} compiling drafts in {root / "record.json"}')
        return 0
    problems += stopped + wrong_runs
    if problems:
        print('\n'.join(['Newcomer score check failed:', *problems]), file=sys.stderr)
        return 1
    return 0


def arguments(argv: list[str] | None):
    cli = argparse.ArgumentParser(prog='python3 -m tools.core newcomer', description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--record', action='store_true', help="rewrite record.json with today's results")
    cli.add_argument('-n', '--workers', type=int, default=2, help='parallel builds (default 2)')
    cli.add_argument('--compiler', type=Path, help='use this compiler instead of building the checkout')
    cli.add_argument('--root', type=Path, default=NEWCOMER, help=argparse.SUPPRESS)
    return cli.parse_args(argv)


def main(argv: list[str] | None = None, compiler: Path | None = None) -> int:
    args = arguments(argv)
    compiler = args.compiler or compiler
    if compiler is None:
        print('newcomer: no compiler given', file=sys.stderr)
        return 2
    return run(compiler.resolve(), root=args.root, workers=args.workers, record=args.record)


if __name__ == '__main__':
    raise SystemExit(main())
