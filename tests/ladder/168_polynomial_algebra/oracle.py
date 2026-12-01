"""Independent sparse rational polynomial algebra; run with --write to refresh expected.out."""
from fractions import Fraction as F
from pathlib import Path
import json
import math
import re
import sys

HERE = Path(__file__).parent
MAX_POWER = 100000
MAX_DEGREE = 1000000


class Fail(Exception):
    pass


def num(q):
    return str(q.numerator) if q.denominator == 1 else f'{q.numerator}/{q.denominator}'


def normal(d):
    return {k: v for k, v in d.items() if v != 0}


def show(p):
    if not p:
        return '0'
    out = ''
    for d in sorted(p, reverse=True):
        c = p[d]
        sign = ('-' if not out else ' - ') if c < 0 else ('' if not out else ' + ')
        x = '' if d == 0 else 'x' if d == 1 else f'x^{d}'
        k = '' if abs(c) == 1 and d > 0 else num(abs(c))
        out += f'{sign}{k}{x}'
    return out


def add(a, b, sign=1):
    s = dict(a)
    for d, c in b.items():
        s[d] = s.get(d, 0) + sign * c
    return normal(s)


def mul(a, b):
    s = {}
    for i, x in a.items():
        for j, y in b.items():
            s[i + j] = s.get(i + j, 0) + x * y
    return normal(s)


def degree(p):
    return max(p) if p else -1


def divide(a, b):
    if not b:
        return None
    ld = degree(b)
    lc = b[ld]
    q, r = {}, dict(a)
    while r and degree(r) >= ld:
        step = {degree(r) - ld: r[degree(r)] / lc}
        q = add(q, step)
        r = add(r, mul(step, b), -1)
    return q, r


def monic(p):
    if not p:
        return p
    lc = p[degree(p)]
    return {d: c / lc for d, c in p.items()}


def gcd(a, b):
    x, y = a, b
    while y:
        x, y = y, divide(x, y)[1]
    return monic(x)


def derive(p):
    return normal({d - 1: c * d for d, c in p.items() if d > 0})


def at(p, v):
    return sum((c * v ** d for d, c in p.items()), F(0))


def divisors(n):
    m = abs(n)
    if m > 1000000:
        return None
    return [d for d in range(1, m + 1) if m % d == 0]


def roots(p):
    if not p:
        return 'every number is a root of 0'
    out = []
    low = min(p)
    if low > 0:
        out.append((F(0), low))
        p = {d - low: c for d, c in p.items()}
    scale = 1
    for c in p.values():
        scale = scale * c.denominator // math.gcd(scale, c.denominator)
    lead = (p[degree(p)] * scale).numerator
    last = (p[min(p)] * scale).numerator
    tops, bottoms = divisors(last), divisors(lead)
    if tops is None or bottoms is None:
        return 'coefficients too large to search'
    found = sorted({F(s * a, b) for a in tops for b in bottoms for s in (1, -1) if at(p, F(s * a, b)) == 0})
    for c in found:
        k = 0
        while True:
            q, r = divide(p, {1: F(1), 0: -c})
            if r:
                break
            p, k = q, k + 1
        if k:
            out.append((c, k))
    return sorted(out)


def fit(xs, ys):
    total = {}
    for i, (xi, yi) in enumerate(zip(xs, ys)):
        basis = {0: yi} if yi else {}
        for j, xj in enumerate(xs):
            if j == i:
                continue
            gap = xi - xj
            if gap == 0:
                return f'two points share x = {num(xi)}'
            basis = mul(basis, {1: 1 / gap, 0: -xj / gap})
        total = add(total, basis)
    return total


def rational(text):
    m = re.fullmatch(r'([+-]?)(\d+)(?:\.(\d+))?(?:/(\d+))?', text)
    if not m or (m.group(3) and m.group(4)):
        return None
    if m.group(4):
        if int(m.group(4)) == 0:
            return None
        v = F(int(m.group(2)), int(m.group(4)))
    else:
        v = F(m.group(2) + ('.' + m.group(3) if m.group(3) else ''))
    return -v if m.group(1) == '-' else v


def tokens(text):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        if c.isascii() and c.isdigit():
            j = i
            while j < len(text) and (text[j].isascii() and text[j].isdigit() or text[j] in './'):
                j += 1
            out.append(('num', text[i:j]))
            i = j
        elif 'a' <= c <= 'z' or c == '_':
            j = i
            while j < len(text) and ('a' <= text[j] <= 'z' or text[j] == '_' or text[j].isascii() and text[j].isdigit()):
                j += 1
            out.append(('name', text[i:j]))
            i = j
        elif c in '+-*^()':
            out.append((c, c))
            i += 1
        elif c == ' ':
            i += 1
        else:
            raise Fail(f'unexpected `{c}`')
    return out


class Parser:
    def __init__(self, ts, names, limit):
        self.ts, self.at, self.names, self.limit = ts, 0, names, limit

    def peek(self):
        return self.ts[self.at] if self.at < len(self.ts) else ('end', '')

    def expr(self):
        total = self.product()
        while self.peek()[0] in '+-' and self.peek()[0] != 'end':
            op = self.peek()[0]
            self.at += 1
            total = add(total, self.product(), 1 if op == '+' else -1)
        return total

    def product(self):
        total = self.factor()
        while True:
            k = self.peek()[0]
            if k == '*':
                self.at += 1
            elif k not in ('num', 'name', '('):
                break
            total = mul(total, self.factor())
            if degree(total) > self.limit:
                raise Fail(f'degree above {self.limit}')
        return total

    def factor(self):
        if self.peek()[0] == '-':
            self.at += 1
            return mul({0: F(-1)}, self.factor())
        base = self.atom()
        if self.peek()[0] != '^':
            return base
        self.at += 1
        k, text = self.peek()
        n = int(text) if re.fullmatch(r'[+-]?\d+', text) else -1
        if k != 'num' or n < 0 or n > MAX_POWER:
            raise Fail(f'a power is a whole number up to {MAX_POWER}')
        self.at += 1
        if degree(base) * n > self.limit:
            raise Fail(f'degree above {self.limit}')
        out = {0: F(1)}
        for _ in range(n):
            out = mul(out, base)
        return out

    def atom(self):
        k, text = self.peek()
        self.at += 1
        if k == 'num':
            c = rational(text)
            if c is None:
                raise Fail(f'`{text}` is not a number')
            return {0: c} if c else {}
        if k == 'name':
            if text == 'x':
                return {1: F(1)}
            if text not in self.names:
                raise Fail(f'`{text}` is not defined')
            return self.names[text]
        if k == '(':
            inner = self.expr()
            if self.peek()[0] != ')':
                raise Fail('missing `)`')
            self.at += 1
            return inner
        raise Fail('unexpected end' if k == 'end' else f'unexpected `{text}`')


def parse(text, names, limit):
    ps = Parser(tokens(text), names, limit)
    p = ps.expr()
    if ps.at < len(ps.ts):
        raise Fail(f'unexpected `{ps.ts[ps.at][1]}`')
    return p


def run(text, argv):
    out = []
    limit = 4096
    for arg in argv:
        name, _, value = arg.partition('=')
        n = int(value) if re.fullmatch(r'\d+', value) else -1
        if name == 'max_degree' and 1 <= n <= 10000:
            limit = n
        else:
            out.append(f'ignored `{arg}`')
    names = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        verb, _, rest = line.partition(' ')
        rest = rest.strip()
        halves = [h.strip() for h in rest.split(';')]
        try:
            if verb == 'let':
                eq = rest.find('=')
                name = rest[:eq].strip() if eq > 0 else ''
                if not name or name == 'x' or any(not 'a' <= c <= 'z' for c in name):
                    out.append(f'line {lineno}: expected `let NAME = EXPR`')
                    continue
                p = parse(rest[eq + 1:], names, limit)
                names[name] = p
                out.append(f'{name} = {show(p)}')
            elif verb == 'show':
                p = parse(rest, names, limit)
                out.append(f'{rest} = {show(p)} (degree {degree(p)}, {len(p)} terms)')
            elif verb == 'diff':
                p = parse(rest, names, limit)
                out.append(f'd/dx {rest} = {show(derive(p))}')
            elif verb in ('div', 'gcd', 'at') and len(halves) == 2:
                a = parse(halves[0], names, limit)
                if verb == 'at':
                    v = rational(halves[1])
                    if v is None:
                        out.append(f'line {lineno}: `{halves[1]}` is not a number')
                    else:
                        out.append(f'{halves[0]} at {num(v)} = {num(at(a, v))}')
                    continue
                b = parse(halves[1], names, limit)
                if verb == 'gcd':
                    out.append(f'gcd({show(a)}; {show(b)}) = {show(gcd(a, b))}')
                    continue
                qr = divide(a, b)
                if qr is None:
                    out.append(f'line {lineno}: division by zero')
                else:
                    out.append(f'({show(a)}) / ({show(b)}) = {show(qr[0])} rem {show(qr[1])}')
            elif verb == 'roots':
                p = parse(rest, names, limit)
                found = roots(p)
                if isinstance(found, str):
                    out.append(f'line {lineno}: {found}')
                else:
                    shown = ', '.join(num(c) if k == 1 else f'{num(c)} (x{k})' for c, k in found)
                    out.append(f"roots of {show(p)}: {shown or 'none rational'}")
            elif verb == 'fit':
                words = rest.split()
                values = [rational(w) for w in words]
                if not words or len(words) % 2 or any(v is None for v in values):
                    out.append(f'line {lineno}: expected pairs of numbers')
                    continue
                p = fit(values[0::2], values[1::2])
                out.append(f'line {lineno}: {p}' if isinstance(p, str) else f'fit {len(words) // 2} points: {show(p)}')
            else:
                out.append(f'line {lineno}: `{line}` not understood')
        except Fail as e:
            out.append(f'line {lineno}: {e}')
    return '\n'.join(out) + '\n'


def main():
    argv = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    got = run((HERE / 'stdin.txt').read_text(encoding='utf-8'), argv)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(got, encoding='utf-8')
    elif target.read_text(encoding='utf-8') != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
