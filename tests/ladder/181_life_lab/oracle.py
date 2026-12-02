"""Step a dense rectangle every generation, including after a detected repeat."""
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent


def counts(part):
    result = set()
    for char in part:
        if char not in '012345678':
            raise ValueError('neighbor counts must be 0..8')
        if int(char) in result:
            raise ValueError(f'repeated neighbor count {char}')
        result.add(int(char))
    return result


def experiment(words, limit):
    if len(words) != 4:
        return ['expected name, steps, rule and seed']
    name, steps, rule, pattern = words
    if not re.fullmatch(r'[+-]?[0-9]+', steps) or not 0 <= int(steps) <= limit:
        raise ValueError(f'steps outside 0..{limit}')
    steps = int(steps)
    m = re.fullmatch('B([^/]*)/S([^/]*)', rule)
    if not m:
        raise ValueError('expected a B/S rule')
    birth, stay = counts(m[1]), counts(m[2])
    if 0 in birth:
        raise ValueError('B0 needs an infinite background')
    rows = pattern.split('/')
    for i, row in enumerate(rows):
        if not row or len(row) != len(rows[0]):
            raise ValueError(f'ragged or empty row {i + 1}')
        for j, cell in enumerate(row):
            if cell not in '.O':
                raise ValueError(f'bad cell {cell} at {j},{i}')

    x, y = 0, 0
    seen, repeat = {}, '  no repeat'
    for gen in range(steps + 1):
        # Crop the dense array, retaining its absolute coordinate frame.
        while rows and 'O' not in rows[0]:
            rows.pop(0)
            y += 1
        while rows and 'O' not in rows[-1]:
            rows.pop()
        if rows:
            left = min(r.index('O') for r in rows if 'O' in r)
            end = max(r.rfind('O') + 1 for r in rows)
            rows = [r[left:end] for r in rows]
            x += left
        else:
            x = y = 0
        shape = tuple(rows)
        if shape in seen and repeat == '  no repeat':
            old, ox, oy = seen[shape]
            repeat = f'  repeat from {old}, period {gen - old}, drift {x - ox},{y - oy}'
        seen[shape] = (gen, x, y)
        if gen == steps or not rows:
            continue
        # Pad two cells on all sides, then convolve every possible new cell.
        border = '.' * (len(rows[0]) + 4)
        padded = [border, border, *('..' + r + '..' for r in rows), border, border]
        new = []
        for i in range(1, len(padded) - 1):
            cells = []
            for j in range(1, len(border) - 1):
                live = padded[i][j] == 'O'
                n = sum(r[j-1:j+2].count('O') for r in padded[i-1:i+2]) - live
                cells.append('O' if n in (stay if live else birth) else '.')
            new.append(''.join(cells))
        rows = new
        x -= 1
        y -= 1
    lines = [f'{name}: generation {steps}, population {sum(r.count("O") for r in rows)}', repeat]
    if rows:
        lines.append(f'  bounds {x},{y}..{x + len(rows[0]) - 1},{y + len(rows) - 1}')
        lines.extend('  ' + r for r in rows)
    else:
        lines.append('  empty')
    return lines


def run(text, args):
    limit, lines = 128, []
    for arg in args:
        if (m := re.fullmatch(r'limit=([+-]?[0-9]+)', arg)) and 0 <= int(m[1]) <= 1024:
            limit = int(m[1])
        else:
            lines.append(f'ignored `{arg}`')
    for line in text.splitlines():
        if line.strip() and not line.lstrip().startswith('#'):
            words = line.split()
            try:
                lines.extend(experiment(words, limit))
            except ValueError as exc:
                lines.append(f'{words[0]}: {exc}')
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
