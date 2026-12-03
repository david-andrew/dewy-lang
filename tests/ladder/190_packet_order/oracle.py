"""Iterative packet recognition and all-pairs ranking, including arrival-order ties."""
from itertools import chain, zip_longest
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent


def packet(line, limit):
    # Each frame holds the children of an unfinished list. The state tells
    # whether ']' is legal and whether a value can start at this position.
    stack = []
    state = 'value'
    root = None
    tokens = re.finditer(r'[ \t]+|[+-]?[0-9]+|.', line)
    for pos, token in chain(((m.start(), m[0]) for m in tokens), [(len(line), '')]):
        if token and all(c in ' \t' for c in token):
            continue

        def fail(message, offset=0):
            raise ValueError(f'column {pos + offset + 1}: {message}')

        if state == 'done':
            if token:
                fail('trailing input')
            return root
        if token == ']' and state in ('first', 'delimiter'):
            value = stack.pop()
        elif state == 'delimiter':
            if token != ',':
                fail('expected comma or closing bracket')
            state = 'value'
            continue
        elif token == '[':
            if len(stack) >= limit:
                fail('nesting limit')
            stack.append([])
            state = 'first'
            continue
        elif re.fullmatch(r'[+-]?[0-9]+', token):
            value = int(token)
        else:
            fail('expected integer or list', int(token in ('+', '-')))
        if stack:
            stack[-1].append(value)
            state = 'delimiter'
        else:
            root = value
            state = 'done'


def compare(a, b):
    # Walk matched children with an explicit stack. The first missing
    # child decides a proper prefix after all its predecessors compare equal.
    frames = [iter([(a, b)])]
    while frames:
        for left, right in frames[-1]:
            if left is None or right is None:
                return -1 if left is None else 1
            if isinstance(left, int) and isinstance(right, int):
                if left != right:
                    return -1 if left < right else 1
                continue
            xs = [left] if isinstance(left, int) else left
            ys = [right] if isinstance(right, int) else right
            frames.append(zip_longest(xs, ys))
            break
        else:
            frames.pop()
    return 0


def run(text, args):
    limit = int(args[-1].split('=')[1]) if args else 32
    out, entries = [], []
    score = 0
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip() or line.strip().startswith('#'):
            continue
        try:
            p = packet(line, limit)
        except ValueError as exc:
            out.append(f'line {number}, {exc}')
            continue
        entries.append((f'line {number}', p))
        if len(entries) % 2 == 0:
            pair = len(entries) // 2
            order = compare(entries[-2][1], p)
            relation = {-1: '<', 0: '=', 1: '>'}[order]
            out.append(f'pair {pair}: {relation}')
            if order < 0:
                score += pair
    if len(entries) % 2:
        out.append('unpaired final packet')
    out.append(f'ordered pair index sum {score}')
    entries.extend([('divider 2', [[2]]), ('divider 6', [[6]])])
    ranks = {}
    for i, (label, p) in enumerate(entries):
        rank = 1
        for j, (_, other) in enumerate(entries):
            relation = compare(other, p)
            rank += relation < 0 or (relation == 0 and j < i)
        ranks[label] = rank
    for label, value in sorted(entries, key=lambda entry: ranks[entry[0]]):
        wire = json.dumps(value, separators=(',', ':'))
        out.append(f'  {ranks[label]}: {label} {wire}')
    out.append(f"decoder key {ranks['divider 2'] * ranks['divider 6']}")
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
