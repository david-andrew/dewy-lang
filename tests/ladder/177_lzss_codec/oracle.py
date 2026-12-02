"""The same LZSS codec in Python over the same requests; run with --write to refresh expected.out."""
from pathlib import Path
import sys

HERE = Path(__file__).parent
MIN_MATCH, MAX_MATCH, HASH_SIZE = 3, 18, 4096


def hash3(text, at):
    def get(i):
        return text[i] if 0 <= i < len(text) else 0
    return ((get(at) << 8) + (get(at + 1) << 4) + get(at + 2)) % HASH_SIZE


class Chains:
    def __init__(self, n):
        self.head = [-1] * HASH_SIZE
        self.prev = [-1] * n

    def remember(self, text, at):
        if at < 0 or at + MIN_MATCH > len(text) or at >= len(self.prev):
            return
        h = hash3(text, at)
        self.prev[at] = self.head[h]
        self.head[h] = at


def longest(c, text, at, window, chain):
    best = (0, 0)
    candidate = c.head[hash3(text, at)]
    steps = 0
    while candidate >= 0 and steps < chain:
        distance = at - candidate
        if distance < 1 or distance > window:
            break
        length = 0
        while length < MAX_MATCH and at + length < len(text) and text[candidate + length] == text[at + length]:
            length += 1
        if length > best[1]:
            best = (distance, length)
        if length == MAX_MATCH:
            break
        candidate = c.prev[candidate]
        steps += 1
    return (0, 0) if best[1] < MIN_MATCH else best


def tokens(text, window, deferred, chain):
    c = Chains(len(text))
    out = []
    at = 0
    while at < len(text):
        found = longest(c, text, at, window, chain)
        if deferred and 0 < found[1] < MAX_MATCH and at + 1 < len(text):
            c.remember(text, at)
            nxt = longest(c, text, at + 1, window, chain)
            if nxt[1] > found[1]:
                out.append((0, 0, text[at]))
                at += 1
                continue
            for k in range(at + 1, at + found[1]):
                c.remember(text, k)
            out.append((found[0], found[1], 0))
            at += found[1]
            continue
        if found[1] == 0:
            out.append((0, 0, text[at]))
            c.remember(text, at)
            at += 1
        else:
            for k in range(at, at + found[1]):
                c.remember(text, k)
            out.append((found[0], found[1], 0))
            at += found[1]
    return out


def pack(text, toks):
    n = len(text)
    out = bytearray(n.to_bytes(4, 'little'))
    for group in range(0, len(toks), 8):
        flags = 0
        body = bytearray()
        for bit, (distance, length, byte) in enumerate(toks[group:group + 8]):
            if length == 0:
                body.append(byte)
            else:
                flags |= 1 << bit
                word = (distance - 1) * 16 + (length - MIN_MATCH)
                body += bytes([word // 256 % 256, word % 256])
        out.append(flags)
        out += body
    return bytes(out)


class Broken(Exception):
    pass


def unpack(stream):
    if len(stream) < 4:
        raise Broken('missing the length header')
    n = int.from_bytes(stream[:4], 'little')
    out = bytearray()
    at = 4
    while at < len(stream) and len(out) < n:
        flags = stream[at]
        at += 1
        for bit in range(8):
            if len(out) >= n:
                break
            if not flags & (1 << bit):
                if at >= len(stream):
                    raise Broken('stream ends inside a group')
                out.append(stream[at])
                at += 1
                continue
            if at + 1 >= len(stream):
                raise Broken('stream ends inside a match')
            high, low = stream[at], stream[at + 1]
            at += 2
            distance = (high * 256 + low) // 16 + 1
            length = low % 16 + MIN_MATCH
            if distance > len(out):
                raise Broken(f'a match reaches {distance - len(out)} bytes before the start')
            for _ in range(length):
                out.append(out[len(out) - distance])
    if len(out) != n:
        raise Broken(f'decoded {len(out)} bytes, the header says {n}')
    if at != len(stream):
        raise Broken(f'{len(stream) - at} bytes after the end')
    return bytes(out)


def checksum(data):
    h = 2166136261
    for b in data:
        h = ((h ^ b) * 16777619) % 2 ** 32
    return h.to_bytes(4, 'big').hex()


def shown(t):
    distance, length, b = t
    if length:
        return f'<{distance},{length}>'
    if 32 < b < 127 and b != 92:
        return chr(b)
    return '_' if b == 32 else f'\\x{b:02x}'


def report(out, label, text, settings):
    toks = tokens(text, *settings)
    stream = pack(text, toks)
    matches = sum(1 for t in toks if t[1])
    copied = sum(t[1] for t in toks)
    longest_run = max([0] + [t[1] for t in toks])
    more = ' ...' if len(toks) > 24 else ''
    out.append(f'{label}: {len(text)} -> {len(stream)} bytes, {len(toks)} tokens ({len(toks) - matches} literals, '
               f'{matches} matches copying {copied}), longest {longest_run}, fnv {checksum(stream)}')
    out.append('  ' + ' '.join(shown(t) for t in toks[:24]) + more)
    if len(stream) <= 48:
        out.append(f'  stream {stream.hex()}')
    try:
        back = unpack(stream)
        out.append(f'  round trip {"ok" if back == text else "MISMATCH"}')
    except Broken as e:
        out.append(f'  round trip broken: {e}')


def from_hex(word):
    word = word.lower()
    if len(word) % 2 or any(c not in '0123456789abcdef' for c in word):
        return None
    return bytes.fromhex(word)


def run(text, argv):
    out = []
    window, deferred, chain = 4096, True, 64
    for arg in argv:
        parts = arg.split('=')
        value = parts[1] if len(parts) > 1 else ''
        try:
            n = int(value)
        except ValueError:
            n = -1
        if parts[0] == 'window' and 16 <= n <= 4096:
            window = n
        elif parts[0] == 'chain' and 1 <= n <= 4096:
            chain = n
        elif parts[0] == 'lazy' and value in ('yes', 'no'):
            deferred = value == 'yes'
        else:
            out.append(f'ignored `{arg}`')
    settings = (window, deferred, chain)
    for at, line in enumerate(text.split('\n'), 1):
        if not line or line.startswith('#'):
            continue
        verb = line.split(' ')[0]
        rest = line[len(verb) + 1:]
        if verb == 'pack':
            report(out, f'pack "{rest}"', rest.encode(), settings)
        elif verb == 'repeat':
            count = rest.split(' ')[0]
            body = rest[len(count) + 1:]
            try:
                n = int(count)
            except ValueError:
                n = -1
            if n < 1 or n > 10000:
                out.append(f'line {at}: bad count `{count}`')
                continue
            report(out, f'repeat {n} "{body}"', body.encode() * n, settings)
        elif verb == 'unpack':
            stream = from_hex(rest)
            if stream is None:
                out.append(f'line {at}: bad hex')
                continue
            try:
                data = unpack(stream)
                try:
                    shown_text = data.decode()
                except UnicodeDecodeError:
                    shown_text = '(not UTF-8)'
                out.append(f'unpack {rest}: "{shown_text}"')
            except Broken as e:
                out.append(f'unpack {rest}: broken, {e}')
        else:
            out.append(f'line {at}: unknown request `{verb}`')
    return '\n'.join(out) + '\n'


ARGS = ['window=1024', 'chain=32']


def main():
    got = run((HERE / 'stdin.txt').read_text(), ARGS)
    path = HERE / 'expected.out'
    if '--write' in sys.argv:
        path.write_text(got)
    elif path.read_text() != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
