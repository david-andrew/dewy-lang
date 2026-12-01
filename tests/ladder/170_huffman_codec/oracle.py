"""Independent canonical Huffman codec; run with --write to refresh expected.out."""
from pathlib import Path
import heapq
import json
import sys

HERE = Path(__file__).parent


def shown(b):
    if 32 < b < 127 and b != 92:
        return chr(b)
    return "' '" if b == 32 else f'\\x{b:02x}'


def lengths(data):
    counts = [0] * 256
    for b in data:
        counts[b] += 1
    heap = []
    made = 0
    for b in range(256):
        if counts[b]:
            heapq.heappush(heap, (counts[b], made, [(b, 0)]))
            made += 1
    while len(heap) >= 2:
        w1, _, l1 = heapq.heappop(heap)
        w2, _, l2 = heapq.heappop(heap)
        heapq.heappush(heap, (w1 + w2, made, [(s, d + 1) for s, d in l1 + l2]))
        made += 1
    if not heap:
        return []
    leaves = sorted(heap[0][2])
    if any(d > 32 for _, d in leaves):
        raise ValueError('codes longer than 32 bits')
    return [(s, max(d, 1)) for s, d in leaves]


def canonical(entries):
    codes = []
    nxt = width = 0
    for s, length in sorted(entries, key=lambda e: (e[1], e[0])):
        nxt <<= length - width
        width = length
        if nxt >= 1 << width:
            raise ValueError(f'codes oversubscribed at length {width}')
        codes.append((s, length, nxt))
        nxt += 1
    if len(codes) > 1 and nxt != 1 << width:
        raise ValueError('codes incomplete')
    if len(codes) == 1 and codes[0][1] != 1:
        raise ValueError('a lone symbol needs a one-bit code')
    return codes


def pack(entries, codes, data):
    table = {s: (length, bits) for s, length, bits in codes}
    bits = ''.join(format(table[b][1], f'0{table[b][0]}b') for b in data)
    out = bytearray(len(entries).to_bytes(2, 'little'))
    for s, length in entries:
        out += bytes([s, length])
    out += len(bits).to_bytes(4, 'little')
    padded = bits + '0' * (-len(bits) % 8)
    out += bytes(int(padded[i:i + 8], 2) for i in range(0, len(padded), 8))
    return bytes(out)


def unpack(data, max_length):
    if len(data) < 2:
        raise ValueError('truncated header')
    count = int.from_bytes(data[:2], 'little')
    if count > 256:
        raise ValueError(f'{count} symbols')
    at = 2
    entries = []
    seen = set()
    for _ in range(count):
        if at + 1 >= len(data):
            raise ValueError('truncated header')
        s, length = data[at], data[at + 1]
        at += 2
        if not 1 <= length <= max_length:
            raise ValueError(f'code length {length} for {shown(s)}')
        if s in seen:
            raise ValueError(f'{shown(s)} listed twice')
        seen.add(s)
        entries.append((s, length))
    if len(data) < at + 4:
        raise ValueError('truncated header')
    n = int.from_bytes(data[at:at + 4], 'little')
    payload = data[at + 4:]
    if n > 8 * len(payload):
        raise ValueError(f'{n} bits but {8 * len(payload)} in the payload')
    if (n + 7) // 8 < len(payload):
        raise ValueError(f'payload longer than {n} bits')
    if count == 0 and n > 0:
        raise ValueError('bits without symbols')
    lookup = {(length, bits): s for s, length, bits in canonical(entries)}
    out = bytearray()
    code = width = 0
    for i in range(8 * len(payload)):
        bit = payload[i // 8] >> (7 - i % 8) & 1
        if i >= n:
            if bit:
                raise ValueError('nonzero padding')
            continue
        code = code * 2 + bit
        width += 1
        if width > 32:
            raise ValueError(f'no code by bit {i}')
        if (width, code) in lookup:
            out.append(lookup[(width, code)])
            code = width = 0
    if width:
        raise ValueError('the stream ends inside a code')
    return bytes(out)


def run(stdin, argv):
    max_length = 15
    out = []
    for arg in argv:
        name, _, value = arg.partition('=')
        if name == 'max_length' and value.lstrip('-').isdigit() and 1 <= int(value) <= 32:
            max_length = int(value)
        else:
            out.append(f'ignored `{arg}`')
    for lineno, line in enumerate(stdin.split('\n')[:-1] if stdin.endswith('\n') else stdin.split('\n'), 1):
        if not line or line.startswith('#'):
            continue
        verb, _, rest = line.partition(' ')
        if verb == 'encode':
            data = rest.encode()
            try:
                entries = lengths(data)
                codes = canonical(entries)
            except ValueError as e:
                out.append(f'line {lineno}: {e}')
                continue
            longest = max((c[1] for c in codes), default=0)
            out.append(f'encode "{rest}": {len(data)} bytes, {len(codes)} symbols, codes up to {longest} bits')
            for s, length, bits in codes:
                out.append(f'  {shown(s)} {format(bits, f"0{length}b")}')
            packed = pack(entries, codes, data)
            out.append(f'  {len(packed)} bytes: {packed.hex()}')
            try:
                back = unpack(packed, max_length)
                out.append(f'  round trip {"ok" if back == data else "MISMATCH"}')
            except ValueError as e:
                out.append(f'  round trip: {e}')
        elif verb == 'decode':
            if len(rest) % 2 or any(c not in '0123456789abcdef' for c in rest):
                out.append(f'line {lineno}: not hex')
                continue
            try:
                text = unpack(bytes.fromhex(rest), max_length)
            except ValueError as e:
                out.append(f'decode: {e}')
                continue
            try:
                shown_text = text.decode('utf-8')
            except UnicodeDecodeError:
                shown_text = '(not UTF-8)'
            out.append(f'decode: "{shown_text}"')
        else:
            out.append(f'line {lineno}: `{line}` not understood')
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
