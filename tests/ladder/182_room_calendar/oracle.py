"""Scan all reservations; group consecutive free minutes on the clock."""
import json
import re
import sys
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).parent


def minute(text):
    if re.fullmatch('[0-9]{2}:[0-9]{2}', text):
        h, m = map(int, text.split(':'))
        if (h < 24 and m < 60) or (h, m) == (24, 0):
            return 60 * h + m
    raise ValueError(f'invalid time {text}')


def clock(t):
    return f'{t // 60:02}:{t % 60:02}'


def span(lo, hi):
    return f'{clock(lo)}-{clock(hi)}'


def command(words, bookings, minimum):
    cmd, *args = words
    if cmd == 'cancel':
        if len(args) != 1:
            raise ValueError('expected cancel NAME')
        name, = args
        if name not in bookings:
            raise ValueError(f'unknown booking {name}')
        del bookings[name]
        return f'cancelled {name}'
    if cmd == 'book':
        if len(args) != 3:
            raise ValueError('expected book NAME START END')
        name, *args = args
        if name in bookings:
            raise ValueError(f'duplicate booking {name}')
    elif cmd in ('free', 'overlap'):
        if len(args) != 2:
            raise ValueError('expected query START END')
    else:
        raise ValueError(f'unknown command {cmd}')
    lo, hi = map(minute, args)
    if hi <= lo:
        raise ValueError('end must follow start')
    if cmd == 'book':
        bookings[name] = lo, hi
        return f'booked {name} {span(lo, hi)}'
    if cmd == 'overlap':
        ordered = sorted((a, name) for name, (a, b) in bookings.items() if a < hi and lo < b)
        labels = [name for _, name in ordered]
    else:
        def occupied(t):
            return any(a <= t < b for a, b in bookings.values())
        labels = []
        for busy, group in groupby(range(lo, hi), occupied):
            if not busy:
                ticks = list(group)
                if len(ticks) >= minimum:
                    labels.append(span(ticks[0], ticks[-1] + 1))
    return f'{cmd} {span(lo, hi)}: {", ".join(labels) or "(none)"}'


def run(text, args):
    minimum, bookings, lines = 1, {}, []
    for arg in args:
        if (m := re.fullmatch(r'minimum=([+-]?[0-9]+)', arg)) and 1 <= int(m[1]) <= 1440:
            minimum = int(m[1])
        else:
            lines.append(f'ignored `{arg}`')
    for n, line in enumerate(text.splitlines(), 1):
        words = line.split()
        if words and not words[0].startswith('#'):
            try:
                lines.append(command(words, bookings, minimum))
            except ValueError as exc:
                lines.append(f'line {n}: {exc}')
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
