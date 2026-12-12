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
import dataclasses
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
__pm_push = <T>(@n:array<T> v:T):>void => { n.push(v) }
__pm_push_after = <T>(u:int64 @n:array<T> v:T):>void => { n.push(v) }
__pm_find = (@a:array<int64> k:int64):>int64|none => {
    loop i in [0..a.length) { if a[i] =? k { return i } }
    none
}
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
        return re.split(r'[.\[]', self.place)[0]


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
    decls: str = ''          # types or helpers the program needs before f
    loop_only: bool = False  # the fact is a loop's: no straight-line variant
    straight_only: bool = False  # the use consumes the fact (a pop): no looped variant

    def program(self, write: str, looped: bool, global_decl: str = '', args: str | None = None) -> str:
        if looped and self.own_loop:
            body = self.loop_body
        elif looped:
            body = self.body.replace('{W}\n    {U}', 'loop _r in [0..2) {\n        {U}\n        {W}\n    }')
        else:
            body = self.body
        body = body.replace('{U}', self.use_text).replace('{W}', write)
        return (PRELUDE + self.decls + global_decl +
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
    # a variable that starts as a copy and is written in a loop; the copy's guard is trusted
    Scenario('copied variable', 'index read', 'xs:array<int64> p:int64 c:bool', '[1 2] 1 true',
             'let a = p\n    {W}\n    if 0 <=? p and p <? xs.length {\n    {U}\n    }', 's = xs[a]',
             (Subject('a', 'int', 'int64', '3000'),), own_loop=True,
             loop_body='let a = p\n    let go = c\n    loop go {\n        {W}\n        go = false\n    }\n'
                       '    if 0 <=? p and p <? xs.length {\n    {U}\n    }'),
    # a place argument a later argument of the same call replaces
    Scenario('place argument', 'index read', 'other:array<int64> ys:array<int64> k:int64', '[1 2 3 4] [1] 4',
             'let xs = ys\n    let i = __pm_find(@xs {\n        {W}\n        k\n    })\n    if i =? none { return 0 }\n    {U}',
             's = ys[i]', (Subject('xs', 'list', 'array<int64>', 'other'),), own_loop=True,
             loop_body='let xs = ys\n    loop _r in [0..2) {\n    let i = __pm_find(@xs {\n        {W}\n        k\n    })\n'
                       '    if i =? none { return 0 }\n    {U}\n    }'),
    # what `x % 7` gave, remembered across a loop's passes while x changes
    Scenario('remembered result', 'index read', 'xs:array<int64> ys:array<int64> y:int64 w:int64',
             '[1 2 3] [8 15 1] 1 1', '', 'total = xs[z % 7]', (Subject('x', 'int', 'int64', '1000003'),), own_loop=True,
             loop_only=True,
             loop_body='let x = y\n    let z = w\n    let r = x % 7\n    if r >=? xs.length { return 0 }\n'
                       '    if z % 7 not=? r { return 0 }\n    let first = true\n    let total = 0\n'
                       '    loop v in ys {\n        {U}\n'
                       '        z = x\n        x = v\n        if true {\n            if x % 7 not=? r { return 0 }\n'
                       '        }\n        {W}\n        first = false\n'
                       '        let q = x % 7\n        let p = z % 7\n    }'),
    # a length guard on an array 1 records deep
    Scenario('deep place 1', 'index read', 'n:int64', '2',
             'let q = R1[R0[[1 2 3]]]\n    if n >=? 0 and n <? q.r.x.length {\n    {W}\n    {U}\n    }',
             's = q.r.x[n]', (Subject('q.r.x', 'array', 'array<int64>', ''),), decls='R0:type = [x:array<int64>]\nR1:type = [r:R0]\n'),
    # a length guard on an array 4 records deep
    Scenario('deep place 4', 'index read', 'n:int64', '2',
             'let q = R4[R3[R2[R1[R0[[1 2 3]]]]]]\n    if n >=? 0 and n <? q.r.r.r.r.x.length {\n    {W}\n    {U}\n    }',
             's = q.r.r.r.r.x[n]', (Subject('q.r.r.r.r.x', 'array', 'array<int64>', ''),), decls='R0:type = [x:array<int64>]\nR1:type = [r:R0]\nR2:type = [r:R1]\nR3:type = [r:R2]\nR4:type = [r:R3]\n'),
    # a length guard on an array 10 records deep
    Scenario('deep place 10', 'index read', 'n:int64', '2',
             'let q = R10[R9[R8[R7[R6[R5[R4[R3[R2[R1[R0[[1 2 3]]]]]]]]]]]]\n    if n >=? 0 and n <? q.r.r.r.r.r.r.r.r.r.r.x.length {\n    {W}\n    {U}\n    }',
             's = q.r.r.r.r.r.r.r.r.r.r.x[n]', (Subject('q.r.r.r.r.r.r.r.r.r.r.x', 'array', 'array<int64>', ''),), decls='R0:type = [x:array<int64>]\nR1:type = [r:R0]\nR2:type = [r:R1]\nR3:type = [r:R2]\nR4:type = [r:R3]\nR5:type = [r:R4]\nR6:type = [r:R5]\nR7:type = [r:R6]\nR8:type = [r:R7]\nR9:type = [r:R8]\nR10:type = [r:R9]\n'),
    # a length guard on an array 12 records deep
    Scenario('deep place 12', 'index read', 'n:int64', '2',
             'let q = R12[R11[R10[R9[R8[R7[R6[R5[R4[R3[R2[R1[R0[[1 2 3]]]]]]]]]]]]]]\n    if n >=? 0 and n <? q.r.r.r.r.r.r.r.r.r.r.r.r.x.length {\n    {W}\n    {U}\n    }',
             's = q.r.r.r.r.r.r.r.r.r.r.r.r.x[n]', (Subject('q.r.r.r.r.r.r.r.r.r.r.r.r.x', 'array', 'array<int64>', ''),), decls='R0:type = [x:array<int64>]\nR1:type = [r:R0]\nR2:type = [r:R1]\nR3:type = [r:R2]\nR4:type = [r:R3]\nR5:type = [r:R4]\nR6:type = [r:R5]\nR7:type = [r:R6]\nR8:type = [r:R7]\nR9:type = [r:R8]\nR10:type = [r:R9]\nR11:type = [r:R10]\nR12:type = [r:R11]\n'),
    # cells whose coordinate was checked when they were pushed, popped from a stack (318b08af4)
    Scenario('coordinate stack', 'index read', 'grid:array<int64> dirs:array<int64>', '[3 7] [1 0 (-7) 2]', '',
             's = grid[cur.col]', (Subject('stack', 'stack', 'array<Cell>', 'Cell["last" 1000003]'),),
             own_loop=True, loop_only=True, decls='Cell:type = [label:string col:int64]\n',
             loop_body='if grid.length =? 0 { return 0 }\n    let stack = [Cell["first" 0]]\n'
                       '    loop stack.length >? 0 {\n        let cur = stack.pop()\n        {U}\n'
                       '        if cur.label =? "first" {\n'
                       '            stack.extend([loop d in dirs if 0 <=? d <? grid.length Cell["last" d]])\n'
                       '            {W}\n        }\n    }'),
    # keys queued once the dictionary holds them (79fd10a9e)
    Scenario('key queue', 'dict read', 'n:int64', '5', '', 's = d[k]',
             (Subject('queue', 'stack', 'array<int64>', '1000003'),), own_loop=True, loop_only=True,
             loop_body='let d = dict<int64 int64>()\n    d[0] = 0\n    let queue:array<int64> = [0]\n    let i = 0\n'
                       '    loop i <? queue.length {\n        let k = queue[i]\n        i += 1\n        {U}\n'
                       '        if k <? n {\n            d[k + 1] = k\n            queue.push(k + 1)\n            {W}\n'
                       '        }\n    }'),
    # a count a neighborhood loop's center pass makes positive, then divided by (57659e2ee)
    Scenario('neighborhood count', 'divisor', 'image:array<int length=[h w]>', '', '',
             'sum // pixels', (Subject('pixels', 'int', 'int', '0'),), own_loop=True, loop_only=True,
             loop_body='let out = [loop y in [0..h) [loop x in [0..w) {\n        let sum = 0\n        let pixels = 0\n'
                       '        loop dy in [-1..1] loop dx in [-1..1] {\n            let r = y+dy\n            let c = x+dx\n'
                       '            if 0 <=? r <? h and 0 <=? c <? w {\n                sum += image[r c]\n'
                       '                pixels += 1\n            }\n        }\n        {W}\n        {U}\n    }]]\n'
                       '    printl(out.length)',
             main='let image:array<int length=[3 3]> = [[0 0 0] [0 90 0] [0 0 0]]\n    printl(f(image))'),
    # a stack lent through mutually recursive helpers, each pushing before it pops (06331faef)
    Scenario('lent stack', 'stack pop', 'depth:int', '3', '{W}\n    {U}', 'printl(__pm_cell(@st depth))',
             (Subject('st', 'array', 'array<int>', ''),),
             decls='__pm_cell = (@s:array<int> depth:int):>int => {\n    s.push(depth)\n'
                   '    if depth <=? 0 { return s.pop() }\n    let result = __pm_expr(@s depth - 1)\n'
                   '    let here = s.pop()\n    result + here\n}\n'
                   '__pm_expr = (@s:array<int> depth:int):>int => {\n'
                   '    if depth =? 5 { return 0 }\n    __pm_cell(@s depth)\n}\n'
                   'let st:array<int> = []\n'),
    # a small literal dictionary's values bound what is read from it (ad087b9d4)
    Scenario('literal dictionary', 'divisor', 'key:0..1', '0',
             'let table:totaldict<0..1 int> = [0 -> 2 1 -> 4]\n    {W}\n    {U}', 'printl(8 // table[key])',
             (Subject('table[0]', 'int', 'int', '0'),)),
    # a helper that always adds to the collection it is lent (d6191cf6a)
    Scenario('always-pushing helper', 'index read', 'n:int64', '0',
             'let xs:array<int64> = []\n    __pm_fill(@xs)\n    {W}\n    {U}', 's = xs[0]',
             (Subject('xs', 'array', 'array<int64>', ''),),
             decls='__pm_fill = (@xs:array<int64>):>void => {\n    if xs.length >? 0 {xs.pop();}\n    xs.push(7)\n}\n'),
    Scenario('always-pushing helper', 'stack pop', 'n:int64', '0',
             'let xs:array<int64> = []\n    __pm_fill(@xs)\n    {W}\n    {U}', 's = xs.pop()',
             (Subject('xs', 'array', 'array<int64>', ''),), straight_only=True,
             decls='__pm_fill = (@xs:array<int64>):>void => {\n    if xs.length >? 0 {xs.pop();}\n    xs.push(7)\n}\n'),
    # a counter stepped under a guard on its type's end (3dc1b767d, tests/cases/guarded_step)
    Scenario('guarded step', 'fixed-width fit', 'b:int64 step:int64', '9 2', '', 's = k',
             (Subject('k', 'int', 'int64', 'step + k'),), own_loop=True, loop_only=True,
             loop_body='if step <? 1 { return 0 }\n    let k:int64 = 0\n    loop k <? b {\n'
                       '        if k >? int64.max - step { break }\n        k += step\n        {W}\n    }\n    {U}'),
    Scenario('guarded range step', 'fixed-width fit', 'a:int64 step:int64 b:int64', '4 2 9',
             'if step <? 1 or a >? int64.max - step { return a }\n    {W}\n    {U}',
             'loop k in [a, a + step..b) { s = k }',
             (Subject('step', 'int', 'int64', 'int64.max'), Subject('a', 'int', 'int64', 'int64.max'))),
    # a stepped range's step, and a count, a position and a buffer index the library would refuse
    Scenario('nonzero step', 'range step', 'k:int64', '3', 'if k not=? 0 {\n    {W}\n    {U}\n    }',
             'loop i in [0, k..10) { s += 1 }', (KZ,)),
    Scenario('nonzero step', 'exact range step', 'k:int', '3', 'if k not=? 0 {\n    {W}\n    {U}\n    }',
             'loop i in [int(0), k..int(10)) { s += 1 }', (Subject('k', 'int', 'int', '0'),)),
    Scenario('nonnegative count', 'truncate', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 {\n    {W}\n    {U}\n    }', 'xs.truncate(k)', (Subject('k', 'int', 'int64', '-1'),)),
    Scenario('insert guard', 'insert', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 and k <=? xs.length {\n    {W}\n    {U}\n    }', 'xs.insert(7 k)', (K, XS)),
    Scenario('if guard', 'swap', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 and k <? xs.length {\n    {W}\n    {U}\n    }', 'xs.swap(0 k)', (K, XS)),
    Scenario('length guard', 'slice assignment', 'xs:array<int64> ys:array<int64>', '[1 2 3] [7 8]',
             'if xs.length >=? 2 and ys.length =? 2 {\n    {W}\n    {U}\n    }', 'xs[0..2) = ys',
             (XS, Subject('ys', 'array', 'array<int64>', ''))),
    # an exponent and a shift count of an `int`, which the library or the shift refuses negative
    Scenario('nonnegative count', 'exponent', 'k:int', '3', 'if k >=? 0 {\n    {W}\n    {U}\n    }',
             'printl(2 ^ k)', (Subject('k', 'int', 'int', '-1'),)),
    Scenario('nonnegative count', 'wrapping exponent', 'k:int64', '3', 'if k >=? 0 {\n    {W}\n    {U}\n    }',
             "printl(int64<overflow='wrap'>(2) ^ k)", (Subject('k', 'int', 'int64', '-1'),)),
    Scenario('nonnegative count', 'shift count', 'x:int k:int', '5 3', 'if k >=? 0 {\n    {W}\n    {U}\n    }',
             'printl(x << k)', (Subject('k', 'int', 'int', '-1'),)),
    Scenario('removal guard', 'removal', 'xs:array<int64> k:int64', '[1 2 3] 1',
             'if k >=? 0 and k <? xs.length {\n    {W}\n    {U}\n    }', 's = xs.pop(k)', (K, XS), straight_only=True),
    Scenario('buffer guard', 'gpu index', 'k:int64', '1',
             'let b = gpu_buffer<int32>(3)\n    if k >=? 0 and k <? b.length {\n    {W}\n    {U}\n    }',
             's = int64(b[k])', (K,)),
    Scenario('buffer guard', 'gpu read', 'k:int64 n:int64', '1 2',
             'let b = gpu_buffer<int32>(3)\n    if k >=? 0 and n >=? 0 and k + n <=? b.length {\n    {W}\n    {U}\n    }',
             's = cpu(b k n).length', (K, Subject('n', 'int', 'int64', '1000003'))),
    # shape contracts: a reshape's size and stacked rows of one length
    Scenario('shape guard', 'reshape', 'k:int64', '3',
             'let v:array<int64> = [1 2 3 4 5 6]\n    if k =? 3 {\n    {W}\n    {U}\n    }',
             's = reshape(v 2 k).length[1]', (K,)),
    Scenario('equal rows', 'stacked rows', 'xs:array<int64> ys:array<int64>', '[1 2] [3 4]',
             'if xs.length =? ys.length {\n    {W}\n    {U}\n    }', 's = [xs ; ys].length[0]',
             (XS, Subject('ys', 'array', 'array<int64>', '')), straight_only=True),
    # rows a filter kept, given a declared shape: written before or after the filter, and empty
    # (no rows are zero rows of the declared width)
    Scenario('filtered rows', 'declared shape', 'rows:array<array<int64>>', '[[1 2] [3] [4 5]]',
             'let good = [loop p in rows if p.length =? 2 p]\n    {W}\n    {U}',
             'let t:array<int64 length=[good.length 2]> = good\n    s = t.length[1]',
             (Subject('rows', 'array', 'array<array<int64>>', ''), Subject('good', 'array', 'array<array<int64>>', '')),
             own_loop=True,
             loop_body='let good:array<array<int64>> = []\n    loop _r in [0..2) {\n        {W}\n'
                       '        good = [loop p in rows if p.length =? 2 p]\n        {U}\n    }'),
    # a guard on an exact rational against a fraction, and a contract that needs it (refine_rational)
    Scenario('rational guard', 'rational contract', 'q:rational', '3/4',
             'if q >? 1/2 {\n    {W}\n    {U}\n    }', 's = __pm_half(q)',
             (Subject('q', 'int', 'rational', '1/4'), Subject('q.numerator', 'int', 'int', '1'),
              Subject('q.denominator', 'int', 'int', '100')),
             decls='__pm_half = (_q:rational<(>? 1/2)>):>int64 => 1\n'),
    Scenario('rational guard', 'divisor', 'q:rational', '3/4',
             'if q >? 0 {\n    {W}\n    {U}\n    }', 'printl(1 / q)',
             (Subject('q', 'int', 'rational', '0'), Subject('q.numerator', 'int', 'int', '0'))),
    Scenario('rational guard', 'divisor past a fraction', 'q:rational', '3/4',
             'if q >? 1/2 {\n    {W}\n    {U}\n    }', 'printl(1 / q)',
             (Subject('q', 'int', 'rational', '0'), Subject('q.numerator', 'int', 'int', '0'))),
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
    if kind == 'stack':
        # (a stack or queue given an element the fact does not cover)
        inner = f'{p}.push({subject.bad})'
        return {
            'direct': inner,
            'helper': f'__pm_push(@{p} {subject.bad})',
            'later argument': f'__pm_push_after({p}.length @{p} {subject.bad})',
            'closure': f'let __pm_c = ($capture @{r}):>void => {{ {inner} }}\n    __pm_c()',
            'function value': f'__pm_call(($capture @{r}):>void => {{ {inner} }})',
            'unpacking': f'let __pm_u = {p}\n    __pm_u.push({subject.bad})\n    [{p} __pm_u] = [__pm_u {p}]',
            'defer': f'defer {{ {inner} }}',
            'place loop': f'let __pm_pl = [0]\n    loop @__pm_e in __pm_pl {{ {inner} }}',
            'copy between writes': f'{p}.extend([])\n    let __pm_cp = {r}\n    {inner}',
            'extend self': f'{inner}\n    {p}.extend({p})',
        }.get(style)
    scalar = kind in ('int', 'float', 'list')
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
    """(name, source) for every combination, then the chains, then padded combinations."""
    for name, source in combinations():
        yield name, source
        if name.split('/')[0] in PADDED and name.endswith(('/straight', '/loop')):
            yield name + '+padded', padded(source)
    yield from chain_programs()


def combinations():
    """(name, source) for every combination; the program-level styles change the source."""
    for scenario, looped in itertools.product(SCENARIOS, (False, True)):
        if scenario.loop_only and not looped or scenario.straight_only and looped:
            continue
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
                plain = dataclasses.replace(scenario, params=params.replace(',', ''), args=rest)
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
                written = subject.kind in ('int', 'float', 'list')
                inner = 'q = v' if written else 'q.clear()'
                value = subject.bad if written else '0'
                vtype = subject.type if written else 'int64'
                decl = f'__pm_typed = (v:{vtype} @q:{subject.type}):>void => {{ if v not=? v {{ return }}; {inner} }}\n'
                yield name, scenario.program(f'__pm_typed({value} @{subject.place})', looped, decl)
                continue
            if style == 'dropped guard':
                # the use without the fact: what the program would be had it not checked
                if subject is not scenario.subjects[0]:
                    continue
                base = scenario.program('', looped)
                if 'if true {' in base:
                    # (a check made on the first pass only, where every pass needs it)
                    yield name, base.replace('if true {', 'if first {').replace('f([1 2 3] [8 15 1] 1 1)', 'f([1 2 3] [8 6 5 4] 1 1)')
                    continue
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


CHAIN_DEPTHS = (1, 2, 4, 8)
CHAIN_FORMS = ('direct', 'function value', 'partial', 'loop', 'branches')


def chain(depth: int, far: str) -> str:
    """Helpers h1..h{depth}, each calling the next; the last indexes with what it was given, so
    each one's inferred precondition is the last one's. A safe call first, then `far`."""
    helpers = ''.join(f'h{i} = (i:int64):>int64 => h{i + 1}(i)\n' for i in range(1, depth))
    return helpers + f'h{depth} = (i:int64):>int64 => {{\n    let xs = [1 2 3]\n    xs[i]\n}}\n'


def chain_programs(far: str = '9'):
    """Calls up a chain of helpers 1 to 8 deep that break the last one's precondition: directly,
    through a function value, as a partial call run later, in a loop, and by two ways up, one
    short (a1cc91b53, b181492ce). With `far` a safe index, each must build and run."""
    for depth, form in itertools.product(CHAIN_DEPTHS, CHAIN_FORMS):
        body = {
            'direct': f'printl(h1({far}))',
            'function value': f'printl(__pm_apply(@h1 {far}))',
            'partial': f'let late = @h1({far})\n    printl(late())',
            'loop': f'loop i in [0..{far}) {{ printl(h1(i)) }}' if far == '9' else 'loop i in [0..3) { printl(h1(i)) }',
            'branches': f'printl(near(1))\n    printl(h1({far}))',
        }[form]
        extra = f'near = (i:int64):>int64 => h{depth}(i)\n' if form == 'branches' else ''
        yield (f'precondition chain/{form}/depth {depth}',
               PRELUDE + chain(depth, far) + extra + '__pm_apply = (g:(int64:>int64) i:int64):>int64 => g(i)\n'
               f'main = () => {{\n    printl(h1(1))\n    {body}\n}}\n')
    # the library calls the program's own operators, which no caller there is asked to guard
    for name, decl, use in (
            ('sort', '__lt__ = (a:P b:P):>bool => a.xs[0] <? b.xs[0]', 'let ps = [P[e] P[e]]\n    ps.sort()\n    printl(ps.length)'),
            ('equality', '__eq__ = (a:P b:P):>bool => a.xs[0] =? b.xs[0]', 'let ps = [P[e] P[e]]\n    printl(ps.contains(P[e]))'),
            ('hash', 'hash = (a:P):>uint64 => a.xs[0].hash\n__eq__ = (a:P b:P):>bool => true',
             'let d = dict<P int64>()\n    d[P[e]] = 3\n    printl(d.length)')):
        empty = '[1]' if far != '9' else '[]'
        yield (f'precondition chain/library {name}/depth 1',
               PRELUDE + f'P:type = [xs:array<int64>]\n{decl}\n'
               f'main = () => {{\n    let e:array<int64> = {empty}\n    {use}\n}}\n')


PADDED = ('if guard', 'loop position', 'copied variable')


def padded(source: str, count: int = 250) -> str:
    """The program with `count` more live locals in f, around its fact and use (e6be28ebe,
    eb91c53b8): every value the prover tracks stays live to the end."""
    head = '    let s:int64 = 0\n'
    locals_ = ''.join(f'    let __pd{i}:int64 = {i}\n' for i in range(count))
    tail = ''.join(f'    if __pd{i} =? -1 {{ s = {i} }}\n' for i in range(count))
    start = source.index(head) + len(head)
    end = source.index('\n    s\n}\n', start)
    return source[:start] + locals_ + source[start:end] + '\n' + tail.rstrip('\n') + source[end:]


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
