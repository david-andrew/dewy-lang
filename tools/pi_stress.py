"""Build arm64-linux concurrency cases and stress probes and run them on a Pi.

    python3 -m tools.pi_stress [--host pi4] [--repeat 50] [--max-secs 15] [-k WORDS]

Skips cleanly (exit 0) when the arm64 Linux host is unreachable. Cross-builds
each matching concurrency golden case and probe under tests/arm64_stress/ in
native and native-release modes, uploads the bundle over SSH, runs each binary
up to --repeat times (bounded by --max-secs per executable) under RSS and
timeout guards, and removes the remote directory when done.
"""

import argparse
import concurrent.futures
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import tempfile
import time

from tools import cases, pi_run

ROOT = Path(__file__).resolve().parents[1]
PROBES = ROOT / 'tests' / 'arm64_stress'
REMOTE = 'dev/tmp/dewy-arm64-stress'


def discover_stress(matches, probes_only=False):
    """Yield (Case, mode) pairs for stress probes and (unless probes_only) concurrency cases."""
    for path in sorted(PROBES.glob('*.dewy')):
        case = cases.parse(path, PROBES.parent)
        if not matches(case.name):
            continue
        for mode in case.modes:
            if mode.startswith('native'):
                yield case, mode
    if probes_only:
        return
    for case in cases.discover():
        if case.kind == 'reject' or not matches(case.name):
            continue
        if not pi_run.uses_threads([case.path]):
            continue
        for mode in case.modes:
            if mode.startswith('native'):
                yield case, mode


def prepare(bundle, matches, repeat, max_secs, workers=2, probes_only=False):
    from tools.core import toolchain

    compiler = toolchain()
    env = cases.clean_environment()
    items = list(discover_stress(matches, probes_only=probes_only))
    jobs = []
    failures = 0

    def build_one(entry):
        index, (case, mode) = entry
        binary = bundle / str(index)
        builder = cases.Runner(compiler, bundle, env, target='aarch64-linux')
        built = builder.build(case.path, binary, mode, case.internals)
        return index, case, mode, binary, built

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for index, case, mode, binary, built in pool.map(build_one, enumerate(items)):
            if built.returncode:
                print(f'BUILD FAIL {case.name} [{mode}]\n{built.stderr}', file=sys.stderr, flush=True)
                failures += 1
                continue
            if case.out_path.exists():
                shutil.copyfile(case.out_path, binary.with_suffix('.out'))
            jobs.append(dict(
                binary=binary.name,
                name=case.name,
                mode=mode,
                exit=case.exit,
                patterns=case.patterns,
                stdin=(case.stdin or b'').decode(),
                args=list(case.args),
                runs=repeat,
                max_secs=max_secs,
            ))

    (bundle / 'jobs.json').write_text(json.dumps(jobs))
    libs = bundle / 'tools'
    libs.mkdir()
    for module in ('pi_stress', 'pi_run', 'cases', 'scratch', 'headless'):
        shutil.copyfile(Path(__file__).with_name(module + '.py'), libs / (module + '.py'))
    tests_dir = bundle / 'tests'
    tests_dir.mkdir()
    shutil.copyfile(ROOT / 'tests' / 'waiting.py', tests_dir / 'waiting.py')
    return failures, len(jobs)


def execute():
    root = Path.cwd()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    env = cases.clean_environment()
    judge = cases.Runner(Path(), root, env)
    jobs = json.loads((root / 'jobs.json').read_text())
    failures = runs = 0
    started = time.monotonic()

    for index, job in enumerate(jobs, 1):
        binary = root / job['binary']
        case = cases.Case(job['name'], binary, exit=job['exit'], patterns=job['patterns'])
        job_start = time.monotonic()
        max_secs = float(job.get('max_secs', 0))
        for iteration in range(job['runs']):
            if iteration > 0 and max_secs > 0 and time.monotonic() - job_start >= max_secs:
                break
            with tempfile.TemporaryDirectory(dir=root) as work:
                child_env = dict(env, TMPDIR=work, XDG_CACHE_HOME=work)
                with subprocess.Popen(
                    [binary, *job['args']],
                    env=child_env,
                    cwd=work,
                    start_new_session=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                ) as proc:
                    code, out, err = pi_run.communicate(proc, job['stdin'].encode(), cases.RUN_TIMEOUT)
            runs += 1
            result = judge.judge(case, job['mode'], code, out.decode(errors='replace'), err.decode(errors='replace'))
            if not result.ok:
                failures += 1
                print(f'FAIL {case.name} [{job["mode"]}, run {iteration + 1}]\n{result.message}', flush=True)
                break
        if index % 50 == 0 or index == len(jobs):
            print(f'PROGRESS {index}/{len(jobs)} executables, {runs} runs, {failures} failed, '
                  f'{time.monotonic() - started:.1f}s', flush=True)

    print(f'{len(jobs)} executables, {runs} runs, {failures} failed', flush=True)
    return int(bool(failures))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--host', default='pi4', help='SSH host for arm64 Linux (default: pi4)')
    parser.add_argument('-k', default='', metavar='WORDS', help='keyword filter on case/probe names')
    parser.add_argument('--repeat', type=int, default=50, help='max runs per executable (default: 50)')
    parser.add_argument('--max-secs', type=float, default=15.0,
                        help='per-executable time cap in seconds, 0 for none (default: 15)')
    parser.add_argument('--workers', type=int, default=2, help='cross-build workers (default: 2)')
    parser.add_argument('--probes-only', action='store_true', help='run only tests/arm64_stress/ probes')
    parser.add_argument('--execute', action='store_true', help=argparse.SUPPRESS)
    options = parser.parse_args(argv)
    if options.execute:
        return execute()
    if options.repeat < 1:
        parser.error('--repeat must be positive')
    if options.workers < 1:
        parser.error('--workers must be positive')

    ssh = ['ssh', '-oBatchMode=yes', '-oConnectTimeout=5', '--', options.host]
    probe = subprocess.run([*ssh, 'uname -sm'], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    if probe.returncode:
        print(f'SKIP {options.host} unavailable')
        return 0
    if probe.stdout.strip() != 'Linux aarch64':
        parser.error(f'{options.host} reports {probe.stdout.strip()!r}')

    scratch = Path.home() / 'dev/tmp/piarm64-stress'
    scratch.mkdir(parents=True, exist_ok=True)
    os.environ['TMPDIR'] = str(scratch)
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        bundle = Path(work)
        failed, built = prepare(
            bundle,
            cases.keyword_filter(options.k),
            options.repeat,
            options.max_secs,
            workers=options.workers,
            probes_only=options.probes_only,
        )
        print(f'Built {built} arm64 executables ({failed} build failures)', flush=True)
        if not built:
            return int(bool(failed))
        subprocess.run([*ssh, f'mkdir -p dev/tmp && mkdir {REMOTE}'], check=True)
        try:
            with subprocess.Popen(['tar', '-czf', '-', '.'], cwd=bundle, stdout=subprocess.PIPE) as archive:
                subprocess.run([*ssh, f'cd {REMOTE} && tar -xzf -'], stdin=archive.stdout, check=True)
                archive.stdout.close()
                if archive.wait():
                    raise RuntimeError('could not archive the ARM binaries')
            ran = subprocess.run([*ssh, f'cd {REMOTE} && python3 -m tools.pi_stress --execute'])
            return int(bool(failed or ran.returncode))
        finally:
            subprocess.run([*ssh, f'rm -rf {REMOTE}'], check=False)


if __name__ == '__main__':
    raise SystemExit(main())
