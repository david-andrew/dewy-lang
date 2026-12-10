"""Small generated programs for the proof mutation tester: every fact source × way to write × use.

    python3 -m tools.compiler.proof_matrix --compiler PATH [--reference PATH] [--list]

Random placement in corpus programs (proof_mutants.py) makes some shapes rarely. Here each
program establishes one fact (a guard, a length guard, an array of positions, a key-filling
loop, a loop position, a narrowed optional, a record's invariant, a float or vector-lane
guard), then writes to what the fact is about in one of the mutation styles, then uses the
fact (an index read or store, a dictionary read, a divisor, a narrowed use): once in
straight-line code and once with the use and the write repeated in a loop. All combinations
are enumerated; they are small. A program the compiler accepts runs in the checked build, and
a failed check is a fact rule that missed the write.
"""
from __future__ import annotations

import argparse
import concurrent.futures
from dataclasses import dataclass
import itertools
import re
from pathlib import Path
import shutil
import sys
import tempfile
import threading
import time

from tools import headless
from tools.compiler import proof_mutants as pm

FAILURES = pm.ROOT / 'build' / 'proof-matrix-failures'

PRELUDE = '''__pm_set = <T>(@n:T v:T):>void => { n = v }
__pm_set_after = <T>(u:T @n:T v:T):>void => { n = v }
__pm_clear = <T>(@n:T):>void => { n.clear() }
__pm_clear_after = <T>(u:int64 @n:T):>void => { n.clear() }
__pm_call = (g:(():>void)):>void => { g() }
Sets:type = [
    parent:array<int64> = []
    size:array<int64> = []
    root = (id:int64):>int64 => {
        let at = id
        let steps:int64 = 0
        loop parent[at] not=? at and steps <? 9 {
            at = parent[at]
            steps += 1
        }
        at
    }
    weight = (id:int64):>int64 => size[root(id)]
    last = ():>int64 => if parent.length >? 0 { weight(parent.length - 1) } else { 0 }
    add = ():>void => {
        parent.push(parent.length)
        size.push(1)
    }
]
'''


@dataclass(frozen=True)
class Subject:
    place: str   # what the fact is about: `k`, `xs`, `id.y`, `u.size`
    kind: str    # 'int', 'float', 'array', 'dict'
    type: str    # its written type, for typed helpers and unpacking
    bad: str     # a value that breaks the fact (for 'int' and 'float')

    @property
    def root(self) -> str:
        return self.place.split('.')[0]


@dataclass(frozen=True)
class Scenario:
    """One fact and one use. `{W}` marks where the write goes; `{U}` the use. `loop` repeats
    the use and the write in a loop after the fact is established (when the source has no loop
    of its own, else the write moves into the source's loop)."""
    source: str
    use: str
    params: str
    args: str
    body: str            # with {W} and {U}
    use_text: str
    subjects: tuple[Subject, ...]
    own_loop: bool = False   # the source's loop holds {W} in the loop variant
    loop_body: str = ''      # the body for the loop variant of an own-loop source
    main: str = ''           # main's body when f needs more than literal arguments

    def program(self, write: str, looped: bool, global_decl: str = '', args: str | None = None) -> str:
        if looped and self.own_loop:
            body = self.loop_body
        elif looped:
            body = self.body.replace('{W}\n    {U}', 'loop _r in [0..2) {\n        {U}\n        {W}\n    }')
        else:
            body = self.body
        body = body.replace('{U}', self.use_text).replace('{W}', write)
        return (PRELUDE + global_decl +
                f'f = ({self.params}):>int64 => {{\n    let s:int64 = 0\n    {body}\n    s\n}}\n' +
                (f'main = () => {{\n    {self.main}\n}}\n' if self.main else
                 f'main = () => printl(f({self.args if args is None else args}))\n'))


K = Subject('k', 'int', 'int64', '1000003')
KZ = Subject('k', 'int', 'int64', '0')
XS = Subject('xs', 'array', 'array<int64>', '')
D = Subject('d', 'dict', 'dict<int64 int64>', '')

SCENARIOS = (
    # an `if` guard on an index
    Scenario('if guard', 'index read', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 and k <? xs.length {\n    {W}\n    {U}\n    }', 's = xs[k]', (K, XS)),
    Scenario('if guard', 'index store', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 and k <? xs.length {\n    {W}\n    {U}\n    }', 'xs[k] = 7', (K, XS)),
    Scenario('if guard', 'divisor', 'k:int64', '4',
             'if k not=? 0 {\n    {W}\n    {U}\n    }', 's = 100 // k', (KZ,)),
    Scenario('if guard', 'dict read', 'k:int64', '1',
             'let d = dict<int64 int64>()\n    d[1] = 5\n    d[2] = 6\n    if k in? d {\n    {W}\n    {U}\n    }',
             's = d[k]', (K, D)),
    # a length guard
    Scenario('length guard', 'index read', 'xs:array<int64>', '[1 2 3]',
             'if xs.length >? 2 {\n    {W}\n    {U}\n    }', 's = xs[2]', (XS,)),
    Scenario('length guard', 'index store', 'xs:array<int64>', '[1 2 3]',
             'if xs.length >? 0 {\n    {W}\n    {U}\n    }', 'xs[0] = 7', (XS,)),
    Scenario('length guard', 'divisor', 'xs:array<int64>', '[1 2 3]',
             'if xs.length >? 0 {\n    {W}\n    {U}\n    }', 's = 100 // xs.length', (XS,)),
    # an array whose elements are positions in it, possibly empty
    Scenario('position array', 'index store', 'xs:array<int64>', '[4 5 6]',
             'let ys:array<int64> = [loop q in [0..xs.length) q]\n    if ys.length >? 0 {\n    {W}\n    {U}\n    }',
             'ys[0] = 0', (Subject('ys', 'array', 'array<int64>', ''),)),
    Scenario('position array', 'index read', 'xs:array<int64>', '[4 5 6]',
             'let ys:array<int64> = [loop q in [0..xs.length) q]\n    if ys.length >? 0 {\n    {W}\n    {U}\n    }',
             's = xs[ys[0]]', (Subject('ys', 'array', 'array<int64>', ''), XS)),
    # a dictionary filled from a list of its keys
    Scenario('key-filling loop', 'dict read', 'xs:array<int64>', '[1 2 3]',
             'let d = dict<int64 int64>()\n    let keys:array<int64> = []\n    loop v in xs {\n'
             '        if v not in? d { d[v] = 1; keys.push(v) }\n    }\n    {W}\n    loop kk in keys { {U} }',
             's = d[kk]', (D, Subject('keys', 'array', 'array<int64>', '')), own_loop=True,
             loop_body='let d = dict<int64 int64>()\n    let keys:array<int64> = []\n    loop v in xs {\n'
                       '        if v not in? d { d[v] = 1; keys.push(v) }\n        {W}\n    }\n    loop kk in keys { {U} }'),
    # the last position a loop saw
    Scenario('loop position', 'index read', 'xs:array<int64>', '[1 2 3]',
             'let k:int64 = 0\n    if xs.length =? 0 { return 0 }\n    loop i in [0..xs.length) {\n'
             '        if xs[i] >? 1 { k = i }\n    }\n    {W}\n    {U}', 's = xs[k]', (K, XS), own_loop=True,
             loop_body='let k:int64 = 0\n    if xs.length =? 0 { return 0 }\n    loop i in [0..xs.length) {\n'
                       '        if xs[i] >? 1 { k = i }\n        {W}\n    }\n    {U}'),
    # a narrowed optional holding a position
    Scenario('narrowed optional', 'index read', 'xs:array<int64>', '[1 2 3]',
             'let b:int64? = none\n    loop i in [0..xs.length) {\n        if b isnt? none {\n            {U}\n'
             '            {W}\n        } else { b = i }\n    }', 's = xs[b]',
             (Subject('b', 'int', 'int64', '1000003'), XS)),
    Scenario('narrowed optional', 'narrowed use', 'k:int64', '3',
             'let b:int64? = if k >? 0 { k } else { none }\n    if b isnt? none {\n    {W}\n    {U}\n    }',
             's = b', (Subject('b', 'int', 'int64?', 'none'),)),
    # a record's invariant: every parent is a position, sizes as long as parents
    Scenario('record invariant', 'index read', 'n:int64', '3',
             'let u = Sets[]\n    loop _ in [0..n) { u.add() }\n    {W}\n    {U}', 's = u.last()',
             (Subject('u.size', 'array', 'array<int64>', ''), Subject('u.parent', 'array', 'array<int64>', ''),
              Subject('u', 'record', 'Sets', 'tie'), Subject('u', 'record', 'Sets', 'positions'))),
    # a record lent to a function, which relies on its invariants at entry (hole 4's shape)
    Scenario('lent record invariant', 'index read', '@u:Sets', '', '{W}\n    {U}', 's = u.last()',
             (Subject('u.size', 'array', 'array<int64>', ''), Subject('u.parent', 'array', 'array<int64>', ''),
              Subject('u', 'record', 'Sets', 'tie'), Subject('u', 'record', 'Sets', 'positions')),
             main='let v = Sets[]\n    loop _ in [0..3) { v.add() }\n    printl(f(@v))\n    printl(v.last())'),
    # a float guard and a vector-lane guard
    Scenario('float guard', 'index read', 't:float64', '2.5',
             'let xs = [5 6 7 8]\n    if 0.0 <=? t and t <? 4.0 {\n    {W}\n    {U}\n    }', 's = xs[int(t)]',
             (Subject('t', 'float', 'float64', '-1.0'),)),
    Scenario('lane guard', 'index read', 'xs:array<int32> id:ivec2', '[int32(1) 2 3] ivec2(1 1)',
             'if id.y >=? 0 and id.y <? xs.length {\n    {W}\n    {U}\n    }', 's = int64(xs[id.y])',
             (Subject('id.y', 'int', 'int32', '-1'),)),
)

WRITE_STYLES = tuple(s for s in pm.STYLES if s != 'result') + ('dropped guard',)


def write(style: str, subject: Subject) -> str | None:
    """The statement that changes subject in this style; None where the style cannot."""
    p, r, kind = subject.place, subject.root, subject.kind
    scalar = kind in ('int', 'float')
    inner = f'{p} = {subject.bad}' if scalar else f'{p}.clear()'
    if style == 'direct':
        return inner
    if style == 'helper':
        return f'__pm_set(@{p} {subject.bad})' if scalar and subject.bad != 'none' else \
            None if scalar else f'__pm_clear(@{p})'
    if style == 'closure':
        return f'let __pm_c = ($capture @{r}):>void => {{ {inner} }}\n    __pm_c()'
    if style == 'function value':
        if scalar and '.' not in p and subject.bad != 'none':
            return (f'let __pm_f = (@n:{subject.type} v:{subject.type}):>void => {{ n = v }}\n'
                    f'    __pm_f(@{p} {subject.bad})')
        return f'__pm_call(($capture @{r}):>void => {{ {inner} }})'
    if style == 'unpacking':
        if scalar:
            return f'let __pm_u:{subject.type} = {p}\n    [{p} __pm_u] = [{subject.bad} {p}]'
        return f'let __pm_u:{subject.type} = {subject.type}()\n    [{p} __pm_u] = [__pm_u {p}]' if kind == 'dict' \
            else f'let __pm_u:{subject.type} = []\n    [{p} __pm_u] = [__pm_u {p}]'
    if style == 'defer':
        return f'defer {{ {inner} }}'
    if style == 'place loop':
        if kind == 'array':
            return f'loop @__pm_e in {p} {{ __pm_e = 1000003 }}'
        return f'let __pm_pl = [0]\n    loop @__pm_e in __pm_pl {{ {inner} }}'
    if style == 'copy between writes':
        first = f'{p} = {p}' if scalar else f'{p}.extend([])'
        return f'{first}\n    let __pm_cp = {r}\n    {inner}'
    if style == 'extend self':
        return f'{p}.extend({p})' if kind == 'array' else None
    if style == 'later argument':
        if scalar:
            return f'__pm_set_after({p} @{p} {subject.bad})' if subject.bad != 'none' else None
        return f'__pm_clear_after({p}.length @{p})'
    if style == 'global':
        return 'let __pm_r = __pm_g()'
    return None


def record_inner(r: str, broken: str) -> str:
    """Change record r so one invariant fails: `tie` grows parent alone, `positions` adds a
    parent that is no position."""
    if broken == 'tie':
        return f'{r}.parent.push({r}.parent.length)'
    return f'{r}.parent.push(1000003); {r}.size.push(1)'


def record_restore(r: str, broken: str) -> str:
    """Undo record_inner, so the record keeps its invariants when the function returns."""
    if broken == 'tie':
        return f'{r}.size.push(1)'
    return f'{r}.parent.pop(); {r}.size.pop();'


def record_write(style: str, subject: Subject) -> str | None:
    p, inner = subject.place, record_inner(subject.place, subject.bad)
    return {
        'direct': inner,
        'helper': f'__pm_rec(@{p})',
        'callee': f'__pm_rec(@{p})',
        'later argument': f'__pm_rec2(0 @{p})',
        'closure': f'let __pm_c = ($capture @{p}):>void => {{ {inner} }}\n    __pm_c()',
        'function value': f'__pm_call(($capture @{p}):>void => {{ {inner} }})',
        'defer': f'defer {{ {inner} }}',
        'place loop': f'let __pm_pl = [0]\n    loop @__pm_e in __pm_pl {{ {inner} }}',
        'copy between writes': f'__pm_rec(@{p})\n    let __pm_cp = {p}\n    {inner}',
        'unpacking': f'let __pm_u = {p}\n    __pm_rec(@__pm_u)\n    [{p} __pm_u] = [__pm_u {p}]',
    }.get(style)


def programs():
    """(name, source) for every combination; the program-level styles change the source."""
    for scenario, looped in itertools.product(SCENARIOS, (False, True)):
        where = 'loop' if looped else 'straight'
        for style, subject in itertools.product(WRITE_STYLES, scenario.subjects):
            name = f'{scenario.source}/{scenario.use}/{style}/{subject.place}/{where}'
            if style == 'empty':
                if '[' in scenario.args:
                    yield name, scenario.program('', looped, args=pm_empty(scenario.args))
                continue
            if style in ('inclusive range', 'larger step'):
                base = scenario.program('', looped)
                changed = base.replace('[0..xs.length)', '[0..xs.length]') if style == 'inclusive range' \
                    else base.replace('[0..xs.length)', '[0, 2..xs.length)')
                if changed != base:
                    yield name, changed
                continue
            if style == 'global':
                if subject.place not in ('xs', 'k') or f'{subject.place}:' not in scenario.params:
                    continue
                # the subject becomes a global the function reads, and a pure-looking call writes it
                params = ', '.join(x for x in scenario.params.split(' ') if not x.startswith(subject.place + ':'))
                inner = f'{subject.place} = {subject.bad}' if subject.kind == 'int' else f'{subject.place}.clear()'
                # (xs is the first argument and k the last, in every scenario that has them)
                if subject.place == 'xs':
                    value = scenario.args[:scenario.args.index(']') + 1]
                    rest = scenario.args[len(value):].strip()
                else:
                    rest, _, value = scenario.args.rpartition(' ')
                decl = (f'let {subject.place}:{subject.type} = {value}\n'
                        f'__pm_g = ():>int64 => {{ {inner}; 0 }}\n')
                plain = Scenario(scenario.source, scenario.use, params.replace(',', ''), rest, scenario.body,
                                 scenario.use_text, scenario.subjects, scenario.own_loop, scenario.loop_body)
                yield name, plain.program(write(style, subject), looped, decl)
                continue
            if subject.kind == 'record':
                text = record_write(style, subject)
                if text is not None:
                    # (a function lent the whole record changes one of its fields, as `half(@s)` does)
                    # (each breaks one invariant, relies on it, then restores it, as `half(@s)` does:
                    # a writer that left it broken would drop the invariant for every function)
                    middle = f'{record_inner("s", subject.bad)}; printl(s.last()); {record_restore("s", subject.bad)}'
                    decl = (f'__pm_rec = (@s:Sets):>void => {{ {middle} }}\n'
                            f'__pm_rec2 = (v:int64 @s:Sets):>void => {{ if v not=? v {{ return }}; {middle} }}\n')
                    program = scenario.program(text, looped, decl)
                    if '__pm_rec' not in text:
                        restore = record_restore(subject.place, subject.bad)
                        if looped:
                            # (after the loop: each pass relies on the record the last pass broke)
                            program = program.replace('\n    s\n}\nmain', f'\n    {restore}\n    s\n}}\nmain', 1)
                        else:
                            use = scenario.use_text
                            program = program.replace(use, f'{use}\n    {restore}', 1)
                    yield name + f'+{subject.bad}', program
                continue
            if style == 'callee':
                # a declared function given a value, then the place, which it may change
                if subject.bad == 'none' or '.' in subject.place and subject.kind != 'array':
                    continue
                inner = 'q = v' if subject.kind in ('int', 'float') else 'q.clear()'
                value = subject.bad if subject.kind in ('int', 'float') else '0'
                vtype = subject.type if subject.kind in ('int', 'float') else 'int64'
                decl = f'__pm_typed = (v:{vtype} @q:{subject.type}):>void => {{ if v not=? v {{ return }}; {inner} }}\n'
                yield name, scenario.program(f'__pm_typed({value} @{subject.place})', looped, decl)
                continue
            if style == 'dropped guard':
                # the use without the fact: what the program would be had it not checked
                if subject is not scenario.subjects[0]:
                    continue
                base = scenario.program('', looped)
                unguarded = re.sub(r'if [^{}\n]*\{\n(    (?:loop _r[^\n]*\n(?:.*\n){3}|\n    [^\n]*\n))    \}', r'\1', base)
                if unguarded != base:
                    yield name, unguarded
                    if '[' in scenario.args:
                        # (and from empty arrays, where the guard mattered)
                        empty = pm_empty(scenario.args)
                        yield name + '+empty', unguarded.replace(f'f({scenario.args}))', f'f({empty}))')
                continue
            text = write(style, subject)
            if text is not None:
                yield name, scenario.program(text, looped)


def pm_empty(args: str) -> str:
    return re.sub(r'\[[^\[\]]*\]', '[]', args)


def run(compiler: Path, *, reference: Path | None = None, workers: int = 2, failures: Path = FAILURES,
        work: Path = pm.SCRATCH, only: str | None = None, quiet: bool = False) -> int:
    started = time.monotonic()
    work.mkdir(parents=True, exist_ok=True)
    scratch = Path(tempfile.mkdtemp(prefix='matrix-', dir=work))
    (scratch / 'reference').mkdir()
    runner = pm.Runner(compiler, scratch)
    judge = pm.Runner(reference, scratch / 'reference') if reference else None
    items = [(n, s) for n, s in programs() if only is None or only in n]
    stats: dict[str, int] = {}
    found = []
    lock = threading.Lock()

    def one(index_item):
        index, (name, source) = index_item
        program = pm.Program(f'matrix-{index}', source, None, 'matrix.dewy')
        status, detail = runner.check(program, source)
        if status == 'violated' and judge is not None and judge.check(program, source)[0] != 'rejected':
            status = 'known'
        with lock:
            stats[status] = stats.get(status, 0) + 1
            if status in ('violated', 'crash'):
                # (a compiler crash is kept too, to reproduce, though it fails no proof)
                failures.mkdir(parents=True, exist_ok=True)
                stem = name.replace('/', '-').replace(' ', '_')
                target = failures / (stem + '.dewy' if status == 'violated' else f'crash-{stem}.dewy')
                comment = ''.join(f'# {line}\n' for line in detail.splitlines()[:6])
                target.write_text(f'# {"proof violated" if status == "violated" else "compiler crash"}:\n{comment}# {name}\n'
                                  + source)
                if status == 'violated':
                    found.append(target)
                print(f'proof matrix: {name}: {status}: {detail.splitlines()[0] if detail else ""}; see {target}',
                      file=sys.stderr, flush=True)
            elif status == 'known' and not quiet:
                print(f'proof matrix: {name}: {status} {detail}', file=sys.stderr, flush=True)

    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(workers, pm.MAX_WORKERS))) as pool:
            list(pool.map(one, enumerate(items)))
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print(f'proof matrix: {len(items)} programs: ' + ', '.join(f'{v} {k}' for k, v in sorted(stats.items()))
          + f' in {time.monotonic() - started:.0f} s', flush=True)
    return 1 if found else 0


def main(argv=None) -> int:
    cli = argparse.ArgumentParser(prog='python3 -m tools.compiler.proof_matrix', description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--compiler', type=Path)
    cli.add_argument('--reference', type=Path, help='count only failures this compiler rejects')
    cli.add_argument('-n', '--workers', type=int, default=2)
    cli.add_argument('--only', help='only combinations whose name contains this')
    cli.add_argument('--failures', type=Path, default=FAILURES)
    cli.add_argument('--work', type=Path, default=pm.SCRATCH)
    cli.add_argument('--list', action='store_true', help='print the combinations and stop')
    options = cli.parse_args(argv)
    if options.list:
        for name, _ in programs():
            print(name)
        return 0
    if options.compiler is None:
        cli.error('pass --compiler')
    headless.activate()
    return run(options.compiler.resolve(), reference=options.reference.resolve() if options.reference else None,
               workers=options.workers, failures=options.failures.expanduser().resolve(),
               work=options.work.expanduser().resolve(), only=options.only)


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1:]))
