"""Find a completion consistent with the parity equations in each byte column."""
import functools
import json
import operator
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent


@functools.cache
def times(a, b):
    # Form the entire carryless product; long-divide by the modulus.
    poly = functools.reduce(operator.xor, (a << i for i in range(b.bit_length()) if b & (1 << i)), 0)
    while poly.bit_length() > 8:
        poly ^= 0x11d << (poly.bit_length() - 9)
    return poly


def solve(column, count):
    known = dict(enumerate(column[:count]))
    holes = [i for i, v in known.items() if v is None]
    p, q = column[count:]
    # Disk i has coefficient x^i modulo the field polynomial.
    weights = [times(1, 1 << i) for i in range(count)]
    fixed_p = functools.reduce(operator.xor, (v for v in known.values() if v is not None), 0)
    fixed_q = functools.reduce(operator.xor, (times(weights[i], v) for i, v in known.items() if v is not None), 0)
    for guess in range(256 if holes else 1):
        pc, qc = fixed_p, fixed_q
        if holes:
            known[holes[0]] = guess
            pc ^= guess
            qc ^= times(weights[holes[0]], guess)
        if len(holes) == 2:
            other = p ^ pc
            known[holes[1]] = other
            pc ^= other
            qc ^= times(weights[holes[1]], other)
        if (p is None or pc == p) and (q is None or qc == q):
            return [*known.values(), pc, qc]
    return None


def stripe(tokens, count, writing):
    expected = count + (0 if writing else 2)
    if len(tokens) != expected:
        raise ValueError(f'expected {expected} shards')
    chunks = []
    width = None
    for i, token in enumerate(tokens):
        if token == '-':
            if writing:
                raise ValueError('cannot encode a missing shard')
            chunks.append(None)
        else:
            if not re.fullmatch(r'(?:[0-9a-fA-F]{2})+', token):
                raise ValueError(f'invalid hex in shard {i}')
            block = bytes.fromhex(token)
            if width is not None and len(block) != width:
                raise ValueError(f'width mismatch in shard {i}')
            width = len(block)
            chunks.append(block)
    if writing:
        chunks.extend([None, None])
    if chunks.count(None) > 2:
        raise ValueError(f'{chunks.count(None)} erasures exceed redundancy')
    rows = [bytearray() for _ in chunks]
    for j in range(width):
        solution = solve([None if s is None else s[j] for s in chunks], count)
        if solution is None:
            raise ValueError(f'inconsistent column {j}')
        for row, v in zip(rows, solution):
            row.append(v)
    words = [row.hex() for row in rows]
    return ' '.join(words[:-2] + ['|'] + words[-2:])


def run(text, args):
    count, out = 4, []
    for arg in args:
        if (m := re.fullmatch(r'data=([+-]?[0-9]+)', arg)) and 2 <= int(m[1]) <= 16:
            count = int(m[1])
        else:
            out.append(f'ignored `{arg}`')
    for line in text.splitlines():
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        if len(w) < 2:
            out.append('expected operation and stripe name')
        elif w[0] not in ('encode', 'recover'):
            out.append(f'unknown operation {w[0]}')
        else:
            try:
                result = stripe(w[2:], count, w[0] == 'encode')
            except ValueError as exc:
                result = str(exc)
            out.append(f'{w[1]}: {result}')
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
