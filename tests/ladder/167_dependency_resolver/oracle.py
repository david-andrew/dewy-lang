"""Independent semver resolver; run with --write to refresh expected.out."""
from functools import cmp_to_key
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent
DIGITS = re.compile(r'[0-9]+')


def numeric(text):
    return int(text) if DIGITS.fullmatch(text) else None


def parse_version(text):
    core, dash, pre = text.partition('-')
    parts = core.split('.')
    if not 1 <= len(parts) <= 3:
        return None
    nums = []
    for p in parts:
        n = numeric(p)
        if n is None or n > 999999:
            return None
        nums.append(n)
    nums += [0] * (3 - len(nums))
    ids = pre.split('.') if dash else []
    if any(i == '' for i in ids):
        return None
    return (nums[0], nums[1], nums[2], ids)


def show(v):
    core = f'{v[0]}.{v[1]}.{v[2]}'
    return f"{core}-{'.'.join(v[3])}" if v[3] else core


def compare(a, b):
    if a[:3] != b[:3]:
        return -1 if a[:3] < b[:3] else 1
    if not a[3] or not b[3]:
        return 0 if not a[3] and not b[3] else (1 if not a[3] else -1)
    for x, y in zip(a[3], b[3]):
        if x == y:
            continue
        nx, ny = numeric(x), numeric(y)
        if nx is not None and ny is not None:
            return -1 if nx < ny else 1
        if nx is not None:
            return -1
        if ny is not None:
            return 1
        return -1 if x.encode() < y.encode() else 1
    return (len(a[3]) > len(b[3])) - (len(a[3]) < len(b[3]))


def parse_need(name, text):
    bounds = []
    for part in text.split(','):
        p = part.strip()
        if p == '*':
            continue
        op = next((o for o in ('^', '~', '>=', '<=', '>', '<', '=') if p.startswith(o)), '')
        v = parse_version(p[len(op):])
        if v is None:
            return f'`{p}` is not a version constraint'
        if max(v[:3]) >= 999999:
            return f'`{p}` is too large'
        if op == '^':
            top = (v[0] + 1, 0, 0, []) if v[0] > 0 else (0, v[1] + 1, 0, []) if v[1] > 0 else (0, 0, v[2] + 1, [])
            bounds += [('>=', v), ('<', top)]
        elif op == '~':
            bounds += [('>=', v), ('<', (v[0], v[1] + 1, 0, []))]
        else:
            bounds.append((op or '=', v))
    return (name, bounds, text)


def meets(v, need):
    if v[3] and not any(b[1][3] and b[1][:3] == v[:3] for b in need[1]):
        return False
    for op, at in need[1]:
        c = compare(v, at)
        ok = {'>=': c >= 0, '>': c > 0, '<=': c <= 0, '<': c < 0}.get(op, c == 0)
        if not ok:
            return False
    return True


def newest_first(releases):
    return sorted(releases, key=cmp_to_key(lambda a, b: compare(b['v'], a['v'])))


class State:
    def __init__(self, root, need):
        self.asks = {root: [('request', need)]}
        self.order = [root]
        self.chosen = {}
        self.steps = 0
        self.conflict = ''


def solve(registry, st, limit):
    pending = [n for n in st.order if n not in st.chosen]
    if not pending:
        return True
    name = pending[0]
    asks = st.asks.get(name, [])
    candidates = [r for r in newest_first(registry.get(name, [])) if not r['yanked'] and all(meets(r['v'], a[1]) for a in asks)]
    if not candidates:
        if not st.conflict:
            if name in registry:
                why = ' and '.join(f'{a[1][2]} from {a[0]}' for a in asks)
                st.conflict = f'no release of {name} meets {why}'
            else:
                st.conflict = f"{name} is unknown (needed by {', '.join(a[0] for a in asks)})"
        return False
    for r in candidates:
        if st.steps >= limit:
            return False
        st.steps += 1
        by = f"{name} {show(r['v'])}"
        if any(n[0] in st.chosen and not meets(st.chosen[n[0]], n) for n in r['needs']):
            continue
        st.chosen[name] = r['v']
        added = len(st.order)
        for n in r['needs']:
            st.asks.setdefault(n[0], []).append((by, n))
            if n[0] not in st.order:
                st.order.append(n[0])
        if solve(registry, st, limit):
            return True
        for n in r['needs']:
            if st.asks.get(n[0]):
                st.asks[n[0]].pop()
        del st.order[added:]
        del st.chosen[name]
    return False


def run(text, argv):
    out = []
    limit = 1000
    for arg in argv:
        name, _, value = arg.partition('=')
        try:
            n = int(value)
        except ValueError:
            n = -1
        if name == 'limit' and 1 <= n <= 100000:
            limit = n
        else:
            out.append(f'ignored `{arg}`')
    registry = {}
    for lineno, raw in enumerate(text.splitlines(), 1):
        w = raw.split()
        if not w or w[0].startswith('#'):
            continue
        verb = w[0]
        if verb == 'release' and len(w) >= 3 and len(w) % 2 == 1:
            v = parse_version(w[2])
            if v is None:
                out.append(f'line {lineno}: `{w[2]}` is not a version')
                continue
            needs, bad = [], ''
            for i in range(3, len(w), 2):
                need = parse_need(w[i], w[i + 1])
                if isinstance(need, str):
                    bad = bad or need
                else:
                    needs.append(need)
            if bad:
                out.append(f'line {lineno}: {bad}')
                continue
            rs = registry.setdefault(w[1], [])
            if any(compare(r['v'], v) == 0 for r in rs):
                out.append(f'line {lineno}: {w[1]} {show(v)} is already listed')
                continue
            rs.append({'v': v, 'needs': needs, 'yanked': False})
        elif verb == 'versions' and len(w) == 2:
            rs = list(reversed(newest_first(registry.get(w[1], []))))
            shown = ' '.join(show(r['v']) + ('(yanked)' if r['yanked'] else '') for r in rs)
            out.append(f"{w[1]}: {shown or 'none'}")
        elif verb == 'yank' and len(w) == 3:
            v = parse_version(w[2])
            if v is None:
                out.append(f'line {lineno}: `{w[2]}` is not a version')
                continue
            found = False
            for r in registry.get(w[1], []):
                if compare(r['v'], v) == 0:
                    r['yanked'] = found = True
            out.append(f'yanked {w[1]} {show(v)}' if found else f'line {lineno}: no release {w[1]} {w[2]}')
        elif verb == 'resolve' and len(w) in (2, 3):
            root = parse_need(w[1], w[2] if len(w) == 3 else '*')
            if isinstance(root, str):
                out.append(f'line {lineno}: {root}')
                continue
            query = ' '.join(w[1:])
            st = State(w[1], root)
            steps = lambda: f"({st.steps} step{'' if st.steps == 1 else 's'})"
            if solve(registry, st, limit):
                picked = ', '.join(f'{k} {show(st.chosen[k])}' for k in sorted(st.chosen, key=lambda k: k.encode()))
                out.append(f'resolve {query}: {picked} {steps()}')
            elif st.steps >= limit:
                out.append(f'resolve {query}: gave up after {st.steps} steps')
            else:
                out.append(f'resolve {query}: {st.conflict} {steps()}')
        else:
            out.append(f'line {lineno}: `{raw.strip()}` not understood')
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
