"""Release all jobs up front and assign each CPU tick to an eligible job."""
import json
import re
import sys
from dataclasses import dataclass
from itertools import groupby
from pathlib import Path

HERE = Path(__file__).parent


@dataclass
class Job:
    name: str
    release: int
    expires: int
    left: int
    response: int = 0


def simulate(label, tasks, horizon):
    priority = sorted(tasks, key=lambda name: (tasks[name][0], name))
    jobs = []
    for name in priority:
        period, cost, deadline, phase = tasks[name]
        jobs.extend(Job(name, t, t + deadline, cost) for t in range(phase, horizon, period))
    timeline = []
    for t in range(horizon):
        job = next((j for j in jobs if j.release <= t < j.expires and j.left), None)
        timeline.append(job.name if job else '-')
        if job:
            job.left -= 1
            if not job.left:
                job.response = t + 1 - job.release

    spans, t = [], 0
    for name, group in groupby(timeline):
        stop = t + len(list(group))
        spans.append(f'{t}-{stop}:{name}')
        t = stop
    idle = timeline.count('-')
    lines = [f'{label}, ticks 0..{horizon}', '  timeline ' + ' '.join(spans),
             f'  busy {horizon - idle}, idle {idle}']
    for name in priority:
        own = [j for j in jobs if j.name == name]
        met = [j.response for j in own if not j.left]
        missed = sum(j.left > 0 and j.expires <= horizon for j in own)
        pending = sum(j.left for j in own if j.expires > horizon)
        lines.append(f'  {name}: released {len(own)}, met {len(met)}, missed {missed}, '
                     f'pending {pending}, worst response {max(met, default="-")}')
    return lines


def add_task(words, tasks):
    if len(words) != 6:
        raise ValueError('expected task NAME PERIOD COST DEADLINE PHASE')
    _, name, *fields = words
    if name == '-':
        raise ValueError('task name - is reserved for idle')
    for label, value in zip(('period', 'cost', 'deadline', 'phase'), fields):
        if not re.fullmatch('[+-]?[0-9]+', value):
            raise ValueError(f'invalid {label}')
    period, cost, deadline, phase = map(int, fields)
    if not 1 <= period <= 10000:
        raise ValueError('period outside 1..10000')
    if not 1 <= cost <= 10000:
        raise ValueError('cost outside 1..10000')
    if not 1 <= deadline <= period:
        raise ValueError('deadline outside 1..period')
    if not 0 <= phase < period:
        raise ValueError('phase outside 0..period-1')
    if name in tasks:
        raise ValueError(f'duplicate task {name}')
    tasks[name] = period, cost, deadline, phase


def run(text, args):
    horizon, tasks, lines = 20, {}, []
    for arg in args:
        if (m := re.fullmatch(r'ticks=([+-]?[0-9]+)', arg)) and 1 <= int(m[1]) <= 10000:
            horizon = int(m[1])
        else:
            lines.append(f'ignored `{arg}`')
    for n, line in enumerate(text.splitlines(), 1):
        w = line.split()
        if not w or w[0].startswith('#'):
            continue
        try:
            if w[0] == 'task':
                add_task(w, tasks)
            elif w[0] == 'run':
                if len(w) != 2:
                    raise ValueError('expected run NAME')
                lines.extend(simulate(w[1], tasks, horizon))
                tasks.clear()
            else:
                raise ValueError(f'unknown command {w[0]}')
        except ValueError as exc:
            lines.append(f'line {n}: {exc}')
    if tasks:
        lines.append('unrun tasks: ' + ', '.join(sorted(tasks)))
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
