"""A character automaton counts suffixes for every possible open-run length."""
from functools import cache
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent


def arrangements(pattern, groups, rank):
    # The final dot closes a run ending on the boundary.
    pattern += '.'

    def advance(group, length, char):
        if char == '#':
            if group < len(groups) and length < groups[group]:
                return group, length + 1
        elif not length:
            return group, 0
        elif length == groups[group]:
            return group + 1, 0
        return None

    @cache
    def ways(i, group, length):
        if i == len(pattern):
            return int((group, length) == (len(groups), 0))
        choices = '.#' if pattern[i] == '?' else pattern[i]
        return sum(ways(i + 1, *state) for c in choices
                   if (state := advance(group, length, c)) is not None)

    total = ways(0, 0, 0)
    if not 1 <= rank <= total:
        return total, None
    result = []
    state = 0, 0
    for i, token in enumerate(pattern[:-1]):
        for c in '.#' if token == '?' else token:
            nxt = advance(*state, c)
            if nxt is None:
                continue
            n = ways(i + 1, *nxt)
            if rank <= n:
                result.append(c)
                state = nxt
                break
            rank -= n
    return total, ''.join(result)


def number(s, issue):
    if not re.fullmatch(r'[+-]?[0-9]+', s):
        raise ValueError(issue)
    return int(s)


def run(text, args):
    copies = int(args[-1].split('=')[1]) if args else 1
    out = []
    counts = []
    for line_no, line in enumerate(text.splitlines(), 1):
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        try:
            if len(w) != 4:
                raise ValueError('expected name, pattern, runs and rank')
            name, pattern, runs, rank = w
            for c in pattern:
                if c not in '.#?':
                    raise ValueError(f'invalid spring {c}')
            groups = []
            for token in [] if runs == '-' else runs.split(','):
                n = number(token, 'invalid run length')
                if n <= 0:
                    raise ValueError('run lengths must be positive')
                groups.append(n)
            rank = number(rank, 'invalid rank')
            if rank <= 0:
                raise ValueError('rank must be positive')
        except ValueError as exc:
            out.append(f'line {line_no}: {exc}')
            continue
        base, _ = arrangements(pattern, groups, 0)
        total, chosen = arrangements('?'.join([pattern] * copies), groups * copies, rank)
        counts.append(total)
        out.append(f'{name}: single {base}, unfolded {total}')
        out.append(f'  rank {rank} unavailable' if chosen is None else f'  rank {rank}: {chosen}')
    out.append(f'{len(counts)} records, {sum(counts)} unfolded arrangements')
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
