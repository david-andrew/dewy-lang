"""Drive one floor per tick and derive dispatch decisions from passenger records."""
import json
import re
import sys
from dataclasses import dataclass
from itertools import count
from pathlib import Path

HERE = Path(__file__).parent


@dataclass
class Passenger:
    name: str
    time: int
    origin: int
    dest: int
    boarded: int | None = None
    dropped: int | None = None


def simulate(calls, name, capacity):
    out = [f'{name}, capacity {capacity}']
    floor = miles = peak = 0
    for tick in count():
        waiting = sorted((p for p in calls if p.time <= tick and p.boarded is None),
                         key=lambda p: (p.time, p.name))
        aboard = sorted((p for p in calls if p.boarded is not None and p.dropped is None),
                        key=lambda p: (p.boarded, p.time, p.name))
        off, on = [], []
        for p in aboard.copy():
            if p.dest == floor:
                off.append(f'{p.name}({tick - p.boarded})')
                p.dropped = tick
                aboard.remove(p)
        if aboard:
            toward = aboard[0].dest
        elif waiting and waiting[0].origin == floor:
            toward = waiting[0].dest
        elif waiting:
            toward = waiting[0].origin
        else:
            toward = floor
        if aboard or (waiting and waiting[0].origin == floor):
            for p in waiting:
                if (len(aboard) < capacity and p.origin == floor
                        and (p.dest - floor) * (toward - floor) > 0):
                    p.boarded = tick
                    aboard.append(p)
                    on.append(f'{p.name}({tick - p.time})')
        if off or on:
            out.append(f'  {tick} floor {floor}: off [{" ".join(off)}] on [{" ".join(on)}]')
        peak = max(peak, len(aboard))
        if all(p.dropped is not None for p in calls):
            break
        if floor != toward:
            floor += 1 if toward > floor else -1
            miles += 1
    waits = [p.boarded - p.time for p in calls]
    out.append(f'  finished {tick}, travel {miles} floors, peak {peak}')
    out.append(f'  served {len(calls)}, total wait {sum(waits)}, longest wait {max(waits, default=0)}')
    return out


def read_call(w):
    if len(w) != 5:
        raise ValueError('expected call NAME TIME FROM TO')
    nums = []
    for label, s in zip(('time', 'origin', 'destination'), w[2:]):
        if not re.fullmatch(r'[+-]?[0-9]+', s):
            raise ValueError(f'invalid {label}')
        nums.append(int(s))
    time, a, b = nums
    if not 0 <= time <= 86400:
        raise ValueError('time outside 0..86400')
    if not (0 <= a <= 63 and 0 <= b <= 63):
        raise ValueError('floor outside 0..63')
    if a == b:
        raise ValueError('trip needs two floors')
    return Passenger(w[1], time, a, b)


def run(text, args):
    calls, out, capacity = {}, [], 3
    for arg in args:
        if (m := re.fullmatch(r'capacity=([+-]?[0-9]+)', arg)) and 1 <= int(m[1]) <= 16:
            capacity = int(m[1])
        else:
            out.append(f'ignored `{arg}`')
    for n, line in enumerate(text.splitlines(), 1):
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        try:
            if w[0] == 'call':
                p = read_call(w)
                if p.name in calls:
                    raise ValueError(f'duplicate call {p.name}')
                calls[p.name] = p
            elif w[0] == 'run':
                if len(w) != 2:
                    raise ValueError('expected run NAME')
                out.extend(simulate(calls.values(), w[1], capacity))
                calls.clear()
            else:
                raise ValueError(f'unknown command {w[0]}')
        except ValueError as exc:
            out.append(f'line {n}: {exc}')
    if calls:
        out.append('unserved batch: ' + ', '.join(sorted(calls)))
    return ''.join(line + '\n' for line in out)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
