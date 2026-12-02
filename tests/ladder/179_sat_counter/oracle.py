"""Enumerate every truth assignment, independently of the Dewy clause solver."""
from itertools import product
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).parent


def report(line, limit):
    fields = line.split(':')
    if len(fields) != 3:
        return 'invalid model: expected name : features : clauses'
    label, features, rules = (part.strip() for part in fields)
    names = features.split()
    prefix = f'{label}: '
    if len(names) > limit:
        return prefix + f'over the {limit}-feature limit'
    positions = {}
    for i, name in enumerate(names):
        if not re.fullmatch(r'[a-z][a-z0-9_]*', name):
            return prefix + f'invalid feature {name}'
        if name in positions:
            return prefix + f'feature {name} declared twice'
        positions[name] = i

    clauses = []
    for ordinal, clause in enumerate(rules.split(';') if rules else [], 1):
        if not clause.strip():
            return prefix + f'clause {ordinal} is blank; use -'
        terms = []
        for token in ([] if clause.strip() == '-' else clause.split()):
            name = token.removeprefix('!')
            if name not in positions:
                return prefix + f'unknown feature {name} in clause {ordinal}'
            terms.append((positions[name], name == token))
        clauses.append(terms)

    count, first = 0, ''
    for bits in product((False, True), repeat=len(names)):
        if all(any(bits[i] == value for i, value in clause) for clause in clauses):
            if not count:
                first = ' '.join(n for n, bit in zip(names, bits) if bit) or '(none)'
            count += 1
    return prefix + (f'{count} configurations; first enabled: {first}' if count else 'unsatisfiable')


def run(text, args):
    limit = 12
    lines = []
    for arg in args:
        if (m := re.fullmatch(r'limit=([+-]?[0-9]+)', arg)) and 0 <= int(m[1]) <= 20:
            limit = int(m[1])
        else:
            lines.append(f'ignored `{arg}`')
    lines.extend(report(line, limit) for line in text.splitlines()
                 if line.strip() and not line.lstrip().startswith('#'))
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
