"""Independent rollout over the same plan, on a virtual clock; run with --write to refresh expected.out."""
from fractions import Fraction
from pathlib import Path
import heapq
import json
import re
import sys

HERE = Path(__file__).parent
PROBE_LIMIT = Fraction(1, 4)
WAVE_LIMIT = Fraction(3)
RETRIES = 3
WORKERS = 2
UNITS = {'ns': Fraction(1, 10**9), 'us': Fraction(1, 10**6), 'ms': Fraction(1, 1000), 's': Fraction(1),
         'min': Fraction(60), 'minute': Fraction(60), 'hour': Fraction(3600)}


def command_line():
    return json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name].get('args', [])


class Bad(Exception):
    pass


def delay(text):
    m = re.fullmatch(r'(\d+(?:\.\d+)?)([a-z]+)', text)
    if not m or m.group(2) not in UNITS:
        raise Bad(f"'{text}' is not a time like 20ms")
    d = Fraction(m.group(1)) * UNITS[m.group(2)]
    if d > 300:
        raise Bad(f"'{text}' is outside 0s to 5min")
    return d


def host_in(words):
    if len(words) < 2:
        raise Bad('a host needs a name')
    host = dict(name=words[1], mirrors=[], probes=[], drain=Fraction(0), fatal=None)
    for word in words[2:]:
        if word.startswith('fatal='):
            host['fatal'] = word[6:].replace('_', ' ')
        elif word.startswith('drain='):
            host['drain'] = delay(word[6:])
        elif word.startswith('probes='):
            host['probes'] += [delay(p) for p in word[7:].split(',')]
        else:
            parts = word.split('=')
            if len(parts) != 2:
                raise Bad(f"expected MIRROR=TIME, got '{word}'")
            host['mirrors'].append((parts[0], None if parts[1] == 'down' else delay(parts[1])))
    if not host['mirrors']:
        raise Bad(f"{host['name']} has no mirror")
    if not host['probes']:
        raise Bad(f"{host['name']} has no probe")
    return host


def plan_in(text, out):
    waves = []
    for n, raw in enumerate(text.split('\n'), 1):
        line = raw.strip()
        if line == '' or line.startswith('#'):
            continue
        words = line.split()
        if words[0] == 'wave':
            waves.append([])
        elif words[0] == 'host':
            if not waves:
                out.append(f'line {n}: a host before any wave')
                continue
            try:
                waves[-1].append(host_in(words))
            except Bad as e:
                out.append(f'line {n}: {e}')
        else:
            out.append(f"line {n}: unknown command '{words[0]}'")
    return waves


def deploy(host):
    """(time taken, outcome or ('rollback', reason))"""
    up = [(t, name) for name, t in host['mirrors'] if t is not None]
    if not up:
        return Fraction(0), dict(host=host['name'], note='no artifact: every mirror is down', healthy=False, probes=0, timeouts=0)
    t, mirror = min(up, key=lambda x: x[0])
    if host['fatal'] is not None:
        return t, ('rollback', host['fatal'])
    t += host['drain']
    timeouts = 0
    for attempt in range(RETRIES):
        answer = host['probes'][min(attempt, len(host['probes']) - 1)]
        if answer < PROBE_LIMIT:
            return t + answer, dict(host=host['name'], note=f'from {mirror}, healthy on probe {attempt + 1}',
                                    healthy=True, probes=attempt + 1, timeouts=timeouts)
        t += PROBE_LIMIT
        timeouts += 1
    return t, dict(host=host['name'], note=f'from {mirror}, unhealthy: {timeouts} probes timed out',
                   healthy=False, probes=RETRIES, timeouts=timeouts)


def run_wave(hosts, budget):
    """('done' | 'stopped' | 'timeout' | ('rollback', host, reason), finished outcomes)"""
    free = [(Fraction(0), w) for w in range(WORKERS)]
    finishes = []
    for i, host in enumerate(hosts):
        start, w = heapq.heappop(free)
        took, outcome = deploy(host)
        finishes.append((start + took, i, host['name'], outcome))
        heapq.heappush(free, (start + took, w))
    finishes.sort(key=lambda f: (f[0], f[1]))
    done, failures = [], 0
    for at, _, name, outcome in finishes:
        if at > WAVE_LIMIT:
            return 'timeout', done
        if isinstance(outcome, tuple):
            return ('rollback', name, outcome[1]), done
        done.append(outcome)
        if not outcome['healthy']:
            failures += 1
            if failures > budget:
                return 'stopped', done
    return 'done', done


def main():
    budget = 1
    for word in command_line():
        if word.startswith('budget='):
            budget = int(word[7:])
    out = []
    waves = plan_in((HERE / 'stdin.txt').read_text(), out)
    out.append(f'{len(waves)} waves, {sum(len(w) for w in waves)} hosts, failure budget {budget} per wave')
    healthy = unhealthy = probes = timeouts = 0
    rolled_back = False
    for number, hosts in enumerate(waves, 1):
        if rolled_back:
            out.append(f'wave {number}: skipped after the rollback')
            continue
        ended, done = run_wave(hosts, budget)
        done.sort(key=lambda o: o['host'])
        if isinstance(ended, tuple):
            rolled_back = True
            headline = f'rolled back: {ended[1]} {ended[2]}'
        else:
            headline = {'timeout': f'over its {WAVE_LIMIT}s deadline', 'stopped': 'stopped past the failure budget', 'done': 'done'}[ended]
        out.append(f'wave {number}: {len(hosts)} hosts, {headline}')
        if rolled_back:
            continue
        for o in done:
            out.append(f"  {o['host']} {o['note']}")
            healthy += o['healthy']
            unhealthy += not o['healthy']
            probes += o['probes']
            timeouts += o['timeouts']
        finished = {o['host'] for o in done}
        unfinished = sorted(h['name'] for h in hosts if h['name'] not in finished)
        if unfinished:
            out.append(f"  unfinished: {' '.join(unfinished)}")
    out.append(f'healthy {healthy}, unhealthy {unhealthy}, probes {probes} ({timeouts} timed out)')
    text = '\n'.join(out) + '\n'
    if '--write' in sys.argv:
        (HERE / 'expected.out').write_text(text)
    elif (HERE / 'expected.out').read_text() != text:
        sys.exit('expected.out differs from the oracle')
    else:
        print('ok')


main()
