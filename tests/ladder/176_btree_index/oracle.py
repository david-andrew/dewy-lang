"""A CLRS B-tree in Python over the same commands; run with --write to refresh expected.out."""
from pathlib import Path
import sys

HERE = Path(__file__).parent
FILL_LIMIT = 10 ** 12


class Node:
    def __init__(self, entries=None, kids=None):
        self.entries = entries or []   # [key, value] pairs
        self.kids = kids or []


def position(n, k):
    for i, (key, _) in enumerate(n.entries):
        if key >= k:
            return i
    return len(n.entries)


def lookup(n, k):
    while True:
        i = position(n, k)
        if i < len(n.entries) and n.entries[i][0] == k:
            return n.entries[i][1]
        if not n.kids:
            return None
        n = n.kids[i]


def split_child(n, i, t):
    child = n.kids[i]
    middle = child.entries[t - 1]
    right = Node(child.entries[t:], child.kids[t:])
    n.kids[i] = Node(child.entries[:t - 1], child.kids[:t])
    n.entries.insert(i, middle)
    n.kids.insert(i + 1, right)


def insert_nonfull(n, k, v, t):
    i = position(n, k)
    if i < len(n.entries) and n.entries[i][0] == k:
        n.entries[i] = [k, v]
        return False
    if not n.kids:
        n.entries.insert(i, [k, v])
        return True
    if len(n.kids[i].entries) == 2 * t - 1:
        split_child(n, i, t)
        if n.entries[i][0] == k:
            n.entries[i] = [k, v]
            return False
        if k > n.entries[i][0]:
            i += 1
    return insert_nonfull(n.kids[i], k, v, t)


class Tree:
    def __init__(self, t):
        self.root = Node()
        self.t = t
        self.size = 0

    def put(self, k, v):
        if len(self.root.entries) == 2 * self.t - 1:
            self.root = Node([], [self.root])
            split_child(self.root, 0, self.t)
        if insert_nonfull(self.root, k, v, self.t):
            self.size += 1

    def delete(self, k):
        if remove(self.root, k, self.t):
            self.size -= 1
        if not self.root.entries and self.root.kids:
            self.root = self.root.kids[0]


def largest(n):
    while n.kids:
        n = n.kids[-1]
    return n.entries[-1]


def smallest(n):
    while n.kids:
        n = n.kids[0]
    return n.entries[0]


def merge(n, i):
    right = n.kids.pop(i + 1)
    middle = n.entries.pop(i)
    n.kids[i].entries += [middle] + right.entries
    n.kids[i].kids += right.kids


def thicken(n, i, t):
    if i > 0 and len(n.kids[i - 1].entries) >= t:
        sibling = n.kids[i - 1]
        last = sibling.entries.pop()
        moved = sibling.kids.pop() if sibling.kids else None
        n.kids[i].entries.insert(0, n.entries[i - 1])
        if moved is not None:
            n.kids[i].kids.insert(0, moved)
        n.entries[i - 1] = last
        return i
    if i < len(n.entries) and len(n.kids[i + 1].entries) >= t:
        sibling = n.kids[i + 1]
        first = sibling.entries.pop(0)
        moved = sibling.kids.pop(0) if sibling.kids else None
        n.kids[i].entries.append(n.entries[i])
        if moved is not None:
            n.kids[i].kids.append(moved)
        n.entries[i] = first
        return i
    if i < len(n.entries):
        merge(n, i)
        return i
    merge(n, i - 1)
    return i - 1


def remove(n, k, t):
    i = position(n, k)
    here = i < len(n.entries) and n.entries[i][0] == k
    if not n.kids:
        if not here:
            return False
        n.entries.pop(i)
        return True
    if here:
        before, after = n.kids[i], n.kids[i + 1]
        if len(before.entries) >= t:
            p = largest(before)
            n.entries[i] = list(p)
            return remove(before, p[0], t)
        if len(after.entries) >= t:
            s = smallest(after)
            n.entries[i] = list(s)
            return remove(after, s[0], t)
        merge(n, i)
        return remove(n.kids[i], k, t)
    j = thicken(n, i, t) if len(n.kids[i].entries) < t else i
    return remove(n.kids[j], k, t)


def collect(n, lo, hi, out):
    keys = [e[0] for e in n.entries]
    for i in range(len(n.entries) + 1):
        if (keys[i] if i < len(keys) else lo) >= lo and i < len(n.kids):
            collect(n.kids[i], lo, hi, out)
        if i == len(n.entries):
            break
        key = keys[i]
        if key > hi:
            break
        if key >= lo:
            out.append(n.entries[i])


def shape(n):
    below = [shape(k) for k in n.kids]
    return 1 + sum(b[0] for b in below), 1 + (below[0][1] if below else 0)


def levels(n, depth, rows):
    while len(rows) <= depth:
        rows.append([])
    rows[depth].append('[' + ' '.join(str(e[0]) for e in n.entries) + ']')
    for kid in n.kids:
        levels(kid, depth + 1, rows)


def broken(n, t, root, lo, hi, depth, leaf_depth):
    count = len(n.entries)
    if not root and count < t - 1:
        return f'a node holds {count} keys, under {t - 1}'
    if count > 2 * t - 1:
        return f'a node holds {count} keys, over {2 * t - 1}'
    keys = [e[0] for e in n.entries]
    for i, key in enumerate(keys):
        if i > 0 and keys[i - 1] >= key:
            return f'keys out of order at {key}'
        if (lo is not None and lo >= key) or (hi is not None and hi <= key):
            return f'key {key} outside its subtree'
    if not n.kids:
        return None if depth == leaf_depth else f'a leaf at depth {depth}, not {leaf_depth}'
    if len(n.kids) != count + 1:
        return f'a node with {count} keys has {len(n.kids)} children'
    for i, kid in enumerate(n.kids):
        low = lo if i == 0 else keys[i - 1]
        high = hi if i == count else keys[i]
        why = broken(kid, t, False, low, high, depth + 1, leaf_depth)
        if why is not None:
            return why
    return None


def number(word):
    try:
        n = int(word)
    except ValueError:
        return None
    return n if -2 ** 63 <= n < 2 ** 63 else None


def run(text, argv):
    out = []
    degree = 2
    for arg in argv:
        parts = arg.split('=')
        n = number(parts[1]) if len(parts) > 1 else None
        if parts[0] == 'degree' and n is not None and 2 <= n <= 64:
            degree = n
        else:
            out.append(f'ignored `{arg}`')
    tree = Tree(degree)
    for at, line in enumerate(text.splitlines(), 1):
        words = line.split()
        if not words or words[0].startswith('#'):
            continue
        nums = [number(w) for w in words[1:]]
        verb = words[0]
        if verb == 'put' and len(words) == 3:
            if nums[0] is None:
                out.append(f'line {at}: bad key `{words[1]}`')
                continue
            tree.put(nums[0], words[2])
        elif verb == 'fill' and len(words) == 4:
            a, b, step = nums[0], nums[1], nums[2] if nums[2] is not None else 0
            problem = None
            if a is None:
                problem = 'bad start'
            elif b is None:
                problem = 'bad end'
            elif step < 1 or step > 1000000:
                problem = 'bad step'
            elif a < -FILL_LIMIT or a > FILL_LIMIT or b > FILL_LIMIT:
                problem = f'keys must lie within {FILL_LIMIT}'
            if problem:
                out.append(f'line {at}: {problem}')
                continue
            for k in range(a, b, step):
                tree.put(k, f'v{k}')
        elif verb == 'get' and len(words) == 2:
            if nums[0] is None:
                out.append(f'line {at}: bad key `{words[1]}`')
                continue
            v = lookup(tree.root, nums[0])
            out.append(f'get {nums[0]}: {v if v is not None else "missing"}')
        elif verb == 'del' and len(words) == 2:
            if nums[0] is None:
                out.append(f'line {at}: bad key `{words[1]}`')
                continue
            had = tree.size
            tree.delete(nums[0])
            if tree.size == had:
                out.append(f'del {nums[0]}: missing')
        elif verb in ('range', 'count') and len(words) == 3:
            if nums[0] is None or nums[1] is None:
                out.append(f'line {at}: bad bound')
                continue
            found = []
            collect(tree.root, nums[0], nums[1], found)
            if verb == 'count':
                out.append(f'count {nums[0]}..{nums[1]}: {len(found)}')
            else:
                out.append(f'range {nums[0]}..{nums[1]}: ' + ' '.join(f'{k}={v}' for k, v in found))
        elif verb == 'stats':
            nodes, height = shape(tree.root)
            first = '-' if tree.size == 0 else str(smallest(tree.root)[0])
            last = '-' if tree.size == 0 else str(largest(tree.root)[0])
            out.append(f'stats: {tree.size} keys, {nodes} nodes, height {height}, keys {first}..{last}')
        elif verb == 'dump':
            rows = []
            levels(tree.root, 0, rows)
            for depth, row in enumerate(rows):
                out.append(f'  {depth}: ' + ' '.join(row))
        elif verb == 'check':
            height = shape(tree.root)[1]
            why = broken(tree.root, degree, True, None, None, 1, height)
            out.append(f'check: {why if why is not None else "ok"}')
        else:
            out.append(f'line {at}: unknown command `{line}`')
    return '\n'.join(out) + '\n'


def main():
    text = (HERE / 'stdin.txt').read_text()
    got = run(text, ['degree=3'])
    path = HERE / 'expected.out'
    if '--write' in sys.argv:
        path.write_text(got)
    elif path.read_text() != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
