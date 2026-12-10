"""Check value-preserving rewrites of scalar functions taken from the executable corpus."""
from dataclasses import dataclass
from pathlib import Path
import random
import re
import runpy
import subprocess

from tools import cases

ROOT = Path(__file__).resolve().parents[2]
# One scalar argument, a single arithmetic/comparison expression, and a literal
# call observed in the same source. No imports or fixtures are needed to replay it.
FUNCTION = re.compile(
    r'^[ \t]*(?:let[ \t]+)?(?P<header>(?P<name>[a-zA-Z_]\w*)[ \t]*=[ \t]*'
    r'\([ \t]*(?P<arg>[a-zA-Z_]\w*)[ \t]*:[ \t]*(?P<type>int(?:8|16|32|64)?)'
    r'(?P<contract><[-?=<>\w ()+]*>)?[ \t]*\)[ \t]*'
    r'(?::>[ \t]*(?:int(?:8|16|32|64)?|bool)[ \t]*)?=>)[ \t]*'
    r'(?P<body>[-\w \t+*()?=<>]+?)[ \t]*(?:#.*)?$', re.MULTILINE)
NAMES = re.compile(r'[a-zA-Z_]\w*')
VARIANTS = ('copy', 'identity call', 'add zero', 'multiply by one')


@dataclass(frozen=True)
class Scalar:
    location: str
    header: str
    name: str
    arg: str
    integer: str
    body: str
    value: int

    def program(self, variant=None):
        body = self.body
        helper = ''
        if variant == 'copy':
            body = '{let proof_copy=' + self.arg + '\n' + self.replace_arg('proof_copy') + '}'
        elif variant == 'identity call':
            helper = f'proof_identity=(n:{self.integer}):>{self.integer}=>n\n'
            body = self.replace_arg(f'proof_identity({self.arg})')
        elif variant == 'add zero':
            body = self.replace_arg(f'({self.arg}+0)')
        elif variant == 'multiply by one':
            body = self.replace_arg(f'({self.arg}*1)')
        return f'{helper}{self.header}{body}\nprintl({self.name}({self.value}))\n'

    def replace_arg(self, text):
        return re.sub(r'\b' + re.escape(self.arg) + r'\b', text, self.body)


def fragments(label, source):
    for fn in FUNCTION.finditer(source):
        allowed = {fn['arg'], 'and', 'or', 'true', 'false'}
        names = set(NAMES.findall(fn['body'] + ' ' + (fn['contract'] or '')))
        if names - allowed or fn['arg'] not in NAMES.findall(fn['body']):
            continue
        if fn['name'] in ('main', 'printl', 'proof_identity') or fn['arg'] == 'proof_copy':
            continue
        calls = re.findall(r'\b' + re.escape(fn['name']) + r'\([ \t]*(-?\d{1,5})[ \t]*\)', source)
        for value in sorted(set(map(int, calls))):
            line = source.count('\n', 0, fn.start()) + 1
            yield Scalar(f'{label}:{line}', fn['header'], fn['name'], fn['arg'], fn['type'], fn['body'], value)


def corpus():
    files = {case.path for case in cases.discover() if case.kind == 'run' and case.exit in (None, 0)}
    files.update((ROOT / 'examples').glob('*.dewy'))
    files.update((ROOT / 'tests/ladder').glob('*/*.dewy'))
    for path in sorted(files):
        yield from fragments(path.relative_to(ROOT), path.read_text())
    published = runpy.run_path(str(ROOT / 'site/scripts/check_dewy_examples.py'))['discover']()
    for example in published:
        if example.metadata['mode'] == 'run':
            yield from fragments(example.id, example.source)


def execute(compiler, work, source):
    path = work / 'scalar.dewy'
    binary = work / 'scalar'
    path.write_text(source)
    build = subprocess.run([compiler, 'build', path, '-o', binary], capture_output=True, timeout=60)
    if build.returncode == 1 and b': error:' in build.stderr:
        return None
    if build.returncode:
        raise RuntimeError(build.stderr.decode(errors='replace'))
    run = subprocess.run([binary], cwd=work, capture_output=True, timeout=10)
    if run.returncode:
        raise RuntimeError(f'exit {run.returncode}: {run.stderr.decode(errors="replace")}')
    return run.stdout


def check(compiler, work, seed, limit):
    inputs = list(corpus())
    pairs = [(item, variant) for item in inputs for variant in VARIANTS]
    random.Random(seed).shuffle(pairs)
    baseline = {}
    passed = rejected = 0
    for item, variant in pairs[:limit]:
        try:
            if item not in baseline:
                baseline[item] = execute(compiler, work, item.program())
            if baseline[item] is None:
                rejected += 1
                continue
            actual = execute(compiler, work, item.program(variant))
            if actual is None:
                rejected += 1
                continue
            if actual != baseline[item]:
                raise RuntimeError(f'expected {baseline[item]!r}, got {actual!r}')
            passed += 1
        except (RuntimeError, subprocess.SubprocessError) as error:
            raise RuntimeError(f'{item.location}, {item.name}({item.value}), {variant}, seed {seed}: {error}') from error
    print(f'Scalar corpus, seed {seed}: {passed} rewrites matched, {rejected} rejected across '
          f'{len(baseline)} original calls.')
    if not passed:
        raise RuntimeError('No accepted scalar rewrite ran.')
