"""Join north/west neighbors, then count straight runs of oriented fence edges."""
from collections import defaultdict
import json
from pathlib import Path
import sys

HERE = Path(__file__).parent


def plots(text):
    parent = {}
    crops = {}
    rows = text.split('/')

    def root(p):
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    for y, row in enumerate(rows):
        if not row or len(row) != len(rows[0]):
            why = 'unequal widths' if row else 'empty row'
            raise ValueError(f'row {y + 1}: {why}')
        for x, crop in enumerate(row):
            if crop == '.':
                continue
            if not 'A' <= crop <= 'Z':
                raise ValueError(f'row {y + 1}: expected a crop or path at column {x + 1}')
            p = x, y
            crops[p] = crop
            parent[p] = p
            for neighbor in [(x - 1, y), (x, y - 1)]:
                if crops.get(neighbor) == crop:
                    parent[root(neighbor)] = root(p)

    regions = defaultdict(list)
    for p in crops:
        regions[root(p)].append(p)
    for cells in regions.values():
        x0, y0 = cells[0]
        crop = crops[x0, y0]
        rails = defaultdict(set)
        for x, y in cells:
            for dx, dy in [(0, -1), (0, 1), (-1, 0), (1, 0)]:
                if crops.get((x + dx, y + dy)) != crop:
                    line, along = (x, y) if dx else (y, x)
                    rails[dx, dy, line].add(along)
        perimeter = sum(map(len, rails.values()))
        sides = sum(n - 1 not in rail for rail in rails.values() for n in rail)
        yield crop, x0, y0, len(cells), perimeter, sides


def run(text, args):
    rates = {'unit': 1, 'panel': 1}
    rates.update((key, int(value)) for key, value in (arg.split('=') for arg in args))
    out = []
    for n, line in enumerate(text.splitlines(), 1):
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        if len(w) != 2:
            out.append(f'line {n}: expected name and map')
            continue
        name, grid = w
        try:
            regions = list(plots(grid))
        except ValueError as exc:
            out.append(f'{name}: {exc}')
            continue
        out.append(f'{name}:')
        bills = defaultdict(list)
        for crop, x, y, area, perimeter, sides in regions:
            out.append(f'  {crop} at {x},{y}: area {area}, perimeter {perimeter}, sides {sides}')
            bills[crop].append((area, area * perimeter * rates['unit'], area * sides * rates['panel']))
        all_plots = [entry for entries in bills.values() for entry in entries]
        for label, entries in [*sorted(bills.items()), ('total', all_plots)]:
            area, fence, panels = (sum(item[i] for item in entries) for i in range(3))
            out.append(f'  {label}: {len(entries)} plots, {area} cells, fence {fence}, panels {panels}')
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
