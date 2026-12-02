"""The same type checker in Python over the same programs; run with --write to refresh expected.out."""
from pathlib import Path
import sys
import unicodedata

HERE = Path(__file__).parent
KEYWORDS = {'+', '-', '*', '<', '=', 'and', 'or', 'not', 'if', 'let', 'fn', 'rec', 'pair', 'fst', 'snd',
            'true', 'false', 'int', 'bool', '->'}
INT, BOOL = ('int',), ('bool',)


class Problem(Exception):
    def __init__(self, at, message):
        super().__init__(message)
        self.at = at
        self.message = message


class Sexp:
    def __init__(self, atom, kids, at, is_list):
        self.atom, self.kids, self.at, self.list = atom, kids, at, is_list


def is_space(c):
    return c.isspace()


class Reader:
    def __init__(self, cs, limit):
        self.cs, self.at, self.depth, self.limit = cs, 0, 0, limit

    def skip(self):
        while self.at < len(self.cs) and is_space(self.cs[self.at]):
            self.at += 1

    def read(self):
        self.skip()
        start = self.at
        if self.at >= len(self.cs):
            raise Problem(start, 'unexpected end')
        c = self.cs[self.at]
        if c == ')':
            raise Problem(start, 'unexpected )')
        if c == '(':
            if self.depth >= self.limit:
                raise Problem(start, f'nested deeper than {self.limit}')
            self.at += 1
            self.depth += 1
            kids = []
            while True:
                self.skip()
                if self.at >= len(self.cs):
                    raise Problem(start, 'unclosed (')
                if self.cs[self.at] == ')':
                    break
                kids.append(self.read())
            self.at += 1
            self.depth -= 1
            if not kids:
                raise Problem(start, 'empty ()')
            return Sexp('', kids, start, True)
        word = []
        while self.at < len(self.cs):
            d = self.cs[self.at]
            if is_space(d) or d in '()':
                break
            word.append(d)
            self.at += 1
        return Sexp(''.join(word), [], start, False)


def shown(t):
    if t[0] in ('int', 'bool'):
        return t[0]
    return f'({"->" if t[0] == "fn" else "pair"} {shown(t[1])} {shown(t[2])})'


def type_of(s):
    if not s.list:
        if s.atom in ('int', 'bool'):
            return (s.atom,)
        raise Problem(s.at, f'unknown type `{s.atom}`')
    head = s.kids[0].atom
    if len(s.kids) == 3 and head in ('->', 'pair'):
        a = type_of(s.kids[1])
        b = type_of(s.kids[2])
        return ('fn' if head == '->' else 'pair', a, b)
    raise Problem(s.at, 'a type is int, bool, (-> A B) or (pair A B)')


def lookup(env, name):
    for n, t in reversed(env):
        if n == name:
            return t
    return None


def expect(s, env, want, what):
    got = check(s, env)
    if got != want:
        raise Problem(s.at, f'{what} is {shown(got)}, not {shown(want)}')
    return got


def binder(s):
    if s.list or s.atom in KEYWORDS or not s.atom or s.atom[0].isdigit() or s.atom[0] == '-':
        raise Problem(s.at, f'cannot bind `{"(...)" if s.list else s.atom}`')
    return s.atom


def arity(s, n, form):
    if len(s.kids) != n + 1:
        raise Problem(s.at, f'`{form}` takes {n} {"part" if n == 1 else "parts"}, not {len(s.kids) - 1}')


def parameter(s):
    if not s.list or len(s.kids) != 2:
        raise Problem(s.at, 'a parameter is (NAME TYPE)')
    return (binder(s.kids[0]), type_of(s.kids[1]))


def digits(text):
    return text != '' and all(unicodedata.category(c) == 'Nd' and c.isascii() for c in text)


def check(s, env):
    if not s.list:
        if s.atom in ('true', 'false'):
            return BOOL
        if digits(s.atom) or (len(s.atom) > 1 and s.atom[0] == '-' and digits(s.atom[1:])):
            return INT
        t = lookup(env, s.atom)
        if t is None:
            raise Problem(s.at, f'unknown name `{s.atom}`')
        return t
    head = s.kids[0]
    k = s.kids
    form = '' if head.list else head.atom
    if form in ('+', '-', '*', '<'):
        arity(s, 2, form)
        for p in k[1:]:
            expect(p, env, INT, f'an operand of `{form}`')
        return BOOL if form == '<' else INT
    if form in ('and', 'or'):
        arity(s, 2, form)
        for p in k[1:]:
            expect(p, env, BOOL, f'an operand of `{form}`')
        return BOOL
    if form == 'not':
        arity(s, 1, form)
        return expect(k[1], env, BOOL, 'the operand of `not`')
    if form == '=':
        arity(s, 2, form)
        a = check(k[1], env)
        if a[0] == 'fn':
            raise Problem(k[1].at, 'functions cannot be compared')
        expect(k[2], env, a, 'the right side of `=`')
        return BOOL
    if form == 'if':
        arity(s, 3, form)
        expect(k[1], env, BOOL, 'the condition')
        then = check(k[2], env)
        return expect(k[3], env, then, 'the else branch')
    if form == 'let':
        arity(s, 3, form)
        name = binder(k[1])
        bound = check(k[2], env)
        return check(k[3], env + [(name, bound)])
    if form == 'fn':
        arity(s, 2, form)
        param = parameter(k[1])
        return ('fn', param[1], check(k[2], env + [param]))
    if form == 'rec':
        arity(s, 4, form)
        me = binder(k[1])
        param = parameter(k[2])
        whole = ('fn', param[1], type_of(k[3]))
        expect(k[4], env + [(me, whole), param], whole[2], f'the body of `{me}`')
        return whole
    if form == 'pair':
        arity(s, 2, form)
        return ('pair', check(k[1], env), check(k[2], env))
    if form in ('fst', 'snd'):
        arity(s, 1, form)
        p = check(k[1], env)
        if p[0] != 'pair':
            raise Problem(k[1].at, f'`{form}` of {shown(p)}, not a pair')
        return p[1] if form == 'fst' else p[2]
    if not head.list and form in KEYWORDS:
        raise Problem(head.at, f'`{form}` is not a form')
    if len(k) != 2:
        raise Problem(s.at, f'a call takes one argument, not {len(k) - 1}')
    f = check(head, env)
    if f[0] != 'fn':
        raise Problem(head.at, f'calling {shown(f)}, not a function')
    expect(k[1], env, f[1], 'the argument')
    return f[2]


def run(text, argv):
    out = []
    limit = 64
    for arg in argv:
        parts = arg.split('=')
        try:
            n = int(parts[1]) if len(parts) > 1 else -1
        except ValueError:
            n = -1
        if parts[0] == 'depth' and 1 <= n <= 1000:
            limit = n
        else:
            out.append(f'ignored `{arg}`')
    for line in text.splitlines():
        if not line.strip() or line.startswith(';'):
            continue
        r = Reader(list(line), limit)
        try:
            tree = r.read()
            r.skip()
            if r.at < len(r.cs):
                raise Problem(r.at, 'more after the program')
            out.append(f'{line}\n  : {shown(check(tree, []))}')
        except Problem as bad:
            out.append(f'{line}\n  column {bad.at + 1}: {bad.message}')
    return '\n'.join(out) + '\n'


def main():
    got = run((HERE / 'stdin.txt').read_text(), ['depth=8'])
    path = HERE / 'expected.out'
    if '--write' in sys.argv:
        path.write_text(got)
    elif path.read_text() != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
