"""Independent battery day in exact fractions; run with --write to refresh expected.out."""
from fractions import Fraction as F
from pathlib import Path
import json
import sys

HERE = Path(__file__).parent
STEP = F(1, 4)          # hours
EXPORT_CENTS = 5


def command_line():
    return json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']


def fixed(x, places):
    """x to `places` decimals, half away from zero"""
    scaled = abs(x) * 10**places
    n = scaled.numerator // scaled.denominator
    if scaled - n >= F(1, 2):
        n += 1
    sign = '-' if x < 0 and n else ''
    if places == 0:
        return f'{sign}{n}'
    return f'{sign}{n // 10**places}.{n % 10**places:0{places}d}'


def decimal(x):
    """a fraction with a terminating decimal, as Dewy prints one read from decimal text"""
    s = fixed(x, 6).rstrip('0').rstrip('.')
    assert F(s) == x
    return s


def number_before(text, unit):
    assert text.endswith(unit)
    return F(text[:-len(unit)])


def battery():
    b = dict(capacity=F(27, 2), rate=F(5), efficiency=F(19, 20), reserve=F(1, 10), target=F(1, 2))
    for word in command_line():
        name, value = word.split('=')
        unit = {'capacity': 'kWh', 'rate': 'kW'}.get(name, '%')
        n = number_before(value, unit)
        b[name] = n if unit != '%' else n / 100
    return b


def day():
    hours = []
    for raw in (HERE / 'stdin.txt').read_text().split('\n'):
        line = raw.strip()
        if line == '' or line.startswith('#'):
            continue
        w = line.split()
        assert int(w[0]) == len(hours)
        hours.append(dict(solar=F(w[1]), load=F(w[2]), price=F(w[3])))
    assert len(hours) == 24
    return hours


def at(hours, q, key):
    h = q // 4 % 24
    nxt = (h + 1) % 24
    part = F(q % 4, 4)
    return hours[h][key] + (hours[nxt][key] - hours[h][key]) * part


def simulate(hours, b, strategy):
    t = dict(solar=F(0), load=F(0), imported=F(0), exported=F(0), losses=F(0), cost=F(0), credit=F(0),
             peak=F(0), peak_at=0, throughput=F(0), levels=[])
    stored = b['capacity'] / 2
    start = stored
    floor = b['capacity'] * b['reserve']
    limit = b['rate'] * STEP
    eff = b['efficiency']
    goal = b['capacity'] * b['target']
    for q in range(96):
        if q % 4 == 0:
            t['levels'].append(stored / b['capacity'])
        solar = (at(hours, q, 'solar') + at(hours, q + 1, 'solar')) / 2 * STEP
        load = (at(hours, q, 'load') + at(hours, q + 1, 'load')) / 2 * STEP
        price = hours[q // 4]['price']
        cheap = strategy == 'tariff' and price <= 15
        imported = exported = charged = drawn = F(0)
        if strategy == 'none':
            if solar > load:
                exported = solar - load
            else:
                imported = load - solar
        elif solar >= load:
            charged = min(solar - load, limit, (b['capacity'] - stored) / eff)
            exported = solar - load - charged
        elif cheap:
            imported = load - solar
        else:
            need = load - solar
            drawn = max(min(need / eff, limit, stored - floor), F(0))
            imported = need - drawn * eff
        if cheap and charged < limit and stored + charged * eff < goal:
            more = min(limit - charged, (goal - stored) / eff - charged)
            if more > 0:
                charged += more
                imported += more
        stored += charged * eff - drawn
        t['losses'] += charged * (1 - eff) + drawn * (1 - eff)
        t['throughput'] += charged + drawn
        t['solar'] += solar
        t['load'] += load
        t['imported'] += imported
        t['exported'] += exported
        t['cost'] += imported * price / 100
        t['credit'] += exported * EXPORT_CENTS / 100
        if imported / STEP > t['peak']:
            t['peak'] = imported / STEP
            t['peak_at'] = q
    t['stored'] = stored - start
    return t


def money(x):
    return f'-${fixed(-x, 2)}' if x < 0 else f'${fixed(x, 2)}'


def main():
    b = battery()
    hours = day()
    kwh = lambda e: f'{fixed(e, 2)} kWh'
    pct = lambda x: f'{fixed(x * 100, 0)}%'
    out = [f"battery {decimal(b['capacity'])}kWh, {decimal(b['rate'])}kW, {pct(b['efficiency'])} each way, "
           f"{pct(b['reserve'])} reserve, cheap-hour target {pct(b['target'])}"]
    base = simulate(hours, b, 'none')
    net_base = base['cost'] - base['credit']
    for strategy in ('none', 'solar', 'tariff'):
        t = base if strategy == 'none' else simulate(hours, b, strategy)
        net = t['cost'] - t['credit']
        out.append(f'{strategy}:')
        out.append(f"  solar {kwh(t['solar'])}, load {kwh(t['load'])}, imported {kwh(t['imported'])}, exported {kwh(t['exported'])}")
        change = f"{kwh(-t['stored'])} lower" if t['stored'] < 0 else f"{kwh(t['stored'])} higher"
        cycles = t['throughput'] / b['capacity'] / 2
        out.append(f"  battery ends {change}, losses {kwh(t['losses'])}, {fixed(cycles, 3)} cycles")
        out.append(f"  cost {money(t['cost'])} less {money(t['credit'])} credit: {money(net)}, saving {money(net_base - net)}")
        if t['peak'] > 0:
            q = t['peak_at']
            out.append(f"  peak import {fixed(t['peak'], 2)} kW at {q // 4:02d}:{q % 4 * 15:02d}")
        else:
            out.append('  no import')
        balanced = t['solar'] + t['imported'] == t['load'] + t['exported'] + t['stored'] + t['losses']
        out.append(f"  energy {'balances exactly' if balanced else 'does not balance'}")
        if strategy != 'none':
            out.append(f"  charge by hour: {' '.join(pct(l) for i, l in enumerate(t['levels'][:24]) if i % 3 == 0)}")
    text = '\n'.join(out) + '\n'
    if '--write' in sys.argv:
        (HERE / 'expected.out').write_text(text)
    elif (HERE / 'expected.out').read_text() != text:
        sys.exit('expected.out differs from the oracle')
    else:
        print('ok')


main()
