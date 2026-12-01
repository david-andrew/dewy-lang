"""Independent bytecode assembler, verifier and interpreter; run with --write to refresh expected.out."""
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent
OPS = {'push': 0x01, 'load': 0x02, 'store': 0x03, 'add': 0x10, 'sub': 0x11, 'mul': 0x12, 'div': 0x13,
       'mod': 0x14, 'neg': 0x15, 'lt': 0x20, 'eq': 0x21, 'jmp': 0x30, 'jz': 0x31, 'call': 0x40,
       'ret': 0x41, 'print': 0x50, 'dup': 0x51, 'pop': 0x52, 'swap': 0x53}
SIZES = {0x01: 4, 0x02: 1, 0x03: 1, 0x40: 1, 0x30: 2, 0x31: 2}
for op in (0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x20, 0x21, 0x41, 0x50, 0x51, 0x52, 0x53):
    SIZES[op] = 0
MAX_STACK, MAX_DEPTH = 16, 64
LO, HI = -2 ** 63, 2 ** 63 - 1


def as_int(text):
    return int(text) if re.fullmatch(r'[+-]?\d+', text) else None


class Func:
    def __init__(self, name):
        self.name, self.args, self.locals, self.code, self.defined = name, 0, 0, [], False


class Trap(Exception):
    pass


def effect(op, funcs, callee):
    if op in (0x01, 0x02):
        return 0, 1
    if op in (0x03, 0x31, 0x50, 0x52):
        return 1, 0
    if op == 0x15:
        return 1, 1
    if op == 0x51:
        return 1, 2
    if op == 0x53:
        return 2, 2
    if op == 0x30:
        return 0, 0
    if op == 0x41:
        return 1, 0
    if op == 0x40:
        return (funcs[callee].args if callee < len(funcs) else 0), 1
    return 2, 1


def read16(code, at):
    if at < 0 or at >= len(code) - 1:
        return 0
    return code[at] + 256 * code[at + 1]


def read32(code, at):
    if at < 0 or at >= len(code) - 3:
        return 0
    u = read16(code, at) + 65536 * read16(code, at + 2)
    return u - 2 ** 32 if u >= 2 ** 31 else u


def assemble(words, labels, funcs, index):
    if words[0] not in OPS:
        return f'unknown instruction `{words[0]}`'
    op = OPS[words[0]]
    size = SIZES[op]
    if size == 0:
        return f'`{words[0]}` takes no operand' if len(words) != 1 else [op]
    if len(words) != 2:
        return f'`{words[0]}` takes one operand'
    text = words[1]
    if op in (0x30, 0x31):
        if text not in labels:
            return f'no label `{text}`'
        value = labels[text]
    elif op == 0x40:
        if text not in index:
            index[text] = len(funcs)
            funcs.append(Func(text))
        value = index[text]
    else:
        value = as_int(text)
        if value is None:
            return f'`{text}` is not a number'
    limit = 2 ** 31 if size == 4 else 2 ** (8 * size)
    low = -limit if size == 4 else 0
    if not low <= value < limit:
        return f'`{text}` does not fit {size} bytes'
    u = value % 2 ** 32
    return [op] + [u // 2 ** (8 * i) % 256 for i in range(size)]


def starts(code):
    out, at = [], 0
    while at < len(code):
        op = code[at]
        if op not in SIZES:
            return f'byte {at}: unknown opcode {op:02x}'
        if at + SIZES[op] >= len(code):
            return f'byte {at}: operand runs past the end'
        out.append(at)
        at += 1 + SIZES[op]
    return out


def verify(funcs, f):
    if not f.defined:
        return f'{f.name} is not defined'
    code = f.code
    st = starts(code)
    if isinstance(st, str):
        return st
    height, todo, deepest = {0: 0}, [0], 0
    while todo:
        at = todo.pop()
        h = height.get(at, 0)
        if at >= len(code):
            return f'byte {at}: execution runs off the end'
        op = code[at]
        size = SIZES[op]
        callee = code[at + 1] if at + 1 < len(code) else 0
        if op in (0x02, 0x03) and callee >= f.locals:
            return f'byte {at}: local {callee} of {f.locals}'
        if op == 0x40 and (callee >= len(funcs) or not funcs[callee].defined):
            name = funcs[callee].name if callee < len(funcs) else '?'
            return f'byte {at}: call to undefined {name}'
        taken, given = effect(op, funcs, callee)
        if h < taken:
            return f'byte {at}: stack underflow ({h} < {taken})'
        after = h - taken + given
        if after > MAX_STACK:
            return f'byte {at}: stack deeper than {MAX_STACK}'
        deepest = max(deepest, after)
        if op == 0x41:
            if h != 1:
                return f'byte {at}: ret with {h} values'
            continue
        nxt = []
        if op in (0x30, 0x31):
            target = read16(code, at + 1)
            if target not in st:
                return f'byte {at}: jump to {target}, not an instruction'
            nxt.append(target)
        if op != 0x30:
            nxt.append(at + 1 + size)
        for n in nxt:
            if n not in height:
                height[n] = after
                todo.append(n)
            elif height[n] != after:
                return f'byte {n}: stack height {height[n]} or {after}'
    return deepest


class Vm:
    def __init__(self, fuel):
        self.fuel, self.depth, self.printed = fuel, 0, []


def execute(funcs, fi, args, vm):
    f = funcs[fi]
    if vm.depth >= MAX_DEPTH:
        raise Trap(f'calls deeper than {MAX_DEPTH} in {f.name}')
    vm.depth += 1
    local = [0] * max(f.locals, len(args))
    local[:len(args)] = args
    stack, at, code = [], 0, f.code
    while 0 <= at < len(code):
        if vm.fuel <= 0:
            raise Trap(f'out of fuel in {f.name} at byte {at}')
        vm.fuel -= 1
        op = code[at]
        arg = code[at + 1] if at + 1 < len(code) else 0
        here = at
        at += 1 + SIZES[op]
        if op == 0x01:
            stack.append(read32(code, here + 1))
        elif op == 0x02:
            stack.append(local[arg] if arg < len(local) else 0)
        elif op == 0x30:
            at = read16(code, here + 1)
        elif op == 0x40:
            callee = funcs[arg]
            passed = stack[len(stack) - callee.args:]
            del stack[len(stack) - callee.args:]
            stack.append(execute(funcs, arg, passed, vm))
        else:
            b = stack.pop()
            if op == 0x03:
                local[arg] = b
            elif op == 0x31:
                if b == 0:
                    at = read16(code, here + 1)
            elif op == 0x41:
                vm.depth -= 1
                return b
            elif op == 0x50:
                vm.printed.append(str(b))
            elif op == 0x52:
                pass
            elif op == 0x15:
                if b == LO:
                    raise Trap(f'overflow in {f.name} at byte {here}')
                stack.append(-b)
            elif op == 0x51:
                stack += [b, b]
            else:
                a = stack.pop()
                if op == 0x53:
                    stack += [b, a]
                    continue
                if op in (0x13, 0x14) and b == 0:
                    raise Trap(f'division by zero in {f.name} at byte {here}')
                exact = {0x10: lambda: a + b, 0x11: lambda: a - b, 0x12: lambda: a * b,
                         0x13: lambda: a // b, 0x14: lambda: a % b,
                         0x20: lambda: int(a < b), 0x21: lambda: int(a == b)}[op]()
                if not LO <= exact <= HI:
                    raise Trap(f'overflow in {f.name} at byte {here}')
                stack.append(exact)
    raise Trap(f'{f.name} ran off its code')


def run(text, argv):
    out = []
    fuel = 10000
    for arg in argv:
        name, _, value = arg.partition('=')
        n = as_int(value)
        if name == 'fuel' and n is not None and 1 <= n <= 1000000:
            fuel = n
        else:
            out.append(f'ignored `{arg}`')
    funcs, index, current, body = [], {}, -1, []
    for lineno, raw in enumerate(text.splitlines(), 1):
        w = raw.split()
        if not w or w[0].startswith('#'):
            continue
        if current >= 0 and w[0] != 'end':
            body.append((lineno, w))
            continue
        verb = w[0]
        if verb == 'func' and len(w) == 4:
            args, locs = as_int(w[2]), as_int(w[3])
            args = -1 if args is None else args
            locs = -1 if locs is None else locs
            if args < 0 or locs < args or locs > 255:
                out.append(f'line {lineno}: expected `func NAME ARGS LOCALS` with ARGS <= LOCALS <= 255')
                continue
            if w[1] not in index:
                index[w[1]] = len(funcs)
                funcs.append(Func(w[1]))
            current = index[w[1]]
            funcs[current].args, funcs[current].locals = args, locs
            body = []
        elif verb == 'end' and current >= 0:
            labels, at = {}, 0
            for _, words in body:
                if words[0].endswith(':'):
                    labels[words[0][:-1]] = at
                else:
                    at += 1 + SIZES.get(OPS.get(words[0], 0), 0)
            code, bad = [], False
            for line, words in body:
                if words[0].endswith(':'):
                    continue
                got = assemble(words, labels, funcs, index)
                if isinstance(got, str):
                    out.append(f'line {line}: {got}')
                    bad = True
                else:
                    code += got
            if not bad:
                funcs[current].code, funcs[current].defined = code, True
                out.append(f'{funcs[current].name}: {len(code)} bytes')
            current = -1
        elif verb == 'verify' and len(w) == 2:
            if w[1] not in index:
                out.append(f'line {lineno}: no function {w[1]}')
                continue
            f = funcs[index[w[1]]]
            got = verify(funcs, f)
            out.append(f'verify {f.name}: ' + (got if isinstance(got, str) else f'ok, stack up to {got}'))
        elif verb == 'run' and len(w) >= 2:
            if w[1] not in index:
                out.append(f'line {lineno}: no function {w[1]}')
                continue
            fi = index[w[1]]
            f = funcs[fi]
            args = [as_int(a) for a in w[2:]]
            if len(args) != f.args or any(a is None or not LO <= a <= HI for a in args):
                out.append(f'line {lineno}: {f.name} takes {f.args} numbers')
                continue
            problem, seen, todo = '', {fi}, [fi]
            while not problem and todo:
                g = funcs[todo.pop()]
                got = verify(funcs, g)
                if isinstance(got, str):
                    problem = got if g.name == f.name else f'{g.name}: {got}'
                    continue
                for at in starts(g.code):
                    callee = g.code[at + 1] if at + 1 < len(g.code) else 0
                    if g.code[at] == 0x40 and callee not in seen:
                        seen.add(callee)
                        todo.append(callee)
            query = ' '.join(w[1:])
            if problem:
                out.append(f'run {query}: refused, {problem}')
                continue
            vm = Vm(fuel)
            shown = f" printing {' '.join(vm.printed)}" if False else ''
            try:
                v = execute(funcs, fi, args, vm)
                shown = f" printing {' '.join(vm.printed)}" if vm.printed else ''
                out.append(f'run {query}: {v}{shown} ({fuel - vm.fuel} steps)')
            except Trap as t:
                shown = f" printing {' '.join(vm.printed)}" if vm.printed else ''
                out.append(f'run {query}: trap: {t}{shown}')
        elif verb == 'patch' and len(w) == 4:
            fi = index.get(w[1], -1)
            at, v = as_int(w[2]), as_int(w[3])
            at = -1 if at is None else at
            v = -1 if v is None else v
            if fi < 0 or not 0 <= at < len(funcs[fi].code) or not 0 <= v <= 255:
                out.append(f'line {lineno}: expected `patch NAME BYTE VALUE` within the code')
                continue
            funcs[fi].code[at] = v
            out.append(f'patched {w[1]} byte {at} to {v:02x}')
        elif verb == 'dump' and len(w) == 2:
            if w[1] not in index:
                out.append(f'line {lineno}: no function {w[1]}')
                continue
            f = funcs[index[w[1]]]
            out.append(f"{f.name}: {' '.join(f'{b:02x}' for b in f.code)}")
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
