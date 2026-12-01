"""Independent PNG writer and walker over zlib's checksums; run with --write to refresh the
sample files and expected.out."""
from pathlib import Path
import json
import struct
import sys
import zlib

HERE = Path(__file__).parent
SIGNATURE = b'\x89PNG\r\n\x1a\n'
SHADES = ' .:-=+*#%@'


def chunk(kind, data, damage=False):
    crc = zlib.crc32(kind + data)
    if damage:
        crc ^= 1
    return struct.pack('>I', len(data)) + kind + data + struct.pack('>I', crc)


def paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    return b if pb <= pc else c


def predict(kind, a, b, c):
    return [0, a, b, (a + b) // 2, paeth(a, b, c)][kind]


def pixel(px, w, x, y):
    return px[y * w + x] if x >= 0 and y >= 0 else 0


def filtered(px, w, h, kind_of):
    out = bytearray()
    for y in range(h):
        kind = kind_of(y)
        out.append(kind)
        for x in range(w):
            guess = predict(kind, pixel(px, w, x - 1, y), pixel(px, w, x, y - 1), pixel(px, w, x - 1, y - 1))
            out.append((px[y * w + x] - guess) % 256)
    return bytes(out)


def stored(data, block):
    out = bytearray(b'\x78\x01')
    start = 0
    while True:
        stop = min(start + block, len(data))
        n = stop - start
        out.append(1 if stop == len(data) else 0)
        out += struct.pack('<HH', n, 65535 - n) + data[start:stop]
        start = stop
        if start >= len(data):
            break
    return bytes(out + struct.pack('>I', zlib.adler32(data)))


def header(w, h):
    return struct.pack('>II', w, h) + bytes([8, 0, 0, 0, 0])


def pattern():
    w, h = 24, 10
    return w, h, [(x * x + 3 * x * y + 7 * y) % 256 for y in range(h) for x in range(w)]


def encode_pattern():
    w, h, px = pattern()
    stream = stored(filtered(px, w, h, lambda y: y % 5), 100)
    out = SIGNATURE + chunk(b'IHDR', header(w, h)) + chunk(b'tEXt', b'Comment\0a pattern from Dewy')
    for i in range(0, len(stream), 64):
        out += chunk(b'IDAT', stream[i:i + 64])
    return out + chunk(b'IEND', b'')


def samples():
    w, h = 12, 6
    px = [(x * 21 + y * 43 + (x * y) % 7 * 9) % 256 for y in range(h) for x in range(w)]
    rows = filtered(px, w, h, lambda y: (y * 2) % 5)
    z = zlib.compress(rows, 0)
    def png(stream, damage_idat=False):
        half = len(stream) // 2
        return (SIGNATURE + chunk(b'IHDR', header(w, h)) + chunk(b'tEXt', b'Title\0sample')
                + chunk(b'tEXt', b'Comment\0damaged', damage=True) + chunk(b'zzZz', b'\1\2\3')
                + chunk(b'IDAT', stream[:half]) + chunk(b'IDAT', stream[half:], damage=damage_idat)
                + chunk(b'IEND', b''))
    return {'sample.png': png(z), 'broken.png': png(z, damage_idat=True),
            'deflated.png': png(zlib.compress(rows, 9))}


def inflate_stored(z, out):
    if len(z) < 6 or (z[0] * 256 + z[1]) % 31 or z[0] % 16 != 8:
        return 'not a zlib stream'
    data, blocks, at = bytearray(), 0, 2
    while True:
        if at + 5 > len(z):
            return 'the zlib stream ends inside a block header'
        head = z[at]
        if (head >> 1) & 3:
            return f'block {blocks + 1} is compressed; only stored blocks are read'
        n, check = struct.unpack('<HH', z[at + 1:at + 5])
        if n + check != 65535:
            return f"block {blocks + 1}'s length and its complement disagree"
        if at + 5 + n > len(z):
            return f'block {blocks + 1} runs past the stream'
        data += z[at + 5:at + 5 + n]
        at += 5 + n
        blocks += 1
        if head & 1:
            break
    if at + 4 > len(z):
        return 'the zlib stream has no checksum'
    total = struct.unpack('>I', z[at:at + 4])[0]
    if total != zlib.adler32(bytes(data)):
        return f'Adler-32 {total} but the data gives {zlib.adler32(bytes(data))}'
    out.append(f'  zlib: {blocks} stored blocks, {len(data)} bytes, adler32 {total}')
    return bytes(data)


def decode(b, out):
    """the pixels as (w, h, list), or an error message"""
    if b[:8] != SIGNATURE:
        return 'no PNG signature'
    at, idat, head = 8, b'', b''
    while True:
        if at + 4 > len(b):
            return f'the file ends inside a chunk at {at}'
        n = struct.unpack('>I', b[at:at + 4])[0]
        if at + 12 + n > len(b):
            return f'chunk at {at} runs past the end'
        kind = b[at + 4:at + 8].decode()
        body = b[at + 4:at + 8 + n]
        ok = struct.unpack('>I', b[at + 8 + n:at + 12 + n])[0] == zlib.crc32(body)
        critical = not body[0] & 32
        out.append(f"  {kind} {n:>4} bytes crc {'ok' if ok else 'BAD'}{'' if critical else ' (ancillary)'}")
        at += 12 + n
        if not ok:
            if critical:
                return f'critical chunk {kind} is damaged'
            continue
        data = body[4:]
        if kind == 'IHDR':
            head = data
        elif kind == 'IDAT':
            idat += data
        elif kind == 'tEXt' and 0 in data:
            key, _, text = data.partition(b'\0')
            out.append(f'    {key.decode()}: {text.decode()}')
        elif kind == 'IEND':
            break
    if len(head) != 13:
        return 'no IHDR'
    w, h = struct.unpack('>II', head[:8])
    out.append(f'  {w}x{h}, 8-bit grey, {len(idat)} bytes of IDAT')
    raw = inflate_stored(idat, out)
    if isinstance(raw, str):
        return raw
    if len(raw) != h * (w + 1):
        return f'{len(raw)} bytes of rows, not {h * (w + 1)}'
    px, kinds = [0] * (w * h), []
    for y in range(h):
        kind = raw[y * (w + 1)]
        kinds.append(kind)
        for x in range(w):
            guess = predict(kind, pixel(px, w, x - 1, y), pixel(px, w, x, y - 1), pixel(px, w, x - 1, y - 1))
            px[y * w + x] = (raw[y * (w + 1) + 1 + x] + guess) % 256
    out.append(f"  filters {' '.join(map(str, kinds))}")
    return (w, h, px)


def show(img, out):
    w, h, px = img
    for y in range(h):
        out.append('  |' + ''.join(SHADES[px[y * w + x] * 10 // 256] for x in range(w)) + '|')
    out.append(f'  pixel sum {sum(px)}, crc32 {zlib.crc32(bytes(px))}')


def run(files):
    out = []
    data = encode_pattern()
    out.append(f'pattern.png: {len(data)} bytes, crc32 of the file {zlib.crc32(data)}')
    img = decode(data, out)
    show(img, out)
    out.append(f"  round trip {'exact' if img[2] == pattern()[2] else 'DIFFERS'}")
    for name, b in files:
        out.append('')
        out.append(f'{name}:')
        got = decode(b, out)
        if isinstance(got, str):
            out.append(f'  error: {got}')
        else:
            show(got, out)
    return '\n'.join(out) + '\n'


def main():
    argv = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    made = samples()
    if '--write' in sys.argv:
        for name, b in made.items():
            (HERE / name).write_bytes(b)
    files = []
    for arg in argv:
        name = Path(arg).name
        assert (HERE / name).read_bytes() == made[name], f'{name} is stale'
        files.append((name, made[name]))
    got = run(files)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(got, encoding='utf-8')
    elif target.read_text(encoding='utf-8') != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
