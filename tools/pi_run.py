"""Run golden and ladder executables on an optional arm64 Linux host.

    python3 -m tools.pi_run [-k WORDS] [--host USER@HOST] [--repeat 50]

The desktop builds serially and uses clang and ld.lld for the ladder's C
fixture. The host needs SSH, tar and Python 3. Each executable runs in a fresh
working directory, headless and silent. The runner checks stdout, exit status
and panic diagnostics.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from tools import cases


THREADS = re.compile(
    r'\b(?:parallel(?:_\w+)?|concurrent|spawn|TaskGroup|pthread_\w+)\b|'
    r'\b(?:[Cc]hannel|[Ss]psc|[Mm]pmc|[Aa]tomic(?:_\w+)?|[Mm]utex|lock_all|first_ok|race|within|select)\s*[<(]')
REMOTE = 'dev/tmp/dewy-arm64'


def uses_threads(paths):
    # Some top-level cases exercise concurrency entirely through a fixture.
    pending = list(paths)
    seen = set()
    while pending:
        path = pending.pop().resolve()
        if path in seen or not path.is_file():
            continue
        seen.add(path)
        source = re.sub(r'(?m)^\s*#.*', '', path.read_text())
        if THREADS.search(source):
            return True
        pending.extend(path.parent / name for name in re.findall(r'(?:from|import)\s+p"([^"]+)"', source)
                       if not name.startswith('@'))
    return False


def programs(matches):
    from tools import ladder

    for case in cases.discover():
        if case.kind == 'reject' or not matches(case.name):
            continue
        stress = uses_threads([case.path])
        for mode in case.modes:
            if mode.startswith('native'):
                yield case, mode, stress, None

    for name, entry in ladder.load()['programs'].items():
        directory = ladder.LADDER / name
        stdin = directory / 'stdin.txt'
        for version in ('design', 'core'):
            source = directory / f'{version}.dewy'
            label = f'ladder/{name}/{version}'
            if not matches(label) or not source.exists() or (version == 'design' and ladder.rejects(entry)):
                continue
            case = cases.Case(label, source, exit=0,
                              args=tuple(entry.get('args', [])), stdin=stdin.read_bytes() if stdin.exists() else None)
            yield case, 'native-release', uses_threads([source]), entry


def prepare(bundle, matches, repeat):
    from tools.core import toolchain

    builder = cases.Runner(toolchain(), bundle, cases.clean_environment(), target='aarch64-linux')
    jobs = []
    failures = 0
    for index, (case, mode, stress, entry) in enumerate(programs(matches)):
        binary = bundle / str(index)
        built = builder.build(case.path, binary, mode, case.internals)
        if built.returncode:
            # The ladder includes open design programs which may not compile yet.
            if entry and entry.get('open') and case.path.stem == 'design':
                print(f'OPEN {case.name}: {cases.tail(built.stderr, 3)}')
                continue
            print(f'FAIL {case.name} [{mode}]\n{built.stderr}', file=sys.stderr)
            failures += 1
            continue
        expected = case.out_path if entry is None else case.path.parent / 'expected.out'
        if expected.exists():
            shutil.copyfile(expected, binary.with_suffix('.out'))
        fixture = None
        if entry and (entry.get('c_library') or any('{dir}' in arg for arg in case.args)):
            fixture = case.path.parent.name
            dest = bundle / fixture
            if not dest.exists():
                shutil.copytree(case.path.parent, dest)
                if lib := entry.get('c_library'):
                    subprocess.run(['clang', '--target=aarch64-linux-gnu', '-fuse-ld=lld', '-ffreestanding',
                                    '-nostdlib', '-fPIC', '-shared', '-O2', dest / f'{lib}.c',
                                    '-o', dest / f'lib{lib}.so'], check=True)
        jobs.append(dict(binary=binary.name, name=case.name, mode=mode, exit=case.exit, patterns=case.patterns,
                         stdin=(case.stdin or b'').decode(), args=case.args, fixture=fixture,
                         runs=repeat if stress else 1))
    (bundle / 'jobs.json').write_text(json.dumps(jobs))
    libs = bundle / 'tools'
    libs.mkdir()
    for module in ('pi_run', 'cases', 'scratch', 'headless'):
        shutil.copyfile(Path(__file__).with_name(module + '.py'), libs / (module + '.py'))
    tests_dir = bundle / 'tests'
    tests_dir.mkdir()
    shutil.copyfile(Path(__file__).resolve().parents[1] / 'tests' / 'waiting.py', tests_dir / 'waiting.py')
    return failures


def communicate(proc, data, timeout):
    # Dewy's task stacks reserve 128 GiB of virtual space with MAP_NORESERVE.
    # On small systems without the memory cgroup, watch resident pages.
    deadline = time.monotonic() + timeout
    status = Path(f'/proc/{proc.pid}/status')
    while True:
        try:
            out, err = proc.communicate(data, timeout=min(0.1, max(0, deadline - time.monotonic())))
            return proc.returncode, out, err
        except subprocess.TimeoutExpired:
            data = None
        try:
            rss = re.search(r'^VmRSS:\s+(\d+)', status.read_text(), re.MULTILINE)
        except FileNotFoundError:
            rss = None
        reason = None
        if rss and int(rss[1]) > 450 * 1024:
            reason = 'resident memory limit'
        elif time.monotonic() >= deadline:
            reason = 'timeout'
        if reason:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            out, err = proc.communicate()
            return reason, out, err


def execute():
    import resource

    root = Path.cwd()
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    env = cases.clean_environment()
    judge = cases.Runner(Path(), root, env)
    failures = runs = 0
    jobs = json.loads((root / 'jobs.json').read_text())
    for job in jobs:
        binary = root / job['binary']
        case = cases.Case(job['name'], binary, exit=job['exit'], patterns=job['patterns'])
        fixture = root / (job['fixture'] or '')
        args = [arg.replace('{dir}', str(fixture)) for arg in job['args']]
        for iteration in range(job['runs']):
            with tempfile.TemporaryDirectory(dir=root) as work:
                child_env = dict(env, TMPDIR=work, XDG_CACHE_HOME=work)
                if job['fixture']:
                    child_env['LD_LIBRARY_PATH'] = str(fixture)
                with subprocess.Popen([binary, *args], env=child_env, cwd=work, start_new_session=True,
                                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
                    timeout = 90 if case.name.startswith('ladder/') else cases.RUN_TIMEOUT
                    code, out, err = communicate(proc, job['stdin'].encode(), timeout)
            runs += 1
            result = judge.judge(case, job['mode'], code, out.decode(errors='replace'), err.decode(errors='replace'))
            if not result.ok:
                failures += 1
                print(f'FAIL {case.name} [{job["mode"]}, run {iteration + 1}]\n{result.message}', flush=True)
                break
    print(f'{len(jobs)} executables, {runs} runs, {failures} failed')
    return int(bool(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--host', default='david@192.168.1.250')
    parser.add_argument('-k', default='', metavar='WORDS')
    parser.add_argument('--repeat', type=int, default=50, help='runs per concurrency executable (default 50)')
    options = parser.parse_args()
    if options.repeat < 1:
        parser.error('--repeat must be positive')
    ssh = ['ssh', '-oBatchMode=yes', '-oConnectTimeout=5', '--', options.host]
    probe = subprocess.run([*ssh, 'uname -sm'], stdout=subprocess.PIPE, text=True)
    if probe.returncode:
        print(f'SKIP {options.host} unavailable')
        return 0
    if probe.stdout.strip() != 'Linux aarch64':
        parser.error(f'{options.host} reports {probe.stdout.strip()!r}')
    scratch = Path.home() / 'dev/tmp/piarm64'
    scratch.mkdir(parents=True, exist_ok=True)
    os.environ['TMPDIR'] = str(scratch)
    with tempfile.TemporaryDirectory(dir=scratch) as work:
        bundle = Path(work)
        failed = prepare(bundle, cases.keyword_filter(options.k), options.repeat)
        # An exclusive directory keeps simultaneous runs off the same Pi.
        subprocess.run([*ssh, f'mkdir -p dev/tmp && mkdir {REMOTE}'], check=True)
        try:
            with subprocess.Popen(['tar', '-czf', '-', '.'], cwd=bundle, stdout=subprocess.PIPE) as archive:
                subprocess.run([*ssh, f'cd {REMOTE} && tar -xzf -'], stdin=archive.stdout, check=True)
                archive.stdout.close()
                if archive.wait():
                    raise RuntimeError('could not archive the ARM binaries')
            ran = subprocess.run([*ssh, f'cd {REMOTE} && python3 -m tools.pi_run --execute'])
            return int(bool(failed or ran.returncode))
        finally:
            subprocess.run([*ssh, f'rm -rf {REMOTE}'], check=True)


if __name__ == '__main__':
    raise SystemExit(execute() if sys.argv[1:] == ['--execute'] else main())
