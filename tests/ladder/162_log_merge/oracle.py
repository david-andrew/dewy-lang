"""Independent log merge over the same lines with zoneinfo; run with --write to refresh expected.out."""
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import json
import re
import sys

HERE = Path(__file__).parent
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']
UTC = timezone.utc


def command_line():
    return json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']


def zone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return None


# --- reading by TR35 letters (the subset these sources use) -------------------
FIELDS = {
    'yyyy': r'(?P<y>\d{4})', 'y': r'(?P<y>\d{4})', 'MMM': r'(?P<mon>[A-Z][a-z]{2})', 'MM': r'(?P<M>\d{2})',
    'M': r'(?P<M>\d{1,2})', 'dd': r'(?P<d>\d{2})', 'd': r'(?P<d>\d{1,2})', 'HH': r'(?P<H>\d{2})',
    'H': r'(?P<H>\d{1,2})', 'h': r'(?P<h>\d{1,2})', 'mm': r'(?P<m>\d{2})', 'ss': r'(?P<s>\d{2})',
    'a': r'(?P<a>AM|PM)', 'EEE': r'(?P<E>[A-Z][a-z]{2})', 'xx': r'(?P<off>[+-]\d{4})', 'Z': r'(?P<off>[+-]\d{4})',
}


def pattern_regex(pattern):
    out, i = '', 0
    while i < len(pattern):
        c = pattern[i]
        if c.isalpha():
            j = i
            while j < len(pattern) and pattern[j] == c:
                j += 1
            out += FIELDS[pattern[i:j]]
            i = j
        else:
            out += re.escape(c)
            i += 1
    return re.compile(out)


def read(text, pattern):
    """(naive local datetime, offset or None) or None"""
    m = pattern_regex(pattern).fullmatch(text)
    if not m:
        return None
    g = m.groupdict()
    month = MONTHS.index(g['mon']) + 1 if g.get('mon') else int(g['M'])
    if g.get('h'):
        hour = int(g['h']) % 12 + (12 if g['a'] == 'PM' else 0)
    else:
        hour = int(g['H'])
    try:
        t = datetime(int(g['y']), month, int(g['d']), hour, int(g['m']), int(g.get('s') or 0))
    except ValueError:
        return None
    if g.get('E') and DAYS[t.weekday()] != g['E']:
        return None
    off = None
    if g.get('off'):
        o = g['off']
        off = (1 if o[0] == '+' else -1) * timedelta(hours=int(o[1:3]), minutes=int(o[3:5]))
    return t, off


def candidates(local, z):
    """instants (UTC) the local time can mean in z, in order: [] for a gap"""
    out = []
    for fold in (0, 1):
        u = local.replace(tzinfo=z, fold=fold).astimezone(UTC)
        if u.astimezone(z).replace(tzinfo=None) == local and u not in out:
            out.append(u)
    return sorted(out)


# --- printing as Dewy does -------------------------------------------------------
def duration(td):
    ns = (td.days * 86400 + td.seconds) * 10**9 + td.microseconds * 1000
    if ns == 0:
        return '0s'
    for unit, size in (('hour', 3600 * 10**9), ('minute', 60 * 10**9), ('s', 10**9), ('ms', 10**6), ('us', 10**3)):
        if ns % size == 0:
            return f'{ns // size}{unit}'
    return f'{ns}ns'


def offset(t):
    o = t.utcoffset()
    sign = '-' if o < timedelta(0) else '+'
    mins = abs(int(o.total_seconds())) // 60
    return f'{sign}{mins // 60:02d}:{mins % 60:02d}'


def iso_local(t):
    return t.strftime('%Y-%m-%dT%H:%M:%S')


def twelve(t):
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def main():
    opts = dict(view='UTC', since=None, until=None, quiet=timedelta(hours=1))
    for word in command_line():
        name, value = word.split('=')
        if name == 'view':
            opts['view'] = value
        elif name == 'since':
            opts['since'] = datetime.fromisoformat(value.replace('Z', '+00:00'))
        elif name == 'until':
            when, where = value.split('@')
            opts['until'] = datetime.fromisoformat(when).replace(tzinfo=ZoneInfo(where)).astimezone(UTC)
        elif name == 'quiet':
            n = re.fullmatch(r'(\d+)(min|s|h)', value)
            opts['quiet'] = timedelta(seconds=int(n.group(1)) * {'s': 1, 'min': 60, 'h': 3600}[n.group(2)])
    view = ZoneInfo(opts['view'])
    out = []
    sources, seen, entries, skipped = {}, {}, [], 0
    for n, raw in enumerate((HERE / 'stdin.txt').read_text().split('\n'), 1):
        line = raw.strip()
        if line == '' or line.startswith('#'):
            continue
        if line.startswith('source '):
            w = line.split()
            if len(w) < 4:
                out.append(f'line {n}: expected source NAME ZONE|- PATTERN')
                continue
            z = None
            if w[2] != '-':
                z = zone(w[2])
                if z is None:
                    out.append(f"line {n}: unknown zone '{w[2]}'")
                    continue
            sources[w[1]] = dict(name=w[1], zone=z, zone_name=w[2], pattern=' '.join(w[3:]))
            seen[w[1]] = dict(lines=0, resolved=0, first=None, last=None)
            continue
        parts = [p.strip() for p in line.split('|')]
        if len(parts) != 3:
            out.append(f'line {n}: expected SOURCE | TIME | MESSAGE')
            continue
        if parts[2] == '':
            out.append(f'line {n}: empty message')
            continue
        src = sources.get(parts[0])
        if src is None:
            out.append(f"line {n}: unknown source '{parts[0]}'")
            continue
        mine = seen[src['name']]
        got = read(parts[1], src['pattern'])
        if got is None:
            out.append(f"line {n}: {src['name']}: '{parts[1]}' does not match '{src['pattern']}'")
            continue
        local, off = got
        if src['zone'] is None:
            at, readings = (local - off).replace(tzinfo=UTC), 1
        else:
            cands = candidates(local, src['zone'])
            if not cands:
                out.append(f"line {n}: {src['name']}: {iso_local(local)} never happened in {src['zone_name']}")
                continue
            later = [c for c in cands if mine['last'] is None or c >= mine['last']]
            if not later:
                out.append(f"line {n}: {src['name']}: {iso_local(local)} goes back in time")
                continue
            at, readings = later[0], len(cands)
            if readings > 1:
                mine['resolved'] += 1
                shown = at.astimezone(src['zone'])
                out.append(f"line {n}: {src['name']}: '{parts[1]}' repeats in {src['zone_name']}, read as {shown.strftime('%H:%M:%S')} {offset(shown)}")
        mine['lines'] += 1
        if mine['first'] is None:
            mine['first'] = at
        mine['last'] = at
        if (opts['since'] and at < opts['since']) or (opts['until'] and at >= opts['until']):
            skipped += 1
            continue
        entries.append(dict(at=at, source=src['name'], message=parts[2], order=len(entries)))

    entries.sort(key=lambda e: (e['at'], e['order']))
    out.append(f"{len(entries)} lines shown in {opts['view']}, {skipped} outside the window")
    day = previous = None
    for e in entries:
        shown = e['at'].astimezone(view)
        if previous is not None and e['at'] - previous > opts['quiet']:
            start = previous.astimezone(view)
            out.append(f"  -- quiet for {duration(e['at'] - previous)}, {start.strftime('%H:%M')} to {shown.strftime('%H:%M')}")
        if day is None or shown.date() != day:
            day = shown.date()
            out.append(f"{shown.strftime('%A')} {shown.day} {shown.strftime('%B %Y')} ({offset(shown)})")
        out.append(f"  {shown.strftime('%H:%M:%S')}  {e['source']:<6}  {e['message']}")
        previous = e['at']

    per_hour = {}
    for e in entries:
        shown = e['at'].astimezone(view)
        hour = f"{DAYS[shown.weekday()]} {shown.hour:02d}:00"
        per_hour[hour] = per_hour.get(hour, 0) + 1
    busiest = ''
    for hour, count in per_hour.items():
        if busiest == '' or count > per_hour[busiest]:
            busiest = hour
    if busiest:
        out.append(f'busiest hour: {busiest} with {per_hour[busiest]} lines')

    out.append('spans:')
    started = {}
    for e in entries:
        if e['message'].endswith(' started'):
            started[e['message'][:-8]] = e
        elif e['message'].endswith(' finished'):
            what = e['message'][:-9]
            if what not in started:
                out.append(f'  {what}: finished with no start')
                continue
            began = started.pop(what)
            took = e['at'] - began['at']
            note = f" (longer than {duration(opts['quiet'])})" if took > opts['quiet'] else ''
            out.append(f"  {what}: {duration(took)}, {twelve(began['at'].astimezone(view))} to {twelve(e['at'].astimezone(view))}{note}")
    for what, e in started.items():
        out.append(f"  {what}: started {e['at'].strftime('%H:%M')}Z, still running")

    out.append('sources:')
    for name, s in seen.items():
        if s['first'] is None:
            out.append(f'  {name:<6} no lines')
            continue
        last = s['last']
        out.append(f"  {name:<6} {s['lines']} lines over {duration(last - s['first'])}, {s['resolved']} repeated times resolved, last {DAYS[last.weekday()]} {last.strftime('%H:%M:%S')}Z")
    text = '\n'.join(out) + '\n'
    if '--write' in sys.argv:
        (HERE / 'expected.out').write_text(text)
    elif (HERE / 'expected.out').read_text() != text:
        sys.exit('expected.out differs from the oracle')
    else:
        print('ok')


main()
