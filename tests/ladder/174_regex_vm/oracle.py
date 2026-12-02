"""Python's re over the same requests, with a validator for pattern mistakes; run with --write to refresh expected.out."""
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent
QUANT = '*+?'


class Mistake(Exception):
    def __init__(self, at, message):
        super().__init__(message)
        self.at = at
        self.message = message


def count_at(p, i):
    """A `{m}`, `{m,}` or `{m,n}` at i: (low, high or None, end) or None."""
    m = re.compile(r'\{(\d{1,4})(,(\d{1,4})?)?\}').match(p, i)
    if not m:
        return None
    low = int(m.group(1))
    high = low if m.group(2) is None else (int(m.group(3)) if m.group(3) else None)
    return low, high, m.end()


def validate(p, max_count):
    """Raises Mistake for the first thing in p the engine does not read."""
    pos = 0
    groups = 0

    def peek():
        return p[pos] if pos < len(p) else ''

    def alternation():
        nonlocal pos
        sequence()
        while peek() == '|':
            pos += 1
            sequence()

    def sequence():
        while pos < len(p) and peek() not in '|)':
            anchor = atom()
            quantifier(anchor)

    def atom():
        nonlocal pos, groups
        at = pos
        c = peek()
        pos += 1
        if c in QUANT:
            raise Mistake(at, 'nothing to repeat')
        if c in '^$':
            return True
        if c == '[':
            klass(at)
        elif c == '\\':
            if pos >= len(p):
                raise Mistake(at, 'trailing backslash')
            e = p[pos]
            pos += 1
            if e not in 'dwst' and e.isalnum():
                raise Mistake(at, f'bad escape \\{e}')
        elif c == '(':
            if groups >= 99:
                raise Mistake(at, 'more than 99 groups')
            groups += 1
            alternation()
            if peek() != ')':
                raise Mistake(pos, f'missing ) for the ( at {at + 1}')
            pos += 1
        return False

    def klass(at):
        nonlocal pos
        if peek() == '^':
            pos += 1
        first = True
        while True:
            if pos >= len(p):
                raise Mistake(at, 'unterminated [')
            c = p[pos]
            pos += 1
            if c == ']' and not first:
                return
            first = False
            lo = c
            if c == '\\':
                if pos >= len(p):
                    raise Mistake(at, 'unterminated [')
                e = p[pos]
                pos += 1
                if e in 'dws':
                    continue
                lo = '\t' if e == 't' else e
            after = p[pos + 1] if pos + 1 < len(p) else ']'
            if peek() == '-' and after != ']':
                if after < lo:
                    raise Mistake(pos - 1, f'bad range {lo}-{after}')
                pos += 2

    def quantifier(anchor):
        nonlocal pos
        at = pos
        c = peek()
        if c in QUANT and c:
            low, high = {'*': (0, None), '+': (1, None), '?': (0, 1)}[c]
            pos += 1
        else:
            braces = count_at(p, pos)
            if not braces:
                return
            low, high, pos = braces
        if anchor:
            raise Mistake(at, 'nothing to repeat')
        if peek() == '?':
            pos += 1
        if high is not None and high < low:
            raise Mistake(at, f'bad count {{{low},{high}}}')
        if (high if high is not None else low) > max_count:
            raise Mistake(at, f'count {high if high is not None else low} is over {max_count}')
        if (peek() and peek() in QUANT) or count_at(p, pos):
            raise Mistake(pos, 'multiple repeat')

    alternation()
    if pos < len(p):
        raise Mistake(pos, 'unmatched )')


def quoted(text):
    return '"' + text.replace('\\', '\\\\').replace('"', '\\"').replace('\t', '\\t') + '"'


def group_text(m, g):
    s = m.group(g)
    return '-' if s is None else quoted(s)


def run(text, argv):
    max_count = 100
    out = []
    for arg in argv:
        parts = arg.split('=')
        n = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else -1
        if parts[0] == 'max_count' and 1 <= n <= 1000:
            max_count = n
        else:
            out.append(f'ignored `{arg}`')
    for n, line in enumerate(text.split('\n'), 1):
        if not line or line.startswith('#'):
            continue
        fields = line.split('\t')
        if len(fields) != 3:
            out.append(f'line {n}: expected VERB, PATTERN and TEXT separated by tabs')
            continue
        verb, pattern, subject = fields
        try:
            validate(pattern, max_count)
        except Mistake as m:
            out.append(f'line {n}: /{pattern}/ at {m.at + 1}: {m.message}')
            continue
        rx = re.compile(pattern, re.ASCII)
        if verb == 'search':
            m = rx.search(subject)
            if not m:
                out.append(f'/{pattern}/ in {quoted(subject)}: no match')
                continue
            groups = [f'{g}={group_text(m, g)}' for g in range(1, rx.groups + 1)]
            shown = ', groups ' + ' '.join(groups) if groups else ''
            out.append(f'/{pattern}/ in {quoted(subject)}: {quoted(m.group(0))} at {m.start()}..{m.end()}{shown}')
        elif verb == 'all':
            found = [f'{quoted(m.group(0))}@{m.start()}' for m in rx.finditer(subject)]
            word = 'match' if len(found) == 1 else 'matches'
            out.append(f'/{pattern}/ all in {quoted(subject)}: {len(found)} {word} {" ".join(found)}')
        elif verb == 'full':
            out.append(f'/{pattern}/ full {quoted(subject)}: {"yes" if rx.fullmatch(subject) else "no"}')
        else:
            out.append(f'line {n}: unknown request `{verb}`')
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
