"""Rules about contracts (on parameters, results, fields, elements and arms) that claimed too
much, each with the program that broke it, its variants, and a correct program next to it that
still compiles."""
import subprocess

import pytest

from tests.support import compiler  # noqa: F401
from tests.waiting import patience

REJECTED = {}
ACCEPTED = {}

# An omitted argument's default was never checked against a contract naming other parameters.
AT = '''K = 5
f = %s => %s
main = () => {
    let none_:array<int64> = []
    let two:array<int64> = [1 2]
    printl(f(%s))
}
'''
DEFAULTS = {
    'literal': ('(a:int64 b:int64<0 <=? b <=? a> = 5):>int64', '{if a <? 3 {return [5 6 7][b]}  0}', '2', '5', '0\n'),
    'constant': ('(a:int64 b:int64<0 <=? b <=? a> = K):>int64', '{if a <? 3 {return [5 6 7][b]}  0}', '2', '6', '0\n'),
    'before': ('(b:int64<0 <=? b <=? a> = 5 a:int64 = 2):>int64', '{if a <? 3 {return [5 6 7][b]}  0}', '', 'a=7', '0\n'),
    'empty_array': ('(xs:array<int64> i:int64<0 <=? i <? xs.length> = 0):>int64', 'xs[i]', 'none_', 'two', '1\n'),
    'place': ('(@xs:array<int64> i:int64<0 <=? i <? xs.length> = 0):>int64', 'xs[i]', '@none_', '@two', '1\n'),
    'text': ('(s:string i:int64<0 <=? i <? s.length> = 1):>string', 's[i]', '"a"', '"ab"', 'b\n'),
    'generic': ('<T>(xs:array<T> i:int64<0 <=? i <? xs.length> = 1):>T', 'xs[i]', 'none_', 'two', '2\n'),
    'length': ('(n:int64 xs:array<int64 length =? n> = [1 2]):>int64', '{if n >? 0 {return xs[n - 1]}  0}', '4', '2', '2\n'),
    'shape': ('(g:array<int64 length=[n]> xs:array<int64 length=[n]> = [1 2]):>int64',
              '{if g.length >? 0 {return xs[g.length - 1]}  0}', '[7 8 9]', '[7 8]', '2\n'),
    'optional': ('(a:int64 b:int64<0 <=? b <=? a> | none = 5):>int64',
                 '{if a <? 3 and b isnt? none {return [5 6 7][b]}  0}', '2', '5', '0\n'),
    'union': ('(a:int64 b:int64<0 <=? b <=? a> | string = 5):>int64',
              '{if a <? 3 and b is? int64 {return [5 6 7][b]}  0}', '2', '5', '0\n'),
}
for name, (head, body, bad, good, out) in DEFAULTS.items():
    REJECTED[f'default_{name}'] = AT % (head, body, bad)
    ACCEPTED[f'default_{name}'] = AT % (head, body, good), out
REJECTED['default_handle'] = '''f = (a:int64 b:int64<0 <=? b <=? a> = 5):>int64 => {if a <? 3 {return [5 6 7][b]}  0}
main = () => { let g = @f  printl(g(2)) }
'''
REJECTED['default_method'] = '''S:type = [xs:array<int64>
    at = (i:int64<0 <=? i <? xs.length> = 5):>int64 => xs[i]
]
main = () => { let s = S[[1]]  printl(s.at()) }
'''
ACCEPTED['default_method'] = REJECTED['default_method'].replace('= 5)', '= 0)'), '1\n'

# A narrowed optional field's compound update, or a store through a place naming it, wrote the
# payload without the check on its sibling.
SCORE = '''Reading:type = [top:int64 score:int64<(<=? top)> | none]
pick = (r:Reading):>int64 => {
    if r.top <? 3 and r.score isnt? none and r.score >=? 0 {return [5 6 7][r.score]}
    0
}
main = () => {
    let r = Reading[2 1]
    if r.score isnt? none {%s}
    printl(pick(r))
}
'''
for name, bad, good in (
    ('compound', 'r.score += 8', 'r.score += 1'),
    ('place', 'let p = @r.score  p = 8', 'let p = @r.score  p = 2'),
    ('place_compound', 'let p = @r.score  p += 8', 'let p = @r.score  p += 1'),
    ('second', 'r.score += 1  r.score += 1', 'r.score -= 1  r.score += 2'),
):
    REJECTED[f'narrowed_field_{name}'] = SCORE % bad
    ACCEPTED[f'narrowed_field_{name}'] = SCORE % good, '7\n'

# What a dictionary's facts call its elements, whether a key is in it, was taken for a value below
# the sibling's length: asking for a key made the sibling non-empty.
IDS = '''R:type = [nodes:array<int64> = []
    ids:dict<int64 int64<(<? nodes.length)>> = []]
g = (@r:R):>int64 => {
    %s
}
main = () => {
    let r = %s
    printl(g(@r))
}
'''
REJECTED['sibling_dict_has'] = IDS % ('let known = r.ids.has(3)\n    r.nodes[0]', 'R[]')
ACCEPTED['sibling_dict_has'] = IDS % ('if r.ids.has(3) {return r.nodes[r.ids[3]]}\n    0', 'R[[5] [3->0]]'), '5\n'

# A contract on an optional's payload or one arm of a union was assumed of the value whatever it
# held: `none` below n made n positive, an empty range made what follows unreachable, and one
# arm's length was every arm's.
ARMS = '''N:int64 = 0
%s
main = () => printl(%s)
'''
for name, head, body, bad, good, out in (
    ('empty_range', 'g = (t:addr<(<? N)>|none xs:array<int64>):>int64', 'xs[5]', 'g(none [])', None, ''),
    ('empty_literal', 'g = (t:addr<(<? 0)>|none xs:array<int64>):>int64', 'xs[5]', 'g(none [])', None, ''),
    ('bound', 'g = (n:int64 t:int64<5 <=? t <=? n>|none):>int64<(>=? 5)>', 'n', 'g(1 none)', None, ''),
    ('bound_present', 'g = (n:int64 t:int64<5 <=? t <=? n>|none):>int64<(>=? 5)>', '{if t is? none {return 9}  n}',
     None, 'g(7 6)', '7\n'),
    ('other_text', 'g = (u:array<int64 length >? 4>|string):>int64',
     'match u {x:array<int64> => x[4] y:string => if y[0] =? "a" {1} else {0}}', 'g("")', None, ''),
    ('own_text', 'g = (u:array<int64 length >? 4>|string):>int64', 'match u {x:array<int64> => x[4] y:string => y.length}',
     None, 'g("abcde")', '5\n'),
    ('other_array', 'g = (u:array<int64 length >? 4>|array<string>):>string',
     'match u {x:array<int64> => "no" y:array<string> => y[0]}', 'g(["a"][1..])', None, ''),
):
    if bad:
        REJECTED[f'arm_{name}'] = ARMS % (f'{head} => {body}', bad)
    else:
        ACCEPTED[f'arm_{name}'] = ARMS % (f'{head} => {body}', good), out

# The same of `d.get(k)` and `d.pop(k default=none)` where a sibling's length, a record's own
# invariant or a growing table bounds the dictionary's values.
for name, read in (('get', 'r.ids.get(3)'), ('pop', 'r.ids.pop(3 default=none)')):
    REJECTED[f'absent_value_{name}'] = IDS % (f'let e = {read}\n    r.nodes[0]', 'R[]')
    ACCEPTED[f'absent_value_{name}'] = IDS % (f'let e = {read}\n    if e is? none {{return 0}}\n    r.nodes[e]',
                                              'R[[5] [3->0]]'), '5\n'
TABLE = '''D:type = [
    ids:dict<int64 int64> = []
    parent:array<int64> = []
    size:array<int64> = []
]
ens = (@r:D k:int64):>int64 => {
    let e = r.ids.get(k)
    if e isnt? none {return e}
    let id = r.parent.length
    r.ids[k] = id
    r.parent.push(id)
    r.size.push(1)
    id
}
look = (r:D k:int64):>int64 => {
    let e = r.ids.get(k)
    %s
}
main = () => {
    let r = D[]
    printl(look(r 3))
    ens(@r 5);
    ens(@r 6);
    printl(look(r 6))
}
'''
REJECTED['absent_value_invariant'] = TABLE % 'r.parent[0]'
REJECTED['absent_value_self_index'] = TABLE % 'if e is? none {return 0}\n    r.size[r.size[e]]'
ACCEPTED['absent_value_invariant'] = TABLE % 'if e is? none {return 0}\n    r.parent[r.parent[e]]', '0\n1\n'

# What a function's returns say of one member of its result (its length one less than an
# argument's, an index into it) was stated of the argument whatever was returned.
RESULT = '''Bad:type = [code:int64]
f = (xs:array<int64>):>%s => {
    if xs.length =? 0 {return %s}
    %s
}
g = (xs:array<int64>):>int64 => {
    let t = f(xs)
    %s
}
main = () => {
    let a:array<int64> = %s
    printl(g(a))
}
'''
FIND = 'loop i in [0..xs.length) {if xs[i] >? 3 {return i}}\n    Bad[1]'
for name, ret, other, body, test, use, out in (
    ('index', 'int64|Bad', 'Bad[2]', FIND, 't isnt? int64', 'xs[t]', '7\n'),
    ('shorter', 'array<int64>|Bad', 'Bad[2]', 'xs[1..]', 't is? Bad', 'xs[t.length]', '7\n'),
    ('tuple', '[int64 int64]|none', 'none', '[0 xs.length - 1]', 't is? none', 'xs[t[1]]', '7\n'),
):
    if name == 'index':
        REJECTED[f'result_{name}'] = RESULT % (ret, other, body, f'if {test} {{return xs[0]}}\n    0', '[]')
    REJECTED[f'result_{name}_unread'] = RESULT % (ret, other, body, f'let q = xs[0]\n    if {test} {{return 0}}\n    {use}', '[]')
    ACCEPTED[f'result_{name}'] = RESULT % (ret, other, body, f'if {test} {{return 0}}\n    {use}', '[1 7]'), out

# The sum of an array was read by stating its elements' contract of a value made up for it: where
# nothing meets the contract, and the array is empty, everything after it was proven.
SUM = '''E:type = addr<(<? %s)>
g = (es:array<E%s> xs:array<int64>):>int64 => {
    let v = es.sum()
    xs[%s]
}
main = () => { printl(g(%s)) }
'''
REJECTED['sum_empty'] = SUM % ('0', '', '5', '[] []')
ACCEPTED['sum_limit'] = SUM.replace('xs:array<int64>', 'xs:array<int64 length =? 5>') % ('3', ' length =? 2', 'v', '[2 2] [1 2 3 4 5]'), '5\n'

# A field's change was made in place, unchecked, where only a bound on elements was seen to name it:
# an optional sibling's contract was not looked at.
SPARE = '''R:type = [xs:array<int64> %sspare:%s length =? xs.length>|none]
f = (@r:R x:int64) => {%s}
g = (r:R) => {if r.spare isnt? none and r.xs.length >? 1 {printl(r.spare[1])}}
main = () => {
    let r = R[[1] %s]
    f(@r 4)
    g(r)
}
'''
REJECTED['spare_links'] = SPARE % ('ls:array<addr<(<? xs.length)>> ', 'array<int64', 'r.xs.push(x)', '[0] [1]')
REJECTED['spare_ids'] = SPARE % ('ids:dict<string addr<(<? xs.length)>> ', 'array<int64', 'r.xs.extend([x 2])', '["a" -> 0] [1]')
ACCEPTED['spare_links'] = SPARE % ('ls:array<addr<(<? xs.length)>> ', 'array<int64', 'r = R[[x 5] [1] [6 7]]', '[0] [1]'), '7\n'

# A string's contract in an optional field was assumed where present, and no change checked it.
SPARE = SPARE.replace(' length', '<length')
REJECTED['spare_text'] = SPARE % ('', 'string', 'r.xs.push(x)', '"1"')
REJECTED['spare_text_store'] = SPARE % ('', 'string', 'r.xs = [x 5]', '"1"')
REJECTED['spare_text_record'] = SPARE % ('', 'string', 'let s:string|none = "1"\n    r = R[[x 5] s]', '"1"')
ACCEPTED['spare_text'] = SPARE % ('', 'string', 'if r.xs.length =? 1 {r = R[[x 5] "ab"]}', '"1"'), 'b\n'

# A contract on a value deeper inside a field that names another field was never checked.
DEEP = '''R:type = [n:int64 xs:array<int64> f:%s]
main = () => {
    let r = R[1 [1] %s]
    printl(r.n)
}
'''
UNCHECKED = {
    'elements': ('array<int64<(<? n)>>', '[7]'),
    'optional_elements': ('array<addr<(<? xs.length)>>|none', '[7]'),
    'element_optionals': ('array<addr<(<? xs.length)>|none>', '[7]'),
    'dictionary_lists': ('dict<int64 array<addr<(<? xs.length)>>>', '[1 -> [7]]'),
    'optional_union': ('int64<(<=? n)>|string|none', 'none'),
    'tuple': ('[addr<(<? xs.length)> int64]', '[7 7]'),
    'members': ('array<int64<(in? xs)>>', '[7]'),
    'optional_members': ('array<int64<(in? xs)>>|none', '[7]'),
    'member_tuple': ('[int64<(in? xs)> int64]', '[7 7]'),
}
# A union field's arm naming a sibling was checked by the constructor alone: no store of either
# field checked it.
ARM_FIELD = '''U:type = [low:int64 high:int64<(<=? low)>|string]
nine = (@x:int64) => {x = 9}
f = (@r:U q:U k:int64) => {%s}
main = () => {
    let r = U[4 3]
    f(@r U[9 9] 5)
    printl(r.low)
}
'''
for name, change, out in (
    ('sibling', 'r.low = 1', None), ('lent_sibling', 'nine(@r.low)', None), ('spread', 'r = U[r... low=1]', None),
    ('value', 'r.high = k', None), ('value_place', 'let p = @r.high\n    p = k', None), ('other', 'r.high = q.high', None),
    ('update', 'if r.high is? int64 and r.high <? 9 {r.high += 8}', None), ('whole', 'r = U[1 q.high]', None),
    ('narrowed_place', 'if r.high is? int64 {let p = @r.high  p = k}', None),
    ('proven', 'if r.high is? int64 and r.high <? r.low {r.high += 1}\n    if r.high is? int64 and r.high <=? k {r.low = k}', '5\n'),
    ('other_arm', 'r.high = "a"\n    if r.high is? string {r.low = k}', '5\n'), ('both', 'r = U[k k]', '5\n'),
):
    text = ARM_FIELD % change
    if out is None:
        REJECTED[f'arm_field_{name}'] = text
    else:
        ACCEPTED[f'arm_field_{name}'] = text, out

# 12. A rational constant took the value the compiler had worked out for it, and no contract on the way
# was looked at: the program stopped at run time in every build, `--release` included.
RATIONAL = """Positive:type = rational<(>? 0)>
R:type = [q:Positive spare:Positive|none]
%s
main = () => {
    let r = R[1/2 none]
    let xs:array<Positive> = [1/2]
    let d:dict<int64 Positive> = [1->1/2]
    %s
    printl(r.q)
}
"""
for name, function, line in (
    ('let', '', 'let q:Positive = %s\n    printl(q)'), ('assign', '', 'let q:Positive = 5\n    q = %s\n    printl(q)'),
    ('field', '', 'r.q = %s'), ('optional_field', '', 'r.spare = %s'), ('built', '', 'r = R[%s none]'),
    ('element', '', 'xs[0] = %s\n    printl(xs[0])'), ('dictionary', '', 'd[1] = %s\n    printl(d[1])'),
    ('result', 'f = ():>Positive => %s', 'printl(f())'), ('argument', 'f = (q:Positive) => {printl(q)}', 'f(%s)'),
    ('union', '', 'let q:Positive|string = %s\n    if q isnt? string {printl(q)}'),
    ('union_result', 'f = ():>Positive|string => %s', 'let q = f()\n    if q isnt? string {printl(q)}'),
):
    text = RATIONAL % (function, line)
    REJECTED[f'rational_{name}'] = text.replace('%s', '0')
    ACCEPTED[f'rational_{name}'] = text.replace('%s', '3'), {
        'field': '3\n', 'optional_field': '1/2\n', 'built': '3\n'}.get(name, '3\n1/2\n')

# 13. An owner put in an array or tuple, read out of one, or given back by a block goes through its
# move or copy hook, which may change it; its fields were taken to be what they were before.
OWNER = """H:type = [k:int64
    $__move__ = ():>H => H[99]
    $__copy__ = ():>H => H[98]
]
S:type = [h:H n:int64]
E:type = [hs:array<H>]
f = (xs:array<int64 length =? 2>):>int64 => {
    let h = H[1]
    %s
}
main = () => {printl(f([1 2]))}
"""
for name, body in {
    'array': 'let hs = [h]\n    xs[hs[0].k]', 'second': 'let hs = [H[0] h]\n    xs[hs[1].k]',
    'fixed': 'let hs:array<H length=1> = [h]\n    xs[hs[0].k]', 'tuple': 'let t:[H int64] = [h 2]\n    xs[t[0].k]',
    'unpacked': 'let [a b] = [h 2]\n    xs[a.k]', 'inside': 'let s = E[[h]]\n    xs[s.hs[0].k]',
    'record': 'let t = [S[H[1] 1]]\n    let s = [t[0]]\n    xs[s[0].h.k]', 'read': 'let hs = [H[1]]\n    let g = hs[0]\n    xs[g.k]',
    'from_field': 'let s = S[H[1] 1]\n    let gs = [s.h]\n    xs[gs[0].k]', 'block': 'let g = {let q = H[1]  q}\n    xs[g.k]',
    'block_field': 'xs[{let q = H[1]  q}.k]',
}.items():
    REJECTED[f'owner_{name}'] = OWNER % body
ACCEPTED['owner_fresh'] = OWNER % 'let hs = [H[1] H[0]]\n    xs[hs[0].k + hs[1].k]', '2\n'
ACCEPTED['owner_checked'] = OWNER % 'let hs = [h]\n    if hs.length =? 1 and 0 <=? hs[0].k <? 2 {return xs[hs[0].k]}\n    7', '7\n'

# 15. A membership contract on an optional or union field's arm was checked by the constructor alone,
# and one deeper inside a field by nothing.
MEMBER = """Bag:type = [xs:array<int64>]
Key:type = [i:int64]
contains = (b:Bag k:Key):>bool => 0 <=? k.i <? b.xs.length
at = (b:Bag k:Key<(in? b)>):>int64 => b.xs[k.i]
clear = (@b:Bag):>void => {b.xs.clear()}
W:type = [b:Bag k:Key<(in? b)>|%s]
f = (@w:W e:Bag q:Key) => {%s}
main = () => {
    let w = W[Bag[[7 8 9]] Key[1]]
    f(@w Bag[[]] Key[2])
    printl(w.b.xs.length)
}
"""
for arm, empty in ('none', 'none'), ('string', '"a"'):
    for name, change in {
        'key': 'w.k = q', 'bag': 'w.b = e', 'cleared': 'w.b.xs.clear()', 'lent': 'clear(@w.b)', 'spread': 'w = W[w... b=e]',
        'place': 'let p = @w.k\n    p = q', 'whole': 'w = W[e w.k]',
    }.items():
        REJECTED[f'member_{arm}_{name}'] = MEMBER % (arm, change)
    ACCEPTED[f'member_{arm}_key'] = MEMBER % (arm, 'if q in? w.b {w.k = q}'), '3\n'
    ACCEPTED[f'member_{arm}_empty'] = MEMBER % (arm, f'w.k = {empty}'), '3\n'
    ACCEPTED[f'member_{arm}_read'] = MEMBER % (
        arm, f'let k = w.k\n    if k is? Key {{if k in? w.b {{printl(at(w.b k))}}}}'), '8\n3\n'

# 16. A parameter's or result's contract naming a parameter from inside a union's arm, a dictionary, a
# set or a generic record was never checked; nor were the integer types an arm's contract compares.
BURIED = {
    'arm_elements': 'f = (n:int64 x:array<int64<(<? n)>>|string) => {if x isnt? string {printl(x)}}\nmain = () => {f(2 [7])}\n',
    'dictionary': 'f = (n:int64 x:dict<int64 int64<(<? n)>>) => {printl(x)}\nmain = () => {f(2 [1->7])}\n',
    'set': 'f = (n:int64 x:set<int64<(<? n)>>) => {printl(x.length)}\nmain = () => {f(2 set[7])}\n',
    'record': 'Box:type = <T>[v:T]\nf = (n:int64 x:Box<int64<(<? n)>>) => {printl(x.v)}\nmain = () => {f(2 Box[7])}\n',
    'result': 'f = (n:int64):>array<int64<(<? n)>>|string => [7]\nmain = () => {printl(f(2) is? string)}\n',
    'arm_width': 'f = (b:int64 a:uint64<(<=? b)>|string) => {if a isnt? string {printl(a)}}\nmain = () => {f(-1 uint64(5))}\n',
    'result_width': 'f = (b:int64):>uint64<(<=? b)>|string => uint64(5)\nmain = () => {printl(f(-1) is? string)}\n',
    'field_width': 'W:type = [b:int64 a:uint64<(<=? b)>|string]\nmain = () => {let w = W[-1 uint64(5)]  printl(w.b)}\n',
    'field_cycle': 'W:type = [a:int64<(<=? b)>|string b:int64<(<=? a)>|string]\nmain = () => {let w = W[5 3]  printl(w.b is? string)}\n',
}
for name, text in BURIED.items():
    REJECTED[f'buried_{name}'] = text
ACCEPTED['arm_of_parameter'] = """f = (n:int64 x:int64<(<? n)>|string):>int64 => if x is? string {0} else {x}
main = () => {printl(f(9 7))}
""", '7\n'

# 17. A value stored in a variable, element or field of an optional or union type whose contract names
# a call's parameters or a record's fields was not checked at all, and reads held the rest of the
# contract (`0 <=? v`): `u = -3  xs[u]` read out of bounds.
UNBOUND = """R:type = [n:int64 un:int64<0 <=? un <? n>|%s]
g = (n:int64):>int64<v => 0 <=? v and v <? n>|%s => {if n >? 1 {return 1}  %s}
f = (xs:array<int64> r:R k:int64):>int64 => {
    %s
    if u is? int64 {if u <? xs.length {return xs[u]}}
    0
}
main = () => {printl(f([4 5 6] R[5 1] %s))}
"""
for arm, other in ('none', 'none'), ('string', '"a"'):
    for name, lines in {
        'result': 'let u = g(3)\n    u = k', 'field': 'let u = r.un\n    u = k', 'joined': 'let u = if k <? 0 {k} else {r.un}',
        'element': 'let us = [r.un]\n    us[0] = k\n    let u = us[0]', 'pushed': 'let us = [g(3)]\n    us.push(k)\n    let u = us[1]',
        'tuple': 'let t = [g(3) 1]\n    t[0] = k\n    let u = t[0]', 'store': 'let q = r\n    if k <? q.n {q.un = k}\n    let u = q.un',
    }.items():
        REJECTED[f'unbound_{arm}_{name}'] = UNBOUND % (arm, arm, other, lines, '(-3)')
        if name not in ('joined', 'store'):
            ACCEPTED[f'unbound_{arm}_{name}'] = UNBOUND % (arm, arm, other, lines, '2'), '6\n'
    ACCEPTED[f'unbound_{arm}_compared'] = UNBOUND % (arm, arm, other, 'let u = r.un\n    if u =? -1 or u =? k {return 7}', '2'), '5\n'

# 18. What a function named `contains` needs of its arguments, passed on to its callers, was not
# checked at a call: `3 in? v` read an empty array's first element.
CONTAINS = """V:type = [xs:array<int64>]
contains = (v:V b:int64):>bool => v.xs[0] =? b
main = () => {
    let v = V[[]]
    %s
}
"""
for name, call in {
    'in': 'printl(3 in? v)', 'not_in': 'printl(3 not in? v)', 'test': 'if 3 in? v {printl(1)}', 'call': 'printl(contains(v 3))',
    'method': 'printl(v.contains(3))',
}.items():
    REJECTED[f'contains_{name}'] = CONTAINS % call
REJECTED['contains_divisor'] = """V:type = [n:int64]
contains = (v:V b:int64):>bool => 10 // b =? v.n
main = () => {printl(0 in? V[3])}
"""
ACCEPTED['contains'] = """V:type = [n:int64]
contains = (v:V b:int64):>bool => 10 // b =? v.n
main = () => {
    let v = V[5]
    printl(2 in? v)
    let k = 3
    if k in? v {printl(k)}
}
""", 'true\n'

# 19. A `return` inside a block that is part of a bool function's answer was read as the block's own
# value, so `not f(k)` gave what the early answer never said: xs[-1] was read.
EARLY = """f = (n:int64):>bool => %s
go = (k:int64) => {
    let xs = [4 5 6]
    if not f(k) {printl(xs[k])}
}
main = () => {
    go(%s)
}
"""
for name, body in {
    'local': '{let ok = {if n <? 0 {return false}  n <? 3}  not ok}', 'negated': 'not {if n <? 0 {return false}  n <? 3}',
    'pure': '{let ok = {if n * n >? 90 {return false}  0 <=? n <? 3}  not ok}',
}.items():
    REJECTED[f'early_{name}'] = EARLY % (body, '(-99)')
for name, body in {'guards': '{if n <? 0 {return false}  n <? 3}', 'tail': '{if n <? 0 {return false}  {let m = 3  return n <? m}}'}.items():
    ACCEPTED[f'early_{name}'] = EARLY.replace('if not f', 'if f') % (body, '1'), '5\n'

# 20. `u is? int64<(<? 3)> | string` left out the member that is only a part of one of u's (1 answered false)
PARTS = """Record:type = [value:int64]
show = (u:int64|string|bool|none) => {
    if u is? int64<(<? 3)>|string {printl"y{u}"} else {printl("n")}
}
split = (u:int64<(<? 10)>|string|Record) => {
    if u isnt? int64<(<? 3)>|int64<(>? 7)>|Record {printl(if u is? string {u} else {"middle"})} else {printl("part")}
}
item = ():>int64|string => 1
main = () => {
    show(5) show(1) show("a") show(true) show(none)
    split(5) split(1) split(9) split("b") split(Record[4])
    if item() is? int64<(<? 3)>|string {printl("item")}
}
"""
# (a part of a member the type also names whole adds nothing: tested after it, the value was the uint8)
ACCEPTED['is_parts_whole'] = """go = (u:uint8|int64) => {
    if u is? int64|int64<(>? 5)> {printl("y")} else {printl("n")}
}
main = () => {
    let byte:uint8 = 200
    go(byte) go(1) go(7)
}
""", 'n\ny\ny\n'
ACCEPTED['is_parts'] = PARTS, 'n\ny1\nya\nn\nn\nmiddle\npart\npart\nb\npart\nitem\n'
# 21. `n is? uint8<(<? 9)>` compared n with 9 alone: -1 and 1000 (`(>? 2)`) counted as uint8s; match said no
ACCEPTED['is_base_range'] = """below = (n:int64) => printl(if n is? uint8<(<? 9)> {let b:uint8 = n  "y{b}"} else {"n"})
above = (n:int32) => printl(if n isnt? uint16<(>? 9)> {"n"} else {"y{n}"})
big = (n:int) => printl(if n is? uint64<(not=? 9)> {"y{n}"} else {"n"})
wide = (n:uint64) => printl(if n is? int64<(not=? 9)> {"y{n}"} else {"n"})
one = (n:uint8) => printl(if n is? 1|200 {"y{n}"} else {"n"})
main = () => {
    below(3) below(9) below(-1)
    above(10) above(70000) above(-1)
    big(-1) big(9) big(10) big(int(uint64.max) + 1)
    wide(10) wide(uint64.max)
    one(1) one(200) one(2)
}
""", 'y3\nn\nn\ny10\nn\nn\nn\nn\ny10\nn\ny10\nn\ny1\ny200\nn\n'
REJECTED['is_parts_narrow'] = """go = (u:int64|string) => {
    if u is? int64<(<? 3)>|string {let text:string = u  printl(text)}
}
main = () => go(1)
"""


# (what a call's result holds, given back as a wider union's, keeps what every return says of it)
PASSED = """Failed:type = type of error & []
Late:type = type of error & []
make = (k:int64):>array<int>|Failed => {
    if k =? 0 return Failed[]
    %s
    return [1 2 3]
}
place = (k:int64):>int64|Failed => {
    if k =? 0 return Failed[]
    return 2
}
wide = (k:int64):>array<int>|Failed|Late => {
    if k =? 9 return Late[]
    return make(k)
}
at = (k:int64):>int64|Failed|Late => {
    if k =? 9 return Late[]
    return place(k)
}
main = () => {
    let s = wide(1) or_throw
    let i = at(1) or_throw
    printl(s[2] s[i])
}
"""
ACCEPTED['passed_through'] = PASSED % '', '3 3\n'
REJECTED['passed_through'] = PASSED % 'if k =? 1 return [1]'

# A loop's facts about the lines it scanned (all ASCII) stay with the lines, and don't become the
# literals' by a swap: a state of 32 projections or more, where they are found through an index key.
SCANNED = r'''headers = (buf:array<uint8>) => {
    let pos = 0
    let lines:array<string> = []
    loop true {
        let start = pos
        loop pos <? buf.length and buf[pos] not=? 13 {
            let c = buf[pos]
            if c <? 32 or c >? 126 return
            pos += 1
        }
        if pos+1 >=? buf.length return
        let line = buf[start..pos) as string ?? return
        pos += 2
        if line.is_empty break
        lines.push(line)
    }
    let other = ["first" "\u{600}:"]
%s    loop line in lines {
        let i = line.find(":") ?? return
        printl(line[i+1..])
    }
}
headers("a\r\n\r\n" as array<uint8>)
'''
REJECTED['scanned_swap'] = SCANNED % '''    let t = lines
    lines = other
    other = t
'''
REJECTED['scanned_assign'] = SCANNED % '    lines = other\n'
ACCEPTED['scanned_kept'] = SCANNED % '    other = lines\n', ''


@pytest.mark.parametrize('name', REJECTED)
def test_rejects_the_wrong_claim(compiler, tmp_path, name):
    program = tmp_path / 'main.dewy'
    program.write_text(REJECTED[name])
    run = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(30))
    text = run.stdout + run.stderr
    assert run.returncode != 0 and any(why in text for why in (
        'cannot prove', 'violates the declared contract', 'cannot be changed in place here',
        'dependent element contracts', 'element contract cannot depend', 'matching integer representations', 'expected string, found int64 | string')), text


@pytest.mark.parametrize('name', ACCEPTED)
def test_accepts_the_correct_neighbour(compiler, tmp_path, name):
    source, output = ACCEPTED[name]
    program = tmp_path / 'near.dewy'
    program.write_text(source)
    built = subprocess.run([compiler, '--internal-proof-check', 'build', program, '-o', tmp_path / 'near'],
                           capture_output=True, text=True, timeout=patience(60))
    assert built.returncode == 0, built.stdout + built.stderr
    ran = subprocess.run([tmp_path / 'near'], capture_output=True, text=True, timeout=patience(20))
    assert (ran.returncode, ran.stdout) == (0, output)


@pytest.mark.parametrize('name', UNCHECKED)
def test_refuses_a_field_contract_nothing_checks(compiler, tmp_path, name):
    program = tmp_path / 'deep.dewy'
    program.write_text(DEEP % UNCHECKED[name])
    run = subprocess.run([compiler, 'check', program], capture_output=True, text=True, timeout=patience(30))
    text = run.stdout + run.stderr
    assert run.returncode != 0 and 'a contract on a value inside the field cannot name another field' in text, text
