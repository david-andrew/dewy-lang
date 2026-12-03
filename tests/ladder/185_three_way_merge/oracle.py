"""Shortest paths through the edit graph, then components of intersecting edits."""
import heapq
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent


def hunks(base, branch, side):
    # Minimize insertion/deletion count, then lexicographic operation order
    # (match, delete, insert). The first path to a vertex wins both ties.
    queue = [(0, '', 0, 0)]
    visited = set()
    while queue:
        cost, ops, i, j = heapq.heappop(queue)
        if (i, j) in visited:
            continue
        visited.add((i, j))
        if (i, j) == (len(base), len(branch)):
            break
        if i < len(base) and j < len(branch) and base[i] == branch[j]:
            heapq.heappush(queue, (cost, ops + '0', i + 1, j + 1))
        if i < len(base):
            heapq.heappush(queue, (cost + 1, ops + '1', i + 1, j))
        if j < len(branch):
            heapq.heappush(queue, (cost + 1, ops + '2', i, j + 1))

    i = j = 0
    for run in re.findall('0+|[12]+', ops):
        if run.startswith('0'):
            i += len(run)
            j += len(run)
        else:
            stop = i + run.count('1')
            end = j + run.count('2')
            yield i, stop, tuple(branch[j:end]), side
            i, j = stop, end


def intersects(a, b):
    x, y = a[:2]
    u, v = b[:2]
    return (x == y == u == v or max(x, u) < min(y, v)
            or x < u == v < y or u < x == y < v)


def merge(base, left, right):
    todo = set(hunks(base, left, 0)) | set(hunks(base, right, 1))
    components = []
    while todo:
        group = [todo.pop()]
        for edit in group:
            neighbors = {other for other in todo if intersects(edit, other)}
            todo -= neighbors
            group.extend(neighbors)
        components.append((min(e[0] for e in group), max(e[1] for e in group), group))

    # Splice each component backwards so positions always address the base.
    out, conflicts = base.copy(), 0
    for lo, hi, group in sorted(components, reverse=True):
        original = base[lo:hi]
        variants = [original.copy(), original.copy()]
        for a, b, new, side in sorted(group, reverse=True):
            variants[side][a-lo:b-lo] = new
        lft, rgt = variants
        if lft == rgt or rgt == original:
            new = lft
        elif lft == original:
            new = rgt
        else:
            conflicts += 1
            new = ['<<<<<<< left', *lft, '||||||| base', *original, '=======', *rgt, '>>>>>>> right']
        out[lo:hi] = new
    return out, conflicts


def run(text, args):
    out, limit = [], 96
    for arg in args:
        if (m := re.fullmatch(r'limit=([+-]?[0-9]+)', arg)) and 1 <= int(m[1]) <= 256:
            limit = int(m[1])
        else:
            out.append(f'ignored `{arg}`')
    docs = {k: [] for k in 'BLR'}
    for n, line in enumerate(text.splitlines(), 1):
        if not line or line.startswith('#'):
            continue
        if line[:2] in ('B|', 'L|', 'R|'):
            docs[line[0]].append(line[2:])
            continue
        w = line.split()
        if len(w) != 2 or w[0] != 'merge':
            out.append(f'line {n}: expected revision line or merge NAME')
            continue
        if max(map(len, docs.values())) > limit:
            out.append(f'{w[1]}: revision exceeds {limit} lines')
        else:
            result, count = merge(docs['B'], docs['L'], docs['R'])
            out.append(f'{w[1]}: {len(result)} lines, {count} conflicts')
            out.extend('|' + line for line in result)
        docs = {k: [] for k in 'BLR'}
    if any(docs.values()):
        out.append('unmerged revisions')
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
