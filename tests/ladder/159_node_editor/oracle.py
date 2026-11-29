"""Independent node editor replay over the same commands; run with --write to refresh expected.out."""
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent
KINDS = ['const', 'add', 'mul', 'neg', 'out']
ARITY = {'const': 0, 'neg': 1, 'out': 1, 'add': 2, 'mul': 2}


class Graph:
    def __init__(self):
        self.slots = []         # [data, gen, live]
        self.free = []
        self.wires = []         # (source, target, serial)

    def live(self, n):
        slot, gen = n
        return 0 <= slot < len(self.slots) and self.slots[slot][1] == gen and self.slots[slot][2]

    def add(self, data):
        slot = len(self.slots)
        if self.free:
            slot = self.free.pop()
        if slot >= len(self.slots):
            slot = len(self.slots)
            self.slots.append([data, 0, False])
        s = self.slots[slot]
        s[0] = data
        s[1] += 1
        s[2] = True
        return (slot, s[1])

    def node(self, n):
        return self.slots[n[0]][0]

    def remove(self, n):
        self.slots[n[0]][2] = False
        self.free.append(n[0])
        self.wires = [w for w in self.wires if w[0] != n and w[1] != n]

    def inputs(self, n):
        return [w[0] for w in sorted(self.wires, key=lambda w: w[2]) if w[1] == n]

    def reaches(self, start, goal):
        seen, todo = [], [start]
        while todo:
            at = todo.pop()
            if at == goal:
                return True
            if at in seen:
                continue
            seen.append(at)
            todo += [w[1] for w in self.wires if w[0] == at]
        return False

    def value(self, n, depth):
        d = self.node(n)
        if d['kind'] == 'const':
            return d['value']
        if depth > 64:
            return 0
        xs = [self.value(i, depth + 1) for i in self.inputs(n) if self.live(i)]
        a = xs[0] if xs else 0
        b = xs[1] if len(xs) > 1 else 0
        return {'add': a + b, 'mul': a * b, 'neg': -a}.get(d['kind'], a)


def number(text):
    return int(text) if re.fullmatch(r'[+-]?\d+', text) else None


def replay(text):
    g, names, out = Graph(), {}, []
    refused = wired = 0

    def lookup(name):
        n = names.get(name)
        return n if n is not None and g.live(n) else None

    for line, raw in enumerate(text.split('\n'), 1):
        words = raw.split()
        if not words or words[0].startswith('#'):
            continue
        cmd, why = words[0], None
        if cmd == 'add' and len(words) in (3, 4):
            name = words[2]
            if words[1] not in KINDS:
                why = f'no node kind `{words[1]}`'
            elif lookup(name) is not None:
                why = f'{name} is already a node'
            elif len(words) == 4 and number(words[3]) is None:
                why = f'`{words[3]}` is not a number'
            else:
                names[name] = g.add(dict(name=name, kind=words[1], value=number(words[3]) if len(words) == 4 else 0))
        elif cmd in ('connect', 'disconnect') and len(words) == 3:
            a, b = lookup(words[1]), lookup(words[2])
            if a is None:
                why = f'no node {words[1]}'
            elif b is None:
                why = f'no node {words[2]}'
            elif cmd == 'connect':
                if a == b or g.reaches(b, a):
                    why = f'wiring {words[1]} into {words[2]} would close a cycle'
                elif g.node(a)['kind'] == 'out':
                    why = f'{words[1]} is an output: nothing reads it'
                elif len(g.inputs(b)) >= ARITY[g.node(b)['kind']]:
                    why = f'{words[2]} takes no more inputs'
                else:
                    wired += 1
                    g.wires.append((a, b, wired))
            else:
                kept = [w for w in g.wires if not (w[0] == a and w[1] == b)]
                if len(kept) == len(g.wires):
                    why = f'{words[1]} is not wired into {words[2]}'
                g.wires = kept
        elif cmd == 'remove' and len(words) == 2:
            n = lookup(words[1])
            if n is None:
                why = f'no node {words[1]}'
            else:
                g.remove(n)
                names.pop(words[1], None)
        elif cmd == 'rename' and len(words) == 3:
            n = lookup(words[1])
            if n is None:
                why = f'no node {words[1]}'
            elif lookup(words[2]) is not None:
                why = f'{words[2]} is already a node'
            else:
                g.node(n)['name'] = words[2]
                names.pop(words[1], None)
                names[words[2]] = n
        elif cmd == 'eval' and len(words) == 1:
            for name in sorted(names):
                n = lookup(name)
                if n is not None and g.node(n)['kind'] == 'out':
                    out.append(f'line {line}: {name} = {g.value(n, 0)}')
        else:
            why = f"cannot read `{' '.join(words)}`"
        if why is not None:
            out.append(f'line {line}: {why}')
            refused += 1
    out.append(f'{len(names)} nodes, {len(g.wires)} wires, {refused} commands refused')
    for name in sorted(names):
        n = lookup(name)
        if n is None:
            continue
        d = g.node(n)
        ins = ' '.join(g.node(i)['name'] for i in g.inputs(n) if g.live(i))
        shown = f" {d['value']}" if d['kind'] == 'const' else ''
        out.append(f"  {name} ({d['kind']}{shown}) <- [{ins}] at slot {n[0]} generation {n[1]}")
    return '\n'.join(out) + '\n'


def main():
    got = replay((HERE / 'stdin.txt').read_text())
    if '--write' in sys.argv:
        (HERE / 'expected.out').write_text(got)
    elif (HERE / 'expected.out').read_text() != got:
        sys.exit('expected.out differs from the oracle')


if __name__ == '__main__':
    main()
