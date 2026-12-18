"""Mutate accepted corpus programs with extra writes and run the mutants in the checked build.

    python3 -m tools.compiler.proof_mutants --compiler PATH [--seed N] [--minutes M] [-n 2]

Each program the compiler accepts (run cases, ladder, examples, published site examples) is
built once with --internal-proof-check; the compiler reports where it compiled a proven
site. The tester then inserts writes to the variables those sites read, in the shapes the
fact rules must account for: directly, through an `@` parameter of a generated helper, a closure that
shares the variable, a function value, an unpacking assignment, a called function, a `defer`,
a place loop, a copy between two writes, `xs.extend(xs)`, a place lent as a later argument
of the same call, and a global written behind a call that looks pure; it also starts
programs from empty arrays and dictionaries, makes exclusive ranges inclusive and steps one
larger. A mutant the compiler rejects is fine. One it accepts runs in the checked build, and
a failed check (exit 86, `proof violated at …`) means a fact rule trusted something the
mutation broke: the mutant is shrunk and saved with its seed.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, field
import concurrent.futures
import os
from pathlib import Path
import random
import json
import re
import resource
import runpy
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

from tools import cases, headless
from tools.compiler import dewy_fuzz

ROOT = Path(__file__).resolve().parents[2]
FAILURES = ROOT / 'build' / 'proof-mutant-failures'
SCRATCH = Path.home() / 'dev' / 'tmp' / 'proof-mutants-work'
# Every build and mutant runs under hard limits, so a mutant that loops or grows without bound
# cannot take the machine with it. Hitting one is inconclusive, never a failed check.
GIB = 1 << 30
RUN_MEMORY, RUN_SECONDS = 2 * GIB, 10
BUILD_MEMORY, BUILD_SECONDS = 4 * GIB, 120
FILE_BYTES = 256 << 20
MAX_WORKERS = 2
MAX_SAVED_CRASHES = 20
RSS_POLL = 0.01
PAGE = os.sysconf('SC_PAGE_SIZE')
# (programs whose runtime reserves its workers' address space up front)
RESERVES = re.compile(r'\b(parallel|spawn|concurrent|race|first_ok|fastest|select)\b')
OUT_OF_MEMORY = re.compile(rb'out of memory|cannot allocate|MemoryError', re.IGNORECASE)
VIOLATION = re.compile(rb'proof violated at (.*?):(\d+): ([^\n]*)')
KEYWORDS = {'let', 'loop', 'in', 'if', 'else', 'and', 'or', 'not', 'return', 'break', 'continue',
            'true', 'false', 'none', 'defer', 'match', 'is', 'isnt', 'type', 'void', 'int', 'int8',
            'int16', 'int32', 'int64', 'uint8', 'uint16', 'uint32', 'uint64', 'float64', 'float32',
            'bool', 'string', 'array', 'dict', 'length', 'printl', 'print', 'main', 'parallel',
            'capture', 'unsafe', 'const', 'from', 'import', 'as', 'with', 'self'}
STYLES = ('direct', 'helper', 'closure', 'function value', 'unpacking', 'callee', 'defer', 'place loop',
          'copy between writes', 'extend self', 'later argument', 'global', 'empty', 'inclusive range',
          'larger step', 'result')
HELPERS = {
    '__pm_set': '__pm_set = <T>(@n:T v:T):>void => { n = v }',
    '__pm_set_after': '__pm_set_after = <T>(u:T @n:T v:T):>void => { n = v }',
    '__pm_clear': '__pm_clear = <T>(@n:T):>void => { n.clear() }',
    '__pm_clear_after': '__pm_clear_after = <T>(u:int64 @n:T):>void => { n.clear() }',
    '__pm_call': '__pm_call = (g:(():>void)):>void => { g() }',
}
IDENT = re.compile(r'(?<![\w.$@\'"])([a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)?)')


# Source structure ----------------------------------------------------------------------


@dataclass
class Point:
    """Where a statement may be inserted: before a line, or just after an opening brace."""
    offset: int
    inline: bool
    indent: str
    loop: bool  # inside a place loop's body


@dataclass
class Definition:
    start: int  # first and last line numbers (0-based), inclusive
    end: int
    points: list[Point] = field(default_factory=list)


def scan(text: str):
    """The delimiter stack at each character, ignoring strings and comments: a list giving,
    for every offset, the innermost open delimiter ('' at top level)."""
    inner = [''] * (len(text) + 1)
    stack = []
    i = 0
    while i < len(text):
        c = text[i]
        inner[i] = stack[-1] if stack else ''
        if c == '#':
            while i < len(text) and text[i] != '\n':
                inner[i] = stack[-1] if stack else ''
                i += 1
            continue
        if c in '"\'':
            quote = text[i:i + 3] if text[i:i + 3] in ('"""', "'''") else c
            j = i + len(quote)
            while j < len(text) and text[j:j + len(quote)] != quote:
                if quote in '"\'' and text[j] == '\n':
                    break
                j += 2 if text[j] == '\\' else 1
            end = min(len(text), j + len(quote))
            for k in range(i, end):
                inner[k] = '"'
            i = end
            continue
        if c in '([{':
            stack.append(c)
        elif c in ')]}' and stack:
            stack.pop()
        i += 1
    inner[len(text)] = ''
    return inner


def definitions(text: str) -> list[Definition]:
    lines = text.split('\n')
    offsets = [0]
    for line in lines:
        offsets.append(offsets[-1] + len(line) + 1)
    inner = scan(text)
    starts = [i for i, line in enumerate(lines)
              if line[:1].isalpha() or line[:1] == '_' or line.startswith(('let ', 'const '))]
    starts = [i for i in starts if inner[offsets[i]] == '']
    found = []
    place_loop = re.compile(r'\bloop\s+@')
    for number, start in enumerate(starts):
        end = (starts[number + 1] if number + 1 < len(starts) else len(lines)) - 1
        d = Definition(start, end)
        in_place = 0
        previous = lines[start].split('#')[0].rstrip()
        for i in range(start + 1, end + 1):
            line = lines[i]
            body = line.split('#')[0].rstrip()
            stripped = body.strip()
            at = offsets[i] + len(line) - len(line.lstrip())
            if place_loop.search(lines[i - 1]):
                in_place = 1
            if (stripped and inner[at] == '{' and re.match(r'[A-Za-z_\[]', stripped)
                    and not re.match(r'(else|or|and|catch)\b', stripped)
                    and previous and not re.search(r'([-+*/%=<>(\[,&|.]|=>|\b(and|or|not|in|else))$', previous)):
                d.points.append(Point(offsets[i], False, line[:len(line) - len(line.lstrip())], bool(in_place)))
            if stripped:
                previous = body
                if stripped.startswith('}') and in_place:
                    in_place = 0
        for i in range(offsets[start], offsets[end + 1] - 1):
            if text[i] == '{' and inner[i + 1] == '{' and inner[i] != '"':
                rest = text[i + 1:text.find('\n', i)]
                if rest.strip() and not rest.strip().startswith(('}', '#')):
                    d.points.append(Point(i + 1, True, ' ', bool(place_loop.search(text[max(0, i - 80):i]))))
        if d.points:
            found.append(d)
    return found


def type_of(text: str, name: str) -> str | None:
    """A variable's written type, from an annotation or a plain initializer."""
    match = re.search(r'(?<![\w.])' + re.escape(name) + r'\s*:\s*([A-Za-z_]\w*)', text)
    if match:
        start = match.start(1)
        i = match.end(1)
        if i < len(text) and text[i] == '<':
            depth = parens = 0
            while i < len(text):
                parens += {'(': 1, ')': -1}.get(text[i], 0)
                if not parens:
                    depth += {'<': 1, '>': -1}.get(text[i], 0)
                i += 1
                if depth == 0:
                    break
        written = text[start:i]
        if written not in ('type',) and '\n' not in written:
            return written
    match = re.search(r'\blet\s+' + re.escape(name) + r'\s*=\s*(-?\d+\b(?!\.)|dict<[^\n()]*>\(\))', text)
    if match:
        return 'int' if match[1][0] in '-0123456789' else match[1][:-2]
    return None


def collection(body: str, name: str) -> bool:
    n = re.escape(name)
    return bool(re.search(r'(?<![\w.])' + n + r'(\[|\.length\b|\.push\(|\.clear\(|\.extend\(|\.pop\(|\.has\()|\bin\s+' + n + r'\b'
                          r'|\blet\s+' + n + r'\s*(:\s*(array|dict)|=\s*(\[|dict<))', body))


# Mutations -----------------------------------------------------------------------------


@dataclass
class Mutant:
    style: str
    source: str
    note: str


class Mutator:
    def __init__(self, text: str, site_lines: list[int], rng: random.Random):
        self.text = text
        self.lines = text.split('\n')
        self.rng = rng
        self.sites = site_lines
        self.defs = definitions(text)
        self.globals = {m[1] for m in re.finditer(r'^(?:let\s+)?([a-z_]\w*)\s*(?::[^=\n]*)?=\s*(?!\(|<)',
                                                  text, re.MULTILINE)}
        self.helpers: set[str] = set()
        self.extra: list[str] = []

    def definition(self, line: int) -> Definition | None:
        return next((d for d in self.defs if d.start <= line <= d.end), None)

    def subjects(self, line: int, body: str) -> list[str]:
        words = []
        for name in IDENT.findall(self.lines[line].split('#')[0]):
            root = name.split('.')[0]
            if root in KEYWORDS or root.startswith('__pm') or root[0].isupper():
                continue
            if re.search(r'\b' + re.escape(name) + r'\s*\(', self.lines[line]):
                continue
            if name.endswith(('.length', '.copy')):
                name = root
            if not re.search(r'(\blet\s+|\bloop\s+@?|[(\s@])' + re.escape(root) + r'\b', body) and root not in self.globals:
                continue
            words.append(name)
        return list(dict.fromkeys(words))

    def value(self, name: str) -> str:
        return f'{name}*0+' + self.rng.choice(('101', '1000003', '(-1)', '3'))

    def write(self, name: str, body: str, *, inner: bool = False) -> str:
        """A statement that changes `name`: written directly only inside generated code."""
        if collection(body, name):
            return f'{name}.clear()' if inner else self.helper('__pm_clear', f'@{name}')
        return f'{name} = {self.value(name)}' if inner else self.helper('__pm_set', f'@{name} {self.value(name)}')

    def helper(self, helper: str, arguments: str) -> str:
        self.helpers.add(helper)
        return f'{helper}({arguments})'

    def insert(self, text: str, edits: list[tuple[Point, str]]) -> str:
        for point, statement in sorted(edits, key=lambda e: e[0].offset, reverse=True):
            insertion = f' {statement};' if point.inline else f'{point.indent}{statement}\n'
            text = text[:point.offset] + insertion + text[point.offset:]
        return text

    def point(self, d: Definition, anchors: list[Point] | None = None) -> Point:
        if anchors and self.rng.random() < 0.5:
            return self.rng.choice(anchors)
        inside = [p for p in d.points if p.loop]
        return self.rng.choice(inside if inside and self.rng.random() < 0.5 else d.points)

    def anchors(self, d: Definition, root: str, site: int, offsets: list[int]) -> list[Point]:
        """The statements just after the proven read and after each line that writes root: a
        write there undoes what the program just established, on the same pass of a loop.
        O(definition lines)."""
        written = re.compile(r'(?<![\w.])' + re.escape(root) + r'(\.\w+)?(\[[^\]\n]*\])?\s*'
                             r'([-+*/]?=(?!=)|\.(push|insert|pop|clear|extend|remove)\()')
        found = []
        for i in range(d.start, d.end + 1):
            if i == site or written.search(self.lines[i].split('#')[0]):
                after = [q for q in d.points if q.offset >= offsets[i + 1]]
                if after:
                    found.append(min(after, key=lambda q: q.offset))
        return found

    def finish(self, style: str, text: str, note: str) -> Mutant | None:
        if text == self.text:
            return None
        tail = [HELPERS[h] for h in sorted(self.helpers)] + self.extra
        return Mutant(style, text.rstrip('\n') + '\n' + ''.join(t + '\n' for t in tail), note)

    def mutate(self, style: str) -> Mutant | None:
        self.helpers, self.extra = set(), []
        line = self.rng.choice(self.sites)
        d = self.definition(line)
        if d is None:
            return None
        lines = self.lines
        offsets = [0]
        for l in lines:
            offsets.append(offsets[-1] + len(l) + 1)
        body = self.text[offsets[d.start]:offsets[d.end + 1]]
        names = self.subjects(line, body)
        number = self.rng.randrange(1000)
        if style == 'result':
            return self.result()
        if style in ('empty', 'inclusive range', 'larger step'):
            return self.rewrite(style, body, offsets[d.start], line)
        if style == 'callee':
            return self.callee()
        if not names:
            return None
        name = self.rng.choice(names)
        root = name.split('.')[0]
        is_coll = collection(body, name)
        anchors = self.anchors(d, root, line, offsets)
        p = self.point(d, anchors)
        edits = []
        if style == 'direct':
            # (written where the program writes it: a narrowed name's own assignment)
            edits.append((p, self.write(name, body, inner=True)))
        elif style == 'helper':
            edits.append((p, self.write(name, body)))
        elif style == 'later argument':
            if is_coll:
                edits.append((p, self.helper('__pm_clear_after', f'{name}.length @{name}')))
            else:
                edits.append((p, self.helper('__pm_set_after', f'{name} @{name} {self.value(name)}')))
        elif style == 'closure':
            closure = f'__pm_c{number}'
            made = f'let {closure} = ($capture @{root}):>void => {{ {self.write(name, body, inner=True)} }}'
            q = self.point(d, anchors)
            first, second = sorted((p, q), key=lambda x: x.offset)
            if first.offset == second.offset:
                edits.append((first, f'{made}; {closure}()'))
            else:
                edits += [(first, made), (second, f'{closure}()')]
        elif style == 'function value':
            written = type_of(body, root) or type_of(self.text, root)
            if written and root == name and not is_coll:
                edits.append((p, f'let __pm_f{number} = (@n:{written} v:{written}):>void => {{ n = v }}; '
                                 f'__pm_f{number}(@{name} {self.value(name)})'))
            else:
                edits.append((p, self.helper('__pm_call', f'($capture @{root}):>void => {{ {self.write(name, body, inner=True)} }}')))
        elif style == 'unpacking':
            others = [n for n in self.subjects(line, body) if n != name and collection(body, n) == is_coll]
            written = type_of(body, root)
            others = [n for n in others if '.' not in n and type_of(body, n) == written] if written else []
            if others and '.' not in name:
                other = self.rng.choice(others)
                edits.append((p, f'[{name} {other}] = [{other} {name}]'))
            elif not is_coll:
                spare = f'__pm_u{number}'
                edits.append((p, f'let {spare} = {name}; [{name} {spare}] = [{self.value(name)} {name}]'))
            else:
                return None
        elif style == 'defer':
            edits.append((p, 'defer ' + (self.write(name, body) if self.rng.random() < 0.7 else
                                         self.helper('__pm_call', f'($capture @{root}):>void => {{ {self.write(name, body, inner=True)} }}'))))
        elif style == 'place loop':
            if is_coll and '.' not in name:
                edits.append((p, f'loop @__pm_e{number} in {name} {{ __pm_e{number} = __pm_e{number}*0+101 }}'))
            else:
                inside = [q for q in d.points if q.loop]
                if not inside:
                    return None
                edits.append((self.rng.choice(inside), self.write(name, body)))
        elif style == 'copy between writes':
            pattern = re.compile(r'^([ \t]*)(' + re.escape(name) + r'\s*([-+*]?=)[^=].*|' + re.escape(root) +
                                 r'\.(push|insert|pop|clear|extend)\(.*)$', re.MULTILINE)
            writes = list(pattern.finditer(body))
            if not writes:
                return None
            w = self.rng.choice(writes)
            statement = w[2].split('#')[0].rstrip()
            if statement.count('{') != statement.count('}') or statement.count('(') != statement.count(')'):
                return None
            copy = f'{w[1]}let __pm_cp{number} = {root}\n' if self.rng.random() < 0.7 else ''
            at = offsets[d.start] + w.end()
            return self.finish(style, self.text[:at] + '\n' + copy + w[1] + statement + self.text[at:],
                               f'line {line + 1}: `{statement.strip()}` again')
        elif style == 'extend self':
            if not is_coll or '.' in name:
                return None
            edits.append((p, f'{name}.extend({name})'))
        elif style == 'global':
            if root not in self.globals or re.search(r'\blet\s+' + re.escape(root) + r'\b', body):
                return None
            helper = f'__pm_g{number}'
            self.extra.append(f'{helper} = ():>int64 => {{ {self.write(name, self.text, inner=True)}; 0 }}')
            edits.append((p, f'let __pm_r{number} = {helper}()'))
        if not edits:
            return None
        written = '; '.join(s for _, s in edits)
        return self.finish(style, self.insert(self.text, edits), f'line {line + 1}: {name}: {written}')

    def callee(self) -> Mutant | None:
        """Make an existing function with a place parameter also change it."""
        found = []
        for d in self.defs:
            header = self.lines[d.start]
            for m in re.finditer(r'@([a-z_]\w*)\s*:', header):
                found.append((d, m[1]))
        if not found:
            return None
        d, name = self.rng.choice(found)
        lines = self.lines
        offsets = [0]
        for l in lines:
            offsets.append(offsets[-1] + len(l) + 1)
        body = self.text[offsets[d.start]:offsets[d.end + 1]]
        p = self.rng.choice([q for q in d.points if q.offset < offsets[d.start + 1]] or d.points)
        statement = self.write(name, body, inner=True)
        return self.finish('callee', self.insert(self.text, [(p, statement)]),
                           f'line {d.start + 1}: the callee writes {name}: {statement}')

    def result(self) -> Mutant | None:
        """Change what a function with an integer result returns: one more, one less or its
        negation, so a range the caller relies on no longer holds."""
        spots = []
        header = re.compile(r'^[a-z_]\w*\s*=\s*(?:<[^>\n]*>)?\(.*\):>\s*(u?int(?:8|16|32|64)?)\b[^=\n]*=>\s*(.*)$')
        offset = 0
        for line in self.lines:
            m = header.match(line)
            tail = m[2].split('#')[0].rstrip() if m else ''
            if tail and not tail.startswith('{') and tail.count('(') == tail.count(')'):
                spots.append((offset + m.start(2), offset + m.start(2) + len(tail)))
            # (a `return` in any function: one whose result is not an integer just fails to build)
            for r in re.finditer(r'\breturn\s+([^{}\n#;]+?)\s*(?=$|[}#;])', line):
                if r[1].count('(') == r[1].count(')') and r[1].strip() not in ('none', 'true', 'false'):
                    spots.append((offset + r.start(1), offset + r.end(1)))
            offset += len(line) + 1
        if not spots:
            return None
        start, end = self.rng.choice(spots)
        expression = self.text[start:end]
        changed = self.rng.choice((f'({expression})+1', f'({expression})-1', f'-({expression})'))
        return self.finish('result', self.text[:start] + changed + self.text[end:],
                           f'line {self.text.count(chr(10), 0, start) + 1}: returns `{changed}`')

    def rewrite(self, style: str, body: str, base: int, line: int) -> Mutant | None:
        if style == 'empty':
            literal = re.compile(r'(?<![\w\])])\[(?:[ \t]*-?[\w.]+(?:\(\))?)(?:[ \t]+-?[\w.]+(?:\(\))?)*[ \t]*\]')
            spots = [(m.start(), m.end(), '[]') for m in literal.finditer(self.text) if '..' not in m[0]]
            spots += [(m.start(1), m.end(1), '0') for m in re.finditer(r'\w\((\d+)\)', self.text)]
        elif style == 'inclusive range':
            spots = [(base + m.end() - 1, base + m.end(), ']')
                     for m in re.finditer(r'[\[(][^\[\]()\n]*?\.\.[^\[\]()\n]*?\)', body)]
        else:
            spots = [(base + m.start(1), base + m.end(1), f'({m[1]}+1)')
                     for m in re.finditer(r'\[[^\[\]\n,]+,\s*([^\[\]\n.,]+)\.\.', body)]
            spots += [(base + m.start(1), base + m.end(1), str(int(m[1]) + 1))
                      for m in re.finditer(r'[-+]=\s*(\d+)\b', body)]
        if not spots:
            return None
        start, end, replacement = self.rng.choice(spots)
        return self.finish(style, self.text[:start] + replacement + self.text[end:],
                           f'line {self.text.count(chr(10), 0, start) + 1}: `{self.text[start:end]}` -> `{replacement}`')


# Corpus and runs -----------------------------------------------------------------------


@dataclass
class Program:
    label: str
    text: str
    directory: Path | None  # siblings the program may import
    name: str
    exit: int = 0  # the exit code its own run has (a case that exits or panics on purpose)
    args: tuple[str, ...] = ()
    stdin: bytes | None = None
    internals: bool = False  # a case naming the library's own `__` names


def corpus() -> list[Program]:
    found = []
    seen = set()
    runs: dict[Path, cases.Case] = {}
    for case in cases.discover():
        # (a program that exits or panics on purpose is mutated up to that point; one the
        # compiler must reject has nothing to run, nor one that runs only on the web)
        if case.kind != 'reject' and any(mode.startswith('native') for mode in case.modes):
            runs[case.path] = case
    seen.update(runs)
    seen.update((ROOT / 'examples').glob('*.dewy'))
    seen.update((ROOT / 'tests/ladder').glob('*/*.dewy'))
    ladder = json.loads((ROOT / 'tests/ladder/ladder.json').read_text())['programs']
    for path in sorted(seen):
        case = runs.get(path)
        if path.parent.parent == ROOT / 'tests/ladder':
            # (the ladder runs a program with its arguments, with `{dir}` its directory, and stdin.txt)
            entry = ladder.get(path.parent.name, {})
            stdin = path.parent / 'stdin.txt'
            found.append(Program(str(path.relative_to(ROOT)), path.read_text(), path.parent, path.name, 0,
                                 tuple(str(word).replace('{dir}', str(path.parent)) for word in entry.get('args', [])),
                                 stdin.read_bytes() if stdin.exists() else None))
            continue
        found.append(Program(str(path.relative_to(ROOT)), path.read_text(), path.parent, path.name,
                             (case.exit or 0) if case else 0, case.args if case else (),
                             case.stdin if case else None, case.internals if case else False))
    published = runpy.run_path(str(ROOT / 'site/scripts/check_dewy_examples.py'))['discover']()
    for example in published:
        if example.metadata['mode'] == 'run':
            found.append(Program(example.id, example.source, None, 'example.dewy'))
    # (every program: one whose run proves nothing is dropped after its first build, by its
    # site report; a text filter here once skipped half the corpus, push/pop stacks among it)
    return found


def mirror(source: Path, name: str, into: Path) -> Path:
    """Lay `source`'s files out in `into` so the program's relative imports find their siblings
    and the fixtures beside its ancestors (`p"../../fixtures/x.dewy"`): every directory from
    the repository root down is rebuilt with symlinks to its other entries."""
    try:
        parts = source.relative_to(ROOT).parts
    except ValueError:
        parts = ()
    target = into
    original = ROOT if parts else source
    for part in parts:
        for entry in original.iterdir():
            if entry.name != part:
                (target / entry.name).symlink_to(entry)
        target, original = target / part, original / part
        target.mkdir()
    # (the program's own directory sits at the same depth, so its relative imports resolve alike)
    for sibling in source.iterdir():
        if sibling.name != name:
            (target / sibling.name).symlink_to(sibling)
    return target


class Runner:
    def __init__(self, compiler: Path, work: Path):
        self.compiler = compiler
        self.work = work
        self.local = threading.local()
        self.builds = self.runs = 0
        self.env = dict(cases.clean_environment(), DEWY_EMIT_WORKERS='1', DEWY_SOFTWARE='1', DEWY_FRAMES='2',
                        DISPLAY='', WAYLAND_DISPLAY='', DEWY_NO_AUDIO='1')

    def directory(self, program: Program) -> Path:
        if getattr(self.local, 'label', None) != program.label:
            directory = Path(tempfile.mkdtemp(prefix='m-', dir=self.work))
            old = getattr(self.local, 'directory', None)
            if old:
                shutil.rmtree(old, ignore_errors=True)
            home = mirror(program.directory, program.name, directory) if program.directory else directory
            self.local.label, self.local.directory, self.local.home = program.label, directory, home
        return self.local.home

    def check(self, program: Program, text: str, report: Path | None = None):
        """('rejected' | 'crash' | 'inconclusive' | 'ok' | 'failed' | 'violated', detail)."""
        directory = self.directory(program)
        source = directory / program.name
        binary = directory / 'mutant.bin'
        source.write_text(text)
        env = dict(self.env)
        if report is not None:
            env['DEWY_PROOF_REPORT'] = str(report)
        self.builds += 1
        build = limited([self.compiler, '--internal-proof-check', 'build',
                         *(['--internal-library-names'] if program.internals else []), source, '-o', binary], env, directory,
                        timeout=BUILD_SECONDS, memory=BUILD_MEMORY)
        if build is None or build.returncode < 0 or build.returncode and OUT_OF_MEMORY.search(build.stderr):
            # (a mutant evaluated at compile time, `primes.extend(primes)` in a `const` table, can
            # grow until the compiler's own memory or time runs out: that is no compiler crash)
            return 'inconclusive', 'the build reached a resource limit'
        if build.returncode:
            if build.returncode == 1 and b': error:' in build.stderr:
                return 'rejected', ''
            return 'crash', f'build exit {build.returncode}: {build.stderr[-300:].decode(errors="replace")}'
        self.runs += 1
        run = limited([binary, *program.args], self.env, directory, timeout=RUN_SECONDS, memory=RUN_MEMORY,
                      reserves=bool(RESERVES.search(text)), stdin=program.stdin)
        if run is None or run.returncode < 0 or OUT_OF_MEMORY.search(run.stderr):
            # A mutant may loop for ever or grow without bound (`xs.extend(xs)` in a loop):
            # that says nothing about a proof.
            return 'inconclusive', 'the run reached a resource limit'
        if run.returncode == 86 and (m := VIOLATION.search(run.stderr)):
            return 'violated', f'{m[3].decode()} at line {m[2].decode()}'
        return ('ok', '') if run.returncode in (0, program.exit) else ('failed', f'exit {run.returncode}')


def limits(memory: int | None, seconds: int):
    def apply():
        if memory is not None:
            resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_BYTES, FILE_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    return apply


def resident(pid: int) -> int:
    try:
        return int(Path(f'/proc/{pid}/statm').read_text().split()[1]) * PAGE
    except (OSError, IndexError, ValueError):
        return 0


def limited(command, env, cwd, *, timeout: int, memory: int, reserves: bool = False, stdin: bytes | None = None):
    """Run a command in its own process group under hard memory, CPU, file and wall-clock
    limits; None when a limit stopped it (the whole group is killed). A program that reserves
    address space up front (`parallel` workers) cannot run under an address-space limit, so
    for it a watchdog reads its resident memory every RSS_POLL seconds instead."""
    with subprocess.Popen(command, env=env, cwd=cwd, stdin=subprocess.DEVNULL if stdin is None else subprocess.PIPE,
                          stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, start_new_session=True,
                          preexec_fn=limits(None if reserves else memory, timeout)) as process:
        output = {}
        reader = threading.Thread(target=lambda: output.update(zip(('out', 'err'), process.communicate(stdin))))
        reader.start()
        deadline = time.monotonic() + timeout
        stopped = False
        try:
            while reader.is_alive():
                if time.monotonic() >= deadline or reserves and resident(process.pid) > memory:
                    stopped = True
                    break
                reader.join(RSS_POLL if reserves else 0.05)
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)  # anything the program left behind
            except ProcessLookupError:
                pass
            reader.join()
        if stopped:
            return None
        return subprocess.CompletedProcess(command, process.returncode, output.get('out', b''), output.get('err', b''))


def sites(report: Path, program: Program, directory: Path) -> Counter:
    found = Counter()
    if report.exists():
        for row in report.read_text().splitlines():
            kind, _, where = row.partition('\t')
            path, _, line = where.rpartition(':')
            if Path(path).name == program.name and Path(path).parent == directory and line.isdigit():
                found[(kind, int(line) - 1)] += 1
    return found


def lines(text: str) -> list[str]:
    return text.split('\n')


def reductions(text: str):
    """Smaller programs: drop runs of lines (halves down to single lines), never generated ones."""
    rows = lines(text)
    n = len(rows)
    size = max(1, n // 2)
    while True:
        for start in range(0, n, size):
            kept = rows[:start] + rows[start + size:]
            yield '\n'.join(kept)
        if size == 1:
            break
        size = max(1, size // 2)


def shrink(runner: Runner, program: Program, text: str, kind: str, budget: float) -> str:
    def keeps(candidate):
        status, detail = runner.check(program, candidate)
        return status == 'violated' and detail.split(' at line')[0] == kind
    return dewy_fuzz.shrink(text, reductions, len, keeps, budget, tests=400)


def save(root: Path, seed: int, program: Program, mutant: Mutant, detail: str, shrunk: str, compiler: Path) -> Path:
    root.mkdir(parents=True, exist_ok=True)
    number = 1
    while (target := root / f'violated-seed{seed}-{number}').exists():
        number += 1
    target.mkdir()
    (target / 'program.dewy').write_text(shrunk)
    (target / 'unshrunk.dewy').write_text(mutant.source)
    (target / 'info.txt').write_text(
        f'proof violated: {detail}\nfrom {program.label}, {mutant.style}: {mutant.note}\nseed {seed}\n'
        f'reproduce: {compiler.name} --internal-proof-check build program.dewy -o program && ./program\n'
        f'regenerate: python3 -m tools.compiler.proof_mutants --seed {seed} --only {program.label}\n')
    return target


def save_crash(root: Path, seed: int, program: Program, mutant: Mutant, detail: str, compiler: Path) -> Path:
    """Keep a mutant the compiler crashed on (not a proof failure, but a bug to reproduce)."""
    root.mkdir(parents=True, exist_ok=True)
    number = 1
    while (target := root / f'crash-seed{seed}-{number}').exists():
        number += 1
    target.mkdir()
    (target / 'program.dewy').write_text(mutant.source)
    (target / 'info.txt').write_text(
        f'compiler crash: {detail}\nfrom {program.label}, {mutant.style}: {mutant.note}\nseed {seed}\n'
        f'reproduce: {compiler.name} --internal-proof-check build program.dewy -o program\n')
    return target


def added_programs(ref: str) -> list[str]:
    """The corpus programs a branch adds since ref (by their labels): its new cases, ladder
    programs and examples."""
    names = subprocess.run(['git', 'diff', '--name-only', '--diff-filter=A', f'{ref}...HEAD', '--',
                            'tests/cases', 'tests/ladder', 'examples'],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    return [n for n in names if n.endswith('.dewy')]


def run(compiler: Path, *, seed: int = 1, minutes: float = 15, workers: int = 2, per_program: int = 24,
        failures: Path = FAILURES, work: Path = SCRATCH, only: str | None = None, styles=STYLES, focus: str | None = None,
        stop_on_failure: bool = False, shrink_budget: float = 90, quiet: bool = False,
        reference_compiler: Path | None = None, added_since: str | None = None) -> int:
    started = time.monotonic()
    deadline = started + minutes * 60
    work.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='run-', dir=work))
    runner = Runner(compiler, scratch)
    # Judge each failure against a reference compiler too: only one it rejects counts.
    reference = None
    if reference_compiler:
        (scratch / 'reference').mkdir()
        reference = Runner(reference_compiler, scratch / 'reference')
    known: set[str] = set()
    programs = [p for p in corpus() if only is None or p.label == only]
    if added_since is not None:
        added = set(added_programs(added_since))
        programs = [p for p in programs if p.label in added]
        print(f'proof mutants: {len(programs)} accepted programs added since {added_since}', file=sys.stderr,
              flush=True)
        if not programs:
            return 0
    random.Random(seed).shuffle(programs)
    stats = Counter()
    by_style = Counter()
    kinds = Counter()
    found = []
    baselines: dict[str, Counter] = {}
    lock = threading.Lock()
    stop = threading.Event()

    def one(index: int, program: Program):
        if stop.is_set() or time.monotonic() >= deadline:
            return
        # Each program's own run is checked once: later rounds reuse its proven sites.
        if program.label in baselines:
            proven = baselines[program.label]
        else:
            report = scratch / f'sites-{index}'
            status, _ = runner.check(program, program.text, report)
            directory = runner.directory(program)
            proven = sites(report, program, directory) if status == 'ok' else Counter()
            report.unlink(missing_ok=True)
            with lock:
                baselines[program.label] = proven
                stats['programs'] += 1
                if status != 'ok':
                    stats['skipped'] += 1
                    return
                kinds.update(kind for kind, _ in proven.elements())
        if not proven:
            return
        if focus == 'calls':
            # (only programs with a proven line that calls a function the program defines)
            defined = set(re.findall(r'^([a-z_]\w*)\s*=\s*(?:<[^>\n]*>)?\(', program.text, re.MULTILINE))
            rows = program.text.split('\n')
            if not any(re.search(r'\b(' + '|'.join(map(re.escape, defined)) + r')\(', rows[line])
                       for _, line in proven if defined and line < len(rows)):
                return
        rng = random.Random(f'{seed}:{program.label}')
        mutator = Mutator(program.text, sorted({line for _, line in proven}), rng)
        for _ in range(per_program):
            if stop.is_set() or time.monotonic() >= deadline:
                return
            style = rng.choice(styles)
            try:
                mutant = mutator.mutate(style)
            except (IndexError, ValueError):
                mutant = None
            if mutant is None:
                continue
            status, detail = runner.check(program, mutant.source)
            with lock:
                stats[status] += 1
                by_style[(style, status)] += 1
                if status == 'crash' and stats['crash'] <= MAX_SAVED_CRASHES:
                    target = save_crash(failures, seed, program, mutant, detail, compiler)
                    print(f'proof mutants: {program.label}, {style}: the compiler crashed ({detail.splitlines()[0]}); '
                          f'see {target}', file=sys.stderr, flush=True)
            if status == 'violated' and reference is not None:
                # (a failure the reference compiler shares is a known bug, not this compiler's)
                known_status, _ = reference.check(program, mutant.source)
                if known_status != 'rejected':
                    with lock:
                        stats['known'] += 1
                        if program.label not in known:
                            known.add(program.label)
                            # keep one mutant per program, so a master bug can be reproduced after the run
                            target = save(failures / 'known', seed, program, mutant, detail, mutant.source, compiler)
                            print(f'proof mutants: {program.label}, {style}: proof violated: {detail}, as with '
                                  f'the reference compiler ({mutant.note}); see {target}', file=sys.stderr, flush=True)
                    return
            if status == 'violated':
                kind = detail.split(' at line')[0]
                shrunk = shrink(runner, program, mutant.source, kind, shrink_budget)
                with lock:
                    target = save(failures, seed, program, mutant, detail, shrunk, compiler)
                    found.append(target)
                    print(f'proof mutants: {program.label}, {style}: proof violated: {detail}; see {target}',
                          file=sys.stderr, flush=True)
                if stop_on_failure:
                    stop.set()
                return

    try:
        # At most two mutants build or run at once, whatever -n says: the machines are shared.
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, MAX_WORKERS))) as pool:
            round_number = 0
            while time.monotonic() < deadline and not stop.is_set():
                batch = [pool.submit(one, i, p) for i, p in enumerate(programs)]
                for future in batch:
                    future.result()
                    if not quiet and stats['programs'] % 200 == 0:
                        print(f'proof mutants: {stats["programs"]} programs, {stats["ok"] + stats["failed"]} '
                              f'accepted, {stats["rejected"]} rejected, {len(found)} violated, '
                              f'{time.monotonic() - started:.0f} s', file=sys.stderr, flush=True)
                round_number += 1
                seed += 1000003  # a later round tries other mutations of the same programs
                if only is None and round_number > 50:
                    break
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    elapsed = time.monotonic() - started
    accepted = stats['ok'] + stats['failed']
    print(f'proof mutants: {stats["programs"]} program runs ({stats["skipped"]} not runnable alone), '
          f'{accepted + stats["rejected"] + stats["violated"] + stats["crash"] + stats["inconclusive"]} mutants: '
          f'{accepted} accepted and run, {stats["rejected"]} rejected, {stats["inconclusive"]} at a resource limit, '
          f'{stats["crash"]} compiler crashes, {stats["violated"] - stats["known"]} failed checks'
          + (f' (and {stats["known"]} the reference shares)' if stats["known"] else '')
          + f' in {elapsed:.0f} s', flush=True)
    if not quiet:
        for style in styles:
            row = {s: by_style[(style, s)] for s in ('ok', 'failed', 'rejected', 'inconclusive', 'violated') if by_style[(style, s)]}
            print(f'  {style}: {row}')
        for kind, count in sorted(kinds.items()):
            print(f'  proven {kind}: {count} sites seen')
    if only is None and not accepted:
        print('proof mutants: no mutant ran', file=sys.stderr)
        return 1
    return 1 if found else 0


def main(argv=None, compiler: Path | None = None) -> int:
    cli = argparse.ArgumentParser(prog='python3 -m tools.compiler.proof_mutants', description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--compiler', type=Path, help='the compiler to check (default: the cached build)')
    cli.add_argument('--seed', type=int, default=1)
    cli.add_argument('--minutes', type=float, default=15)
    cli.add_argument('-n', '--workers', type=int, default=2)
    cli.add_argument('--per-program', type=int, help='mutants per program and round (default 24)')
    cli.add_argument('--styles', nargs='+', choices=STYLES, default=STYLES)
    cli.add_argument('--only', help='mutate only this corpus program (its label)')
    cli.add_argument('--added-since', metavar='REF',
                     help='mutate only the programs added since REF (a branch\'s new cases); '
                          'mutants per program default to 500')
    cli.add_argument('--focus', choices=('calls',), help='mutate only programs with a proven line calling one of their functions')
    cli.add_argument('--failures', type=Path, default=FAILURES)
    cli.add_argument('--work', type=Path, default=SCRATCH)
    cli.add_argument('--stop-on-failure', action='store_true')
    cli.add_argument('--reference', type=Path,
                     help='count only failures this compiler rejects (others are known bugs)')
    cli.add_argument('-q', '--quiet', action='store_true')
    options = cli.parse_args(argv)
    headless.activate()
    compiler = options.compiler or compiler
    if compiler is None:
        cli.error('pass --compiler')
    return run(Path(compiler).resolve(), seed=options.seed, minutes=options.minutes, workers=options.workers,
               per_program=options.per_program or (500 if options.added_since else 24), failures=options.failures.expanduser().resolve(),
               work=options.work.expanduser().resolve(), only=options.only, styles=tuple(options.styles), focus=options.focus,
               stop_on_failure=options.stop_on_failure, quiet=options.quiet,
               reference_compiler=options.reference.resolve() if options.reference else None,
               added_since=options.added_since)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
