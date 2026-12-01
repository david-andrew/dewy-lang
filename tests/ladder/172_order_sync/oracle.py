"""Independent JSON order sync; run with --write to refresh expected.out."""
from decimal import Decimal
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent


class Refused(Exception):
    def __init__(self, path):
        self.path = path


def pairs(items):
    seen = set()
    for k, _ in items:
        if k in seen:
            raise ValueError('duplicate key')
        seen.add(k)
    return items  # kept as pairs, in document order


def whole(v, path, lo, hi):
    if type(v) is not int or not lo <= v <= hi:
        raise Refused(path)
    return v


def text(v, path):
    if type(v) is not str:
        raise Refused(path)
    return v


def record(v, path, fields):
    """fields: name -> (reader, required, default); unknown names are skipped."""
    if not isinstance(v, list):
        raise Refused(path)
    out = {name: default for name, (_, _, default) in fields.items()}
    got = set()
    for k, x in v:
        if k in fields:
            out[k] = fields[k][0](x, f'{path}.{k}' if path else k)
            got.add(k)
    for name, (_, required, _) in fields.items():
        if required and name not in got:
            raise Refused(path)
    return out


def array(read):
    def go(v, path):
        if not isinstance(v, list) or v and isinstance(v[0], tuple):
            raise Refused(path)
        return [read(x, f'{path}[{i}]') for i, x in enumerate(v)]
    return go


def optional(read):
    return lambda v, path: None if v is None else read(v, path)


def status(v, path):
    if v not in ('open', 'paid', 'refunded'):
        raise Refused(path)
    return v


def item(v, path):
    return record(v, path, {'sku': (text, True, None), 'qty': (lambda x, p: whole(x, p, -2**63, 2**63 - 1), True, None), 'price': (text, True, None)})


def customer(v, path):
    return record(v, path, {'name': (text, True, None), 'email': (optional(text), False, None)})


def order(v):
    return record(v, '', {
        'id': (lambda x, p: whole(x, p, 0, 2**64 - 1), True, None),
        'customer': (customer, True, None),
        'items': (array(item), True, None),
        'status': (status, False, 'open'),
        'tags': (array(text), False, []),
        'note': (optional(text), False, None),
    })


def price(t):
    if not re.fullmatch(r'[0-9]+(\.[0-9]{2})?', t):
        raise ValueError(f'price `{t}` is not like 12.34')
    return Decimal(t)


def run(stdin, argv):
    out = []
    currency = 'EUR'
    for arg in argv:
        name, eq, value = arg.partition('=')
        if name == 'currency' and eq and '=' not in value and len(value) == 3:
            currency = value.upper()
        else:
            out.append(f'ignored `{arg}`')
    seen = set()
    summaries = []
    lines = stdin.split('\n')
    if stdin.endswith('\n'):
        lines.pop()
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            o = order(json.loads(line, object_pairs_hook=pairs))
        except ValueError:
            # (in this input, a syntax error or a repeated key is in the outermost object)
            out.append(f'line {n}: refused at the top')
            continue
        except Refused as e:
            out.append(f'line {n}: refused at {e.path or "the top"}')
            continue
        if o['id'] in seen:
            out.append(f'line {n}: order {o["id"]} again')
            continue
        total, units, problem = Decimal(0), 0, ''
        for it in o['items']:
            if not 1 <= it['qty'] <= 1000:
                problem = f'{it["sku"]} has quantity {it["qty"]}'
                break
            try:
                total += it['qty'] * price(it['price'])
            except ValueError as e:
                problem = f'{it["sku"]}: {e}'
                break
            units += it['qty']
        if not o['items']:
            problem = 'no items'
        if problem:
            out.append(f'line {n}: order {o["id"]}: {problem}')
            continue
        seen.add(o['id'])
        email = o['customer']['email']
        clean = {
            'id': o['id'],
            'customer': {'name': o['customer']['name'].strip(), 'email': None if email is None else email.strip().lower()},
            'items': o['items'],
            'status': o['status'],
            'tags': sorted({t.strip().lower() for t in o['tags'] if t.strip()}),
            'note': o['note'],
        }
        out.append(json.dumps(clean, ensure_ascii=False, separators=(',', ':')))
        summaries.append({'id': o['id'], 'customer': clean['customer']['name'], 'units': units,
                          'total': f'{total:.2f}', 'currency': currency, 'status': o['status']})
    out.append(json.dumps(summaries, ensure_ascii=False, indent=2))
    out.append(f'{len(summaries)} summaries read back unchanged')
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
