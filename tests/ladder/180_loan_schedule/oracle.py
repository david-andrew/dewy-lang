"""Quote by working backwards from a zero balance, then post the cash ledger."""
import calendar
from collections import Counter
from datetime import date
from fractions import Fraction
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent


def decimal(text, places, problem):
    if not re.fullmatch(rf'[0-9]+(?:\.[0-9]{{1,{places}}})?', text):
        raise ValueError(problem)
    return Fraction(text)


def integer(text, problem):
    if not re.fullmatch('[0-9]+', text):
        raise ValueError(problem)
    return int(text)


def money(cents):
    return f'{"-" if cents < 0 else ""}{abs(cents) // 100}.{abs(cents) % 100:02}'


def statement(words, basis):
    if len(words) < 5:
        raise ValueError('expected name, start, principal, APR and months')
    name, start, principal, rate, term, *offers = words
    try:
        if not re.fullmatch(r'[0-9]{4}-[0-9]{2}-[0-9]{2}', start):
            raise ValueError
        anchor = date.fromisoformat(start)
    except ValueError:
        raise ValueError('invalid start date') from None
    if not 1900 <= anchor.year <= 2099:
        raise ValueError('invalid start date')
    principal = int(100 * decimal(principal, 2, 'invalid principal'))
    if principal == 0:
        raise ValueError('principal must be positive')
    rate = decimal(rate, 4, 'invalid APR')
    if rate > 100:
        raise ValueError('APR exceeds 100 percent')
    term = integer(term, 'invalid term')
    if not 1 <= term <= 360:
        raise ValueError('term outside 1..360 months')
    extras = Counter()
    for offer in offers:
        pair = offer.split('=')
        if len(pair) != 2:
            raise ValueError('expected month=extra')
        month = integer(pair[0], 'invalid extra month')
        if not 1 <= month <= term:
            raise ValueError('extra month outside term')
        extras[month] += int(100 * decimal(pair[1], 2, 'invalid extra amount'))

    dates = [anchor]
    for offset in range(1, term + 1):
        year, month0 = divmod(anchor.year * 12 + anchor.month - 1 + offset, 12)
        day = min(anchor.day, calendar.monthrange(year, month0 + 1)[1])
        dates.append(date(year, month0 + 1, day))
    days = [(b - a).days for a, b in zip(dates, dates[1:])]
    factors = [1 + rate * elapsed / (100 * basis) for elapsed in days]

    def capacity(payment):
        # If the next payment plus remaining capacity is C, an opening balance
        # B is affordable iff B * growth < C + 1/2. Solve in integer cents.
        balance = 0
        for growth in reversed(factors):
            bound = (2 * (balance + payment) + 1) * growth.denominator
            balance = (bound - 1) // (2 * growth.numerator)
        return balance

    payment = 0
    bit = 1
    while capacity(bit) < principal:
        bit *= 2
    while bit:
        if capacity(payment + bit) < principal:
            payment += bit
        bit //= 2
    payment += 1

    unit = 'month' if term == 1 else 'months'
    lines = [f'{name}: {money(principal)} over {term} {unit}, payment {money(payment)}',
             'due days regular extra interest principal outstanding']
    balance, total, extra_total = principal, 0, 0
    for month, (due, elapsed, growth) in enumerate(zip(dates[1:], days, factors), 1):
        debt = int(balance * growth + Fraction(1, 2))
        interest = debt - balance
        regular = min(debt, payment)
        extra = min(debt - regular, extras[month])
        new_balance = debt - regular - extra
        lines.append(f'{due} {elapsed} {money(regular)} {money(extra)} {money(interest)} '
                     f'{money(balance - new_balance)} {money(new_balance)}')
        total += regular + extra
        extra_total += extra
        balance = new_balance
        if not balance:
            break
    assert balance == 0
    lines.append(f'total {money(total)}, interest {money(total - principal)}, '
                 f'extra {money(extra_total)}, {term - month} months early')
    return lines


def run(text, args):
    basis, lines = 365, []
    for arg in args:
        if arg in ('basis=360', 'basis=365'):
            basis = int(arg.split('=')[1])
        else:
            lines.append(f'ignored `{arg}`')
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        try:
            lines.extend(statement(line.split(), basis))
        except ValueError as exc:
            lines.append(f'line {i}: {exc}')
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
