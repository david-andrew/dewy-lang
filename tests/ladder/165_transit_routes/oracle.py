"""Independent transit planner; run with --write to refresh expected.out."""
from pathlib import Path
import heapq
import json
import sys

HERE = Path(__file__).parent


class Net:
    def __init__(self):
        self.names, self.head, self.minutes, self.line = [], [], [], []
        self.out, self.back = [], []

    def station(self, name):
        if name in self.names:
            return self.names.index(name)
        self.names.append(name)
        self.out.append([])
        self.back.append([])
        return len(self.names) - 1

    def link(self, a, b, minutes, line):
        self.head.append(b)
        self.minutes.append(minutes)
        self.line.append(line)
        self.out[a].append(len(self.head) - 1)
        self.back[b].append(a)


def as_int(text):
    try:
        return int(text)
    except ValueError:
        return None


def add_line(net, words, both):
    if len(words) < 4 or len(words) % 2 != 1:
        return 'expected NAME STATION MIN STATION ...'
    name = words[1]
    prev = net.station(words[2])
    i = 3
    while i + 1 < len(words):
        m = as_int(words[i])
        if m is None:
            return f'`{words[i]}` is not a number of minutes'
        if m < 1 or m > 600:
            return f'a hop takes 1 to 600 minutes, not {m}'
        nxt = net.station(words[i + 1])
        net.link(prev, nxt, m, name)
        if both:
            net.link(nxt, prev, m, name)
        prev = nxt
        i += 2
    return None


def quickest(net, a, b, closed, transfer):
    """Dijkstra over edges; ties to the lower edge number."""
    if a == b:
        return (a, [], 0)
    dist, prev, done, heap = {}, {}, set(), []
    for e in net.out[a]:
        if net.head[e] in closed:
            continue
        dist[e] = net.minutes[e]
        heapq.heappush(heap, (dist[e], e))
    while heap:
        _, e = heapq.heappop(heap)
        if e in done:
            continue
        done.add(e)
        here = net.head[e]
        if here == b:
            path = [e]
            while path[-1] in prev:
                path.append(prev[path[-1]])
            return (a, path[::-1], dist[e])
        for f in net.out[here]:
            if f in done or net.head[f] in closed or net.head[f] == a:
                continue
            cost = dist[e] + net.minutes[f] + (0 if net.line[f] == net.line[e] else transfer)
            if f not in dist or cost < dist[f]:
                dist[f] = cost
                prev[f] = e
                heapq.heappush(heap, (cost, f))
    return None


def rides(net, trip):
    start, edges, _ = trip
    out, here, i = [], net.names[start], 0
    while i < len(edges):
        first = edges[i]
        minutes, last = 0, first
        while i < len(edges) and net.line[edges[i]] == net.line[first]:
            minutes += net.minutes[edges[i]]
            last = edges[i]
            i += 1
        to = net.names[net.head[last]]
        out.append(f'{net.line[first]} {here}→{to} {minutes}')
        here = to
    return out


def reachable(net, s, along, against, closed):
    seen, todo = {s}, [s]
    while todo:
        v = todo.pop()
        nexts = []
        if along:
            nexts += [net.head[e] for e in net.out[v]]
        if against:
            nexts += net.back[v]
        for w in nexts:
            if w not in seen and w not in closed:
                seen.add(w)
                todo.append(w)
    return seen


def run(text, argv):
    transfer, out = 4, []
    for arg in argv:
        name, _, value = arg.partition('=')
        n = as_int(value)
        if name == 'transfer' and n is not None and 0 <= n <= 60:
            transfer = n
        else:
            out.append(f'ignored `{arg}`')
    net, closed = Net(), set()
    for n, raw in enumerate(text.splitlines(), 1):
        w = raw.split()
        if not w or w[0].startswith('#'):
            continue
        verb = w[0]
        if verb in ('line', 'oneway'):
            bad = add_line(net, w, verb == 'line')
            if bad:
                out.append(f'line {n}: {bad}')
            continue
        if len(w) != (2 if verb in ('close', 'open') else 3):
            out.append(f'line {n}: `{raw.strip()}` not understood')
            continue
        if w[1] not in net.names:
            out.append(f'line {n}: no station {w[1]}')
            continue
        a = net.names.index(w[1])
        if verb in ('close', 'open'):
            if verb == 'close':
                closed.add(a)
            else:
                closed.discard(a)
            out.append(f'{verb} {w[1]}')
        elif verb == 'route':
            if w[2] not in net.names:
                out.append(f'line {n}: no station {w[2]}')
                continue
            t = quickest(net, a, net.names.index(w[2]), closed, transfer)
            if t is None:
                out.append(f'route {w[1]} → {w[2]}: no way')
            else:
                parts = rides(net, t)
                out.append(f'route {w[1]} → {w[2]}: {t[2]} min, {max(0, len(parts) - 1)} changes: {", ".join(parts)}')
        elif verb == 'reach':
            limit = as_int(w[2])
            limit = -1 if limit is None else limit
            within = []
            for b in range(len(net.names)):
                if b == a or b in closed:
                    continue
                t = quickest(net, a, b, closed, transfer)
                if t is not None and t[2] <= limit:
                    within.append(f'{net.names[b]} {t[2]}')
            out.append(f'reach {w[1]} in {limit} min: {", ".join(within) if within else "nowhere"}')
        else:
            out.append(f'line {n}: `{verb}` not understood')
    out.append('')
    out.append(f'{len(net.names)} stations, {len(net.head)} edges')
    count = len(net.names)
    for t in range(count):
        ahead = reachable(net, t, True, False, set())
        behind = reachable(net, t, False, True, set())
        stuck = sorted(net.names[s] for s in range(count) if s in behind and s not in ahead)
        if stuck:
            out.append(f'{net.names[t]} is a trap: no way back to {len(stuck)} stations, {" ".join(stuck[:3])}…')
    critical = []
    for s in range(count):
        others = [t for t in range(count) if t != s]
        if not others:
            continue
        joined = reachable(net, others[0], True, True, {s})
        if len(joined) < len(others):
            critical.append(net.names[s])
    out.append(f'critical stations: {" ".join(critical) if critical else "none"}')
    ranked = sorted(range(count), key=lambda s: (-(len(net.out[s]) + len(net.back[s])), net.names[s]))
    busiest = ''
    if ranked:
        s = ranked[0]
        busiest = f'{net.names[s]} with {len(net.out[s])} out and {len(net.back[s])} in'
    out.append(f'busiest: {busiest}')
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
