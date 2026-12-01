"""Independent expense report; run with --write to refresh expected.out."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from fractions import Fraction
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent
WEEKDAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']


class Reject(Exception):
    pass


def fields(line):
    out, field, quoted, was_quoted, i = [], '', False, False, 0
    while i < len(line):
        c = line[i]
        i += 1
        if quoted:
            if c != '"':
                field += c
            elif i < len(line) and line[i] == '"':
                field += '"'
                i += 1
            else:
                quoted = False
        elif c == ',':
            out.append(field)
            field, was_quoted = '', False
        elif c == '"':
            if field or was_quoted:
                raise Reject('a quote inside an unquoted field')
            quoted = was_quoted = True
        elif was_quoted:
            raise Reject('text after a closing quote')
        else:
            field += c
    if quoted:
        raise Reject('unterminated quote')
    out.append(field)
    return out


def amount(text):
    if not re.fullmatch(r'-?[0-9]+(\.[0-9]*)?', text) or text.endswith('.'):
        raise Reject(f'amount `{text}` is not a number')
    if '.' in text and len(text.split('.')[1]) > 2:
        raise Reject(f'amount `{text}` has more than two decimals')
    return Fraction(Decimal(text))


def half_up(q, places):
    scaled = abs(q) * 10 ** places
    whole = (2 * scaled.numerator + scaled.denominator) // (2 * scaled.denominator)
    return Fraction(-whole if q < 0 else whole, 10 ** places)


def cents(q):
    return half_up(q, 2)


def fixed(q, places):
    r = half_up(q, places) * 10 ** places
    digits = str(abs(r.numerator)).rjust(places + 1, '0')
    return f'{"-" if r < 0 else ""}{digits[:-places]}.{digits[-places:]}'


def run(stdin, argv):
    out = []
    budget = Fraction(2000)
    rates = {'USD': Fraction(1)}
    for arg in argv:
        name, _, value = arg.partition('=')
        try:
            v = Fraction(Decimal(value))
        except Exception:
            v = Fraction(-1)
        if name == 'budget' and v >= 0:
            budget = v
        elif name in ('eur', 'gbp') and v > 0:
            rates[name.upper()] = v
        else:
            out.append(f'ignored `{arg}`')
    rows, rejected = [], 0
    lines = stdin.split('\n')
    if stdin.endswith('\n'):
        lines.pop()
    for n, line in enumerate(lines, 1):
        if n == 1 or not line.strip():
            continue
        try:
            f = fields(line)
            if len(f) != 5:
                raise Reject(f'{len(f)} fields, expected 5')
            if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', f[0]):
                raise Reject(f'`{f[0]}` is not a calendar date')
            try:
                day = date.fromisoformat(f[0])
            except ValueError:
                raise Reject(f'`{f[0]}` is not a calendar date')
            value = amount(f[3])
            if f[4] not in rates:
                raise Reject(f'no rate for `{f[4]}`')
        except Reject as e:
            out.append(f'rejected line {n}: {e}')
            rejected += 1
            continue
        category = f[1].strip().lower() or 'other'
        shown = '' if f[4] == 'USD' else f' ({fixed(value, 2)} {f[4]})'
        rows.append(dict(day=day, category=category, description=f[2], usd=cents(value * rates[f[4]]), shown=shown))
    if not rows:
        out.append('no rows')
        return '\n'.join(out) + '\n'
    first = min(r['day'] for r in rows)
    last = max(r['day'] for r in rows)
    days = max((last - first).days + 1, 1)
    total = sum((r['usd'] for r in rows), Fraction(0))
    out.append(f'{len(rows)} rows, {rejected} rejected, {first} to {last} ({days} days), {fixed(total, 2)} USD')
    out.append('month     spent    budget      left')
    months = defaultdict(Fraction)
    for r in rows:
        months[r['day'].strftime('%Y-%m')] += r['usd']
    for m in sorted(months):
        left = budget - months[m]
        over = '  over' if left < 0 else ''
        out.append(f'{m} {fixed(months[m], 2):>9} {fixed(budget, 2):>9} {fixed(left, 2):>9}{over}')
    out.append('by category')
    categories = defaultdict(Fraction)
    for r in rows:
        categories[r['category']] += r['usd']
    for c in sorted(categories, key=lambda c: (-categories[c], c)):
        share = '-' if total == 0 else f'{fixed(categories[c] * 100 / total, 1)}%'
        out.append(f'  {c.ljust(12)}{fixed(categories[c], 2):>9} {share:>6}')
    out.append('by weekday')
    for k in range(7):
        those = [r for r in rows if r['day'].weekday() == k]
        if those:
            out.append(f'  {WEEKDAYS[k]} {len(those)} rows {fixed(sum((r["usd"] for r in those), Fraction(0)), 2):>9}')
    biggest = max(rows, key=lambda r: r['usd'])
    out.append(f'largest: {biggest["day"]} {biggest["category"]} "{biggest["description"]}" {fixed(biggest["usd"], 2)} USD{biggest["shown"]}')
    refunds = [r for r in rows if r['usd'] < 0]
    if refunds:
        out.append(f'refunds: {len(refunds)}, {fixed(-sum((r["usd"] for r in refunds), Fraction(0)), 2)} USD back')
    out.append(f'per day: {fixed(cents(total / days), 2)} USD over {days} days')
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
