"""Run the internal proof self-check on the executable examples and golden suites."""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile

from tools import cases, headless, ladder, scratch
from tools.compiler import dewy_fuzz, proof_matrix, proof_mutants, proof_scalar_mutants

ROOT = Path(__file__).resolve().parents[2]
AOC = ROOT / 'docs/design/proposals/advent-of-code'
# Small inputs for the solutions checked into the repository. Each reads a
# source-relative file named 'input', so copy the source into its own directory.
AOC_INPUTS = {
    'day01-solution': '1\n2\n3\n1\n2\n1\n',
    'day02-solution': 'roygbv\n',
    'day02-part2': 'roygbv\n',
    'day04-solution': 'rg?g\nrgog\n',
    'day05-solution': '[1] [*2] [bksp]\n',
}


MEMCHECK_SUPPRESSIONS = Path(__file__).with_name('proof_memcheck.supp')
# signals.dewy fails under Valgrind only (it passes when run directly).
MEMCHECK_SKIP = {'signals.dewy'}


def run_program(compiler, source, work, *, memcheck=False):
    binary = work / 'program'
    env = dict(os.environ, DEWY_SOFTWARE='1', DEWY_FRAMES='2', DEWY_EMIT_WORKERS='1')
    for command in ([compiler, 'build', source, '-o', binary],
                    [*(['valgrind', '-q', '--tool=memcheck', '--vgdb=no', '--error-exitcode=87',
                        '--leak-check=no', f'--suppressions={MEMCHECK_SUPPRESSIONS}']
                       if memcheck else []), binary]):
        run = subprocess.run(command, env=env, cwd=work, capture_output=True,
                             stdin=subprocess.DEVNULL, timeout=180)
        if run.returncode:
            log = (run.stderr + run.stdout).decode(errors='replace')
            raise RuntimeError(f'{source}: exit {run.returncode}\n{log[:5000]}')


def examples(compiler, work, *, memcheck=False):
    sources = sorted((ROOT / 'examples').glob('*.dewy'))
    programs = list(sources)
    for stem, data in AOC_INPUTS.items():
        # Source-relative inputs must stay with their individual solutions.
        directory = work / stem
        directory.mkdir()
        src = directory / f'{stem}.dewy'
        source = (AOC / src.name).read_text()
        if stem == 'day01-solution':
            # This historical solution predates the int(text) spelling and
            # explicit zero-argument calls. Keep the proposal itself intact.
            source = source.replace('to_int(line)', 'int(line)').replace(
                'get_counts or_throw', 'get_counts() or_throw')
        src.write_text(source)
        (directory / 'input').write_text(data)
        programs.append(src)
    failures = []
    for src in programs:
        if memcheck and src.name in MEMCHECK_SKIP:
            continue
        try:
            run_program(compiler, src, work, memcheck=memcheck)
        except (OSError, RuntimeError, subprocess.SubprocessError) as error:
            print(error, file=sys.stderr, flush=True)
            failures.append(src.name)
    print(f'Ran {len(sources)} examples and {len(AOC_INPUTS)} Advent of Code programs.')
    if failures:
        raise RuntimeError(f'{len(failures)} failed: {", ".join(failures)}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('-n', type=int, choices=range(1, 5), default=2)
    parser.add_argument('--suite', choices=('all', 'cases', 'ladder', 'site', 'examples', 'memcheck',
                                            'scalar', 'arithmetic', 'mutants'),
                        default='all')
    parser.add_argument('--reference', type=Path,
                        help='mutants suite: count only the failures this compiler (a known-good build, '
                             'master) rejects, so a failure it shares does not fail an unrelated gate')
    parser.add_argument('--minutes', type=int, default=5,
                        help='duration of the arithmetic oracle or mutation run')
    parser.add_argument('--seed', type=int, default=1, help='seed for scalar rewrites and arithmetic programs')
    parser.add_argument('--samples', type=int, default=256, help='maximum number of scalar corpus rewrites')
    parser.add_argument('--failures', type=Path, default=dewy_fuzz.FAILURES,
                        help='where to keep arithmetic oracle failures and their seeds')
    args = parser.parse_args()
    if args.minutes <= 0 or args.samples <= 0:
        parser.error('--minutes and --samples must be positive')
    headless.activate()
    reference = args.reference.resolve(strict=True) if args.reference else None
    with tempfile.TemporaryDirectory(prefix='proof-corpus-') as directory:
        work = Path(directory)
        report = work / 'sites'
        # The suite launchers clean DEWY_* from their child environments.
        # A private compiler launcher also instruments their check/test commands.
        compiler = work / 'dewy-core'
        compiler.write_text('#!/bin/sh\nexport DEWY_EMIT_WORKERS=1\n'
                            f'export DEWY_PROOF_REPORT={shlex.quote(str(report))}\n'
                            f'exec {shlex.quote(str(args.compiler.resolve(strict=True)))} '
                            '--internal-proof-check "$@"\n')
        compiler.chmod(0o700)
        suites = ('cases', 'ladder', 'site', 'memcheck', 'scalar') if args.suite == 'all' else (args.suite,)
        failed = False
        for suite in suites:
            try:
                if suite == 'cases':
                    failed |= bool(cases.run(compiler, cases.discover(), workers=args.n, proof_check=True))
                elif suite == 'ladder':
                    results = work / 'ladder.json'
                    failed |= bool(ladder.run(compiler, workers=args.n, json_output=results))
                    for row in json.loads(results.read_text())['results']:
                        if 'proof violated at ' in row['error']:
                            print(f"{row['program']} ({row['version']}): {row['error']}", file=sys.stderr)
                            failed = True
                elif suite == 'site':
                    subprocess.run([sys.executable, ROOT / 'site/scripts/check_dewy_examples.py',
                                    '--compiler', compiler, '--scratch', work], check=True)
                elif suite == 'examples':
                    examples(compiler, work)
                elif suite == 'memcheck':
                    run_program(compiler, ROOT / 'tests/cases/extend_self/kinds.dewy', work, memcheck=True)
                    examples(compiler, work, memcheck=True)
                elif suite == 'mutants':
                    # Built with the real compiler: the tester passes the checked mode itself.
                    # Every generated fact × write × use first (seconds), then corpus mutants.
                    failed |= bool(proof_matrix.run(
                        args.compiler.resolve(strict=True), workers=args.n, reference=reference,
                        failures=args.failures.resolve() / 'matrix', work=work / 'matrix', quiet=True))
                    failed |= bool(proof_mutants.run(
                        args.compiler.resolve(strict=True), seed=args.seed, minutes=args.minutes, workers=args.n,
                        failures=args.failures.resolve(), work=work / 'mutants', quiet=True,
                        reference_compiler=reference))
                elif suite == 'scalar':
                    proof_scalar_mutants.check(compiler, work, args.seed, args.samples)
                else:
                    failed |= bool(dewy_fuzz.fuzz(
                        compiler, seed=args.seed, minutes=args.minutes, workers=args.n,
                        features=('arithmetic', 'checked', 'floats'), shrink=0,
                        work=work, failures_dir=args.failures.resolve(), quiet=True, stop_on_failure=True))
            except (OSError, RuntimeError, subprocess.SubprocessError) as error:
                print(error, file=sys.stderr)
                failed = True
        counts = Counter()
        if report.exists():
            with report.open() as rows:
                counts.update(row.rstrip('\n').split('\t')[0] for row in rows)
        for kind, count in sorted(counts.items()):
            print(f'{kind}: {count} compiled sites')
        # (the mutation tester keeps its own site reports)
        missing = not counts and suites != ('mutants',)
        if missing:
            print('The compiler reported no proof checks.', file=sys.stderr)
        return int(failed or missing)


if __name__ == '__main__':
    scratch.activate()
    status = 1
    try:
        status = main()
    finally:
        scratch.finish(status)
    raise SystemExit(status)
