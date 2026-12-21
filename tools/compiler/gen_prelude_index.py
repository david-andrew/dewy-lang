"""Generate or check the optional prelude index in compiler/prelude.dewy.

Run python3 tools/compiler/gen_prelude_index.py after changing a library.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import reduce
from itertools import pairwise
from operator import and_, or_
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
START = '# BEGIN GENERATED PRELUDE INDEX'
END = '# END GENERATED PRELUDE INDEX'
IDENT = r'[A-Za-z_\x80-\U0010ffff][A-Za-z_0-9\x80-\U0010ffff]*'
TOKEN = re.compile(rf'#[^\n]*|[\t \r]+|\n|[\x27"]|{IDENT}|[^\W_]+|==|=>|[^\s]')
NAME = re.compile(IDENT)
ATTRIBUTE = re.compile(rf'@{IDENT}')
JO_DECL = re.compile(
    rf'(?:const|extern|struct|enum|type)\s+({IDENT})'
    rf'|(?:let\s+)?((?:{IDENT}\s*,\s*)*{IDENT}|\([^\s()]+\))'
    rf'(?:\s*\[[^\n]*?\])?\s*(?:=(?!=|>)|:)'
)
DEWY_DECL = re.compile(rf'(?:(?:let|const)\s+)?({IDENT})\s*(?:=(?!=|>)|:)')
WHEN = re.compile(r'(?:else\s+(?:when|if)\b|when\b|else\s*(?=:))')
TARGET_BITS = {name: 1 << i for i, name in enumerate(('linux', 'windows', 'macos', 'wasm'))}
ALL_TARGETS = sum(TARGET_BITS.values())
TARGET_LITERALS = {f'"{name}"' for name in TARGET_BITS}
TARGET_TEST = re.compile(r'TARGET\s*(==|!=)\s*"([a-z]+)"')
# These modules supply runtime hooks while the rest of the game library is deferred.
LAZY_GAME_MODULES = {'dl.jo', 'gpuarray.jo', 'metal.jo', 'vk.jo'}


def raw_string(source: str, start: int) -> bool:
    return start > 0 and source[start - 1] == 'r' and (
        start == 1 or not re.fullmatch(r'[A-Za-z_0-9\x80-\U0010ffff]', source[start - 2])
    )


def string_end(source: str, start: int, raw: bool, references: set[str]) -> int:
    quote = '"""' if source.startswith('"""', start) else source[start]
    i = start + len(quote)
    while i < len(source):
        if source.startswith(quote, i):
            return i + len(quote)
        if not raw and source[i] == '\\':
            i += 2
            continue
        if not raw and source[i] == '{':
            if source.startswith('{{', i):
                i += 2
                continue
            # A brace alone is also accepted as a one-character string.
            following = source[i + 2:i + 3]
            if (i == start + 1 and source.startswith(quote, i + 1)
                    and not following.isalnum() and following not in ('_', '"', "'")):
                i += 1
                continue
            depth = 1
            i += 1
            while depth:
                token = TOKEN.match(source, i)
                if not token:
                    raise ValueError('unterminated interpolation')
                word = token[0]
                end = token.end()
                if word in ('"', "'"):
                    end = string_end(source, i, raw_string(source, i), references)
                elif word == '{':
                    depth += 1
                elif word == '}':
                    depth -= 1
                elif NAME.fullmatch(word):
                    references.add(word)
                i = end
            continue
        i += 1
    raise ValueError('unterminated string')


def lexical_source(source: str, dewy: bool) -> tuple[str, set[str]]:
    """Blank comments and mask literal text, keeping line and token positions."""
    code = []
    references: set[str] = set()
    i = 0
    while i < len(source):
        token = TOKEN.match(source, i)
        if not token:
            code.append(source[i])
            i += 1
            continue
        word = token[0]
        end = token.end()
        if word in ('"', "'"):
            end = string_end(source, i, raw_string(source, i), references)
            literal = source[i:end]
            code.append(literal if literal in TARGET_LITERALS else re.sub(r'[^\n]', '~', literal))
        elif word.startswith('#'):
            if dewy and word.startswith('#{'):
                depth = 0
                for delimiter in re.finditer(r'#\{|\}#', source[i:]):
                    depth += 1 if delimiter[0] == '#{' else -1
                    if depth == 0:
                        end = i + delimiter.end()
                        break
                else:
                    raise ValueError('unterminated block comment')
            code.append(re.sub(r'[^\n]', ' ', source[i:end]))
        else:
            code.append(word)
            if NAME.fullmatch(word):
                references.add(word)
        i = end
    return ''.join(code), references


def logical_lines(code: str):
    """Fold bracketed continuations while keeping the leading indentation."""
    parts = []
    indent = 0
    depth = 0
    for line in code.splitlines():
        head = line.lstrip()
        if not head:
            continue
        if not parts:
            if head.startswith('~'):
                continue
            indent = len(line[:len(line) - len(head)].expandtabs())
        parts.append(head)
        depth += sum(head.count(c) for c in '([{') - sum(head.count(c) for c in ')]}')
        if depth == 0:
            yield indent, ' '.join(parts)
            parts.clear()


def target_mask(condition: str) -> int | None:
    """Evaluate the TARGET-only comparisons recognized by the Jo scanner."""
    if not condition:
        return ALL_TARGETS
    parts = re.split(r'\s+(and|or)\s+', condition)
    joiners = set(parts[1::2])
    if len(joiners) > 1:
        return None
    masks = []
    for part in parts[::2]:
        match = TARGET_TEST.fullmatch(part)
        if match is None or match[2] not in TARGET_BITS:
            return None
        bit = TARGET_BITS[match[2]]
        masks.append(bit if match[1] == '==' else ALL_TARGETS ^ bit)
    return reduce(or_ if 'or' in joiners else and_, masks)


def declarations(code: str, suffix: str) -> dict[str, int]:
    """Read declarations and their possible targets, including every 'when' arm."""
    names: dict[str, int] = defaultdict(int)
    # Each entry holds the header indentation, body indentation, and active targets.
    branches: list[tuple[int, int, int]] = []
    pending: tuple[int, int] | None = None
    remaining: dict[int, int] = {}
    pattern = JO_DECL if suffix == '.jo' else DEWY_DECL
    for indent, head in logical_lines(code):
        while branches and indent <= branches[-1][0]:
            branches.pop()
        if pending is not None:
            parent, mask = pending
            if indent > parent:
                branches.append((parent, indent, mask))
            pending = None
        if indent != (branches[-1][1] if branches else 0):
            continue
        active = branches[-1][2] if branches else ALL_TARGETS
        while attribute := ATTRIBUTE.match(head):
            head = head[attribute.end():].lstrip()
            if head.startswith('('):
                level = 0
                for i, char in enumerate(head):
                    level += (char == '(') - (char == ')')
                    if level == 0:
                        head = head[i + 1:].lstrip()
                        break
        while branch := WHEN.match(head):
            # The Jo parser accepts a declaration on the same line as a branch header.
            level = 0
            for i, char in enumerate(head):
                if char == ':' and level == 0:
                    if head.startswith('else'):
                        active &= remaining.get(indent, ALL_TARGETS)
                    mask = target_mask(head[branch.end():i].strip())
                    # Either arm of a condition involving other constants may apply.
                    remaining[indent] = active if mask is None else active & ~mask
                    if mask is not None:
                        active &= mask
                    head = head[i + 1:].lstrip()
                    if not head:
                        pending = (indent, active)
                    break
                level += (char in '([{') - (char in ')]}')
            else:
                head = ''
        match = pattern.match(head)
        if match:
            declared = next(group for group in match.groups() if group is not None)
            entries = [declared[1:-1]] if declared.startswith('(') else map(str.strip, declared.split(','))
            for name in entries:
                if name != '_':
                    names[name] |= active
    return names


@dataclass
class Library:
    files: dict[Path, set[str]]
    references: dict[Path, set[str]]
    optional: dict[str, dict[str, set[str]]]
    game_targets: dict[str, dict[str, int]]
    dp_files: list[str]
    scan_files: list[tuple[int, str, bytes]]


def read_library(root: Path, prelude: str) -> Library:
    policy = re.search(r'^std_optional_file=.*\n\s*loop f in \[([^\]]*)\]', prelude, re.MULTILINE)
    if policy is None:
        raise ValueError('cannot read std_optional_file in compiler/prelude.dewy')
    std_files = set(re.findall(r'"([^"]+)"', policy[1]))
    files = {}
    references = {}
    optional: dict[str, dict[str, set[str]]] = {'std': {}, 'game': {}, 'dp': {}}
    game_targets = {}
    dp_files: list[str] = []
    scan_files: list[tuple[int, str, bytes]] = []
    for folder in ('core', 'runtime', 'std', 'prelude', 'game'):
        directory = root / 'lib' / folder
        for path in sorted(directory.rglob('*')):
            if path.suffix not in ('.jo', '.dewy') or not path.is_file():
                continue
            relative = path.relative_to(root)
            raw_bytes = path.read_bytes()
            try:
                code, words = lexical_source(raw_bytes.decode('utf-8'), dewy=path.suffix == '.dewy')
            except ValueError as error:
                raise ValueError(f'{relative}: {error}') from error
            declared = declarations(code, path.suffix)
            names = set(declared)
            files[relative] = names
            if folder != 'game':
                references[relative] = words
            if path.parent != directory:
                continue
            if folder == 'prelude':
                dp_files.append(path.name)
                # (`_` names stay private, but for those the checker's own calls name:
                # `__named`, and `__array_values_equal` for arrays of mixed integer types)
                optional['dp'][path.name] = {name for name in names if not name.startswith('_') or name in ('__named', '__array_values_equal')}
                continue
            # checker_startup implicitly loads top-level .jo files; signals.dewy is imported.
            if path.suffix != '.jo':
                continue
            if folder in ('core', 'std'):
                scan_files.append((0 if folder == 'core' else 1, path.name, raw_bytes))
            if (folder == 'std' and path.name in std_files) or folder == 'game':
                optional[folder][path.name] = names
            if folder == 'game':
                game_targets[path.name] = declared
    dp_files.sort()
    if missing := std_files - optional['std'].keys():
        raise ValueError(f'optional std files missing: {", ".join(sorted(missing))}')
    return Library(files, references, optional, game_targets, dp_files, scan_files)


def bucket(name: bytes, count: int) -> int:
    # Keep in step with the lookups in checker_startup.dewy and prelude_ops.dewy. The middle byte helps with __ prefixes.
    return (17 * name[0] + 31 * name[len(name) // 2] + 7 * name[-1] + len(name)) & (count - 1)


def encode(files: dict[str, set[str]], filenames: list[str], count: int,
           eager_names: set[str], game_targets: dict[str, dict[str, int]] | None,
           game_hooks: set[str]) -> tuple[bytes, bytes]:
    providers = Counter(name for names in files.values() for name in names)
    target_providers = Counter(
        (name, bit)
        for names in (game_targets or {}).values()
        for name, possible in names.items()
        for bit in TARGET_BITS.values()
        if possible & bit
    )
    groups: list[list[tuple[str, bytes]]] = [[] for _ in range(count)]
    for filename, names in sorted(files.items()):
        slot = filenames.index(filename)
        for name in sorted(names):
            # Keep every provider in the index. Shared families use the
            # existing bulk fallback rather than picking an arbitrary file.
            if game_targets is None:
                bulk = name in eager_names or providers[name] > 1
                route = bytes((slot | (128 if bulk else 0),))
            else:
                possible = game_targets[filename][name]
                # Other game files need the rest of the game's declarations registered first.
                mask = 0
                if name.startswith('__') and (filename in LAZY_GAME_MODULES or name in game_hooks):
                    mask = sum(bit for bit in TARGET_BITS.values()
                               if possible & bit and target_providers[name, bit] == 1)
                route = bytes((slot, mask))
            groups[bucket(name.encode(), count)].append((name, route))
    rows = bytearray()
    offsets = bytearray()
    for group in [*groups, []]:
        if len(rows) > 0xffff:
            raise ValueError('prelude index rows exceed the 16-bit bucket offsets')
        offsets += len(rows).to_bytes(2, 'little')
        for name, route in sorted(group):
            symbol = name.encode()
            if len(symbol) > 255:
                raise ValueError(f'prelude symbol is longer than one length byte: {name}')
            rows += bytes((len(symbol),)) + route + symbol
    return bytes(rows), bytes(offsets)


def encode_dp_files(filenames: list[str]) -> bytes:
    out = bytearray()
    for filename in filenames:
        encoded = filename.encode()
        if len(encoded) > 255:
            raise ValueError(f'prelude filename is longer than one length byte: {filename}')
        out += bytes((len(encoded),)) + encoded
    return bytes(out)


def encode_dp(files: dict[str, set[str]], filenames: list[str], count: int) -> tuple[bytes, bytes]:
    if len(filenames) > 255:
        raise ValueError('the Dewy prelude index has more than 255 file IDs')
    seen: set[str] = set()
    groups: list[list[tuple[str, bytes]]] = [[] for _ in range(count)]
    for slot, filename in enumerate(filenames):
        for name in sorted(files.get(filename, ())):
            if name in seen:
                continue
            seen.add(name)
            groups[bucket(name.encode(), count)].append((name, bytes((slot,))))
    rows = bytearray()
    offsets = bytearray()
    for group in [*groups, []]:
        if len(rows) > 0xffff:
            raise ValueError('Dewy prelude index rows exceed the 16-bit bucket offsets')
        offsets += len(rows).to_bytes(2, 'little')
        for name, route in sorted(group):
            symbol = name.encode()
            if len(symbol) > 255:
                raise ValueError(f'prelude symbol is longer than one length byte: {name}')
            rows += bytes((len(symbol),)) + route + symbol
    return bytes(rows), bytes(offsets)


def _uvarint(out: bytearray, v: int) -> None:
    if v < 0:
        raise ValueError(f'negative uvarint: {v}')
    while v >= 0x80:
        out.append((v & 0x7f) | 0x80)
        v >>= 7
    out.append(v)


def _hash_bytes_64(data: bytes) -> int:
    # Exact match to compiler/intern.dewy:hash_bytes
    n = len(data)
    mask = 0xFFFFFFFFFFFFFFFF
    c1 = 0x9E3779B97F4A7C15
    c2 = 0xBF58476D1CE4E5B9
    h = (n * c1) & mask
    if n > 8:
        last = n - 8
        i = 0
        while i + 8 < last:
            h = ((h ^ int.from_bytes(data[i:i + 8], 'little')) * c2) & mask
            h ^= (h >> 31)
            h = ((h ^ int.from_bytes(data[i + 8:i + 16], 'little')) * c2) & mask
            h ^= (h >> 31)
            i += 16
        if i < last:
            h = ((h ^ int.from_bytes(data[i:i + 8], 'little')) * c2) & mask
            h ^= (h >> 31)
        h ^= int.from_bytes(data[last:last + 8], 'little')
    elif n >= 4:
        w0 = int.from_bytes(data[0:4], 'little')
        w1 = int.from_bytes(data[n - 4:n], 'little')
        h ^= w0 ^ (w1 << 32)
    elif n > 0:
        h ^= data[0] ^ (data[n >> 1] << 8) ^ (data[n - 1] << 16)
    h = (h * c2) & mask
    h ^= (h >> 32)
    return h


def _sc_fast_hash_64(data: bytes) -> int:
    # Exact match to compiler/prelude_ops.dewy:sc_fast_hash (128-byte AVX2-friendly loop)
    n = len(data)
    mask = 0xFFFFFFFFFFFFFFFF
    c1 = 0x9E3779B97F4A7C15
    c2 = 0xBF58476D1CE4E5B9
    c3 = 0x94D049BB133111EB
    h = (n * c1) & mask
    i = 0
    if n >= 128:
        a0 = a1 = a2 = a3 = 0
        b0 = b1 = b2 = b3 = 0
        lim = n - 127
        while i < lim:
            q = [int.from_bytes(data[i + j * 8:i + (j + 1) * 8], 'little') for j in range(16)]
            b0 = ((b0 + b0 + q[8]) & mask) ^ q[12]
            b1 = ((b1 + b1 + q[9]) & mask) ^ q[13]
            b2 = ((b2 + b2 + q[10]) & mask) ^ q[14]
            b3 = ((b3 + b3 + q[11]) & mask) ^ q[15]
            a0 = (((a0 + q[0]) & mask) ^ q[4]) ^ b0
            a1 = (((a1 + q[1]) & mask) ^ q[5]) ^ b1
            a2 = (((a2 + q[2]) & mask) ^ q[6]) ^ b2
            a3 = (((a3 + q[3]) & mask) ^ q[7]) ^ b3
            i += 128
        h = (((h ^ ((a0 + a1) & mask)) * c3) & mask) ^ ((((a2 + a3) & mask) * c2) & mask)
        h = (((h ^ ((b0 + b1) & mask)) * c3) & mask) ^ ((((b2 + b3) & mask) * c2) & mask)
    while i + 8 <= n:
        q0 = int.from_bytes(data[i:i + 8], 'little')
        h = ((h ^ q0) * c3) & mask
        i += 8
    while i < n:
        h = ((h ^ data[i]) * c3) & mask
        i += 1
    h ^= (h >> 32)
    return h


def _scan_jo_units(src_bytes: bytes, target: str) -> tuple[list[int], list[int], list[int], list[list[tuple[int, int]]]]:
    # Exact mirror of compiler/scan_index.dewy:scan_source
    su_eager, su_nominal, su_export, su_when, su_var = 1, 2, 4, 8, 16
    p = src_bytes + b'\x00'
    n = len(src_bytes)
    su_start: list[int] = []
    su_end: list[int] = []
    su_flags: list[int] = []
    su_names: list[list[tuple[int, int]]] = []
    sc_unit = -1
    sc_attr_open = False
    sc_when_taken = False
    sc_after = 0

    def is_id(b: int) -> bool:
        return (48 <= b <= 57) or (65 <= b <= 90) or (97 <= b <= 122) or b == 95

    def skip_str(i0: int, raw: bool) -> int:
        q = p[i0]
        triple = q == 34 and i0 + 2 < n and p[i0 + 1] == 34 and p[i0 + 2] == 34
        i = i0 + (3 if triple else 1)
        depth = 0
        while i < n:
            c = p[i]
            if depth == 0:
                if c == 92 and not raw:
                    i += 2
                    continue
                if triple:
                    if c == 34 and i + 2 < n and p[i + 1] == 34 and p[i + 2] == 34:
                        return i + 3
                elif c == q:
                    return i + 1
                if not raw and c == 123:
                    if i + 1 < n and p[i + 1] == 123:
                        i += 2
                        continue
                    depth = 1
            else:
                if c == 123:
                    depth += 1
                elif c == 125:
                    depth -= 1
                elif c == 34 or c == 39:
                    e = skip_str(i, False)
                    if e < 0:
                        return -1
                    i = e
                    continue
            i += 1
        return -1

    def line_end(i0: int) -> int:
        i = i0
        while i < n:
            c = p[i]
            if c == 10:
                return i
            if c == 35:
                nl = src_bytes.find(b'\n', i)
                return n if nl < 0 else nl
            if c == 34 or c == 39:
                raw = i > 0 and p[i - 1] == 114 and (i < 2 or not is_id(p[i - 2]))
                i = skip_str(i, raw)
                if i < 0:
                    return n
                continue
            i += 1
        return n

    def next_line0(i0: int) -> int:
        i = i0
        while i < n:
            c = p[i]
            if c == 10:
                nxt = i + 1
                if nxt >= n:
                    return n
                nc = p[nxt]
                if nc not in (32, 9, 10, 13, 35):
                    return nxt
                i = nxt
                continue
            if c == 35:
                nl = src_bytes.find(b'\n', i)
                if nl < 0:
                    return n
                i = nl
                continue
            if c == 34 or c == 39:
                raw = i > 0 and p[i - 1] == 114 and (i < 2 or not is_id(p[i - 2]))
                i = skip_str(i, raw)
                if i < 0:
                    return n
                continue
            i += 1
        return n

    def next_line(i0: int, w: int) -> int:
        i = line_end(i0) + 1
        if w < 0:
            return i
        while i < n:
            j = i
            ind = 0
            while j < n and p[j] in (32, 9, 13):
                if p[j] == 32:
                    ind += 1
                elif p[j] == 9:
                    ind = (ind + 4) & ~3
                j += 1
            if j >= n:
                return n
            c = p[j]
            if c == 10 or c == 35:
                nl = src_bytes.find(b'\n', j)
                i = n if nl < 0 else nl + 1
                continue
            if ind <= w:
                return i
            i = line_end(j) + 1
        return n

    def word_is(j: int, w: bytes) -> bool:
        k = len(w)
        return j + k <= n and src_bytes[j:j + k] == w and (j + k >= n or not is_id(p[j + k]))

    def spaces(j: int) -> int:
        while j < n and (p[j] == 32 or p[j] == 9):
            j += 1
        return j

    def group_end(j0: int) -> int:
        depth = 0
        j = j0
        while j < n and p[j] != 10:
            c = p[j]
            if c == 91 or c == 40:
                depth += 1
            elif c == 93 or c == 41:
                depth -= 1
                if depth == 0:
                    return j + 1
            j += 1
        return -1

    def open_unit(at: int) -> None:
        nonlocal sc_unit
        if sc_unit >= 0:
            su_end[sc_unit] = at
        su_start.append(at)
        su_end.append(n)
        su_flags.append(0)
        su_names.append([])
        sc_unit = len(su_start) - 1

    def classify_attrs(j: int) -> int:
        while p[j] == 64:
            e = j + 1
            while is_id(p[e]):
                e += 1
            aname = src_bytes[j + 1:e]
            if aname == b'nominal':
                su_flags[sc_unit] |= su_nominal
            elif aname == b'export':
                su_flags[sc_unit] |= su_export
            j = e
            if p[j] == 40:
                g = group_end(j)
                if g < 0:
                    su_flags[sc_unit] |= su_eager
                    return -1
                j = g
            while p[j] == 32 or p[j] == 9:
                j += 1
        return j

    def classify_multi(j: int, wlen: int, k0: int) -> bool:
        k = k0 + 1
        found = [(j, wlen)]
        while p[k] == 32 or p[k] == 9:
            k += 1
        if is_id(p[k]):
            while True:
                e = k
                while is_id(p[e]):
                    e += 1
                if e > k:
                    found.append((k, e - k))
                k = spaces(e)
                if p[k] == 91:
                    g = group_end(k)
                    if g < 0:
                        break
                    k = spaces(g)
                if p[k] == 44:
                    k = spaces(k + 1)
                    if is_id(p[k]):
                        continue
                    break
                if (p[k] == 61 and p[k + 1] != 61) or p[k] == 58:
                    if src_bytes[j:j + wlen] in (b'use', b'from', b'import'):
                        break
                    su_names[sc_unit].extend(found)
                    return True
                break
        return False

    def classify(j0: int) -> bool:
        nonlocal sc_after
        j = j0
        sc_after = j0
        attrs = False
        if p[j] == 64:
            j = classify_attrs(j)
            if j < 0:
                return False
            attrs = True
        c0 = p[j]
        if c0 in (0, 10, 35, 13):
            return attrs
        if is_id(c0) and not (48 <= c0 <= 57):
            e0 = j + 1
            while is_id(p[e0]):
                e0 += 1
            wlen = e0 - j
            w = src_bytes[j:e0]
            if w == b'when':
                su_flags[sc_unit] |= su_when
                return False
            if w in (b'enum', b'const', b'struct', b'extern'):
                k = spaces(e0)
                e = k
                while is_id(p[e]):
                    e += 1
                if e > k:
                    su_names[sc_unit].append((k, e - k))
                sc_after = e
                return False
            if w == b'type':
                k = spaces(e0)
                e = k
                while is_id(p[e]):
                    e += 1
                a = spaces(e)
                if e > k and (p[a] == 61 or p[a] == 91):
                    su_names[sc_unit].append((k, e - k))
                    sc_after = a
                    return False
            k = spaces(e0)
            used_grp = False
            if p[k] == 91:
                g = group_end(k)
                if g < 0:
                    su_flags[sc_unit] |= su_eager
                    return False
                used_grp = True
                k = spaces(g)
            ck = p[k]
            if (ck == 61 and p[k + 1] != 61) or ck == 58:
                if w in (b'use', b'from', b'import'):
                    su_flags[sc_unit] |= su_eager
                    if not used_grp:
                        sc_after = k
                    return False
                su_names[sc_unit].append((j, wlen))
                is_fn = False
                if ck == 61:
                    r = spaces(k + 1)
                    if p[r] == 40:
                        g = group_end(r)
                        if g > 0:
                            g = spaces(g)
                            if p[g] == 58 or (p[g] == 45 and p[g + 1] == 62):
                                is_fn = True
                if not is_fn:
                    su_flags[sc_unit] |= su_var
                if not used_grp:
                    sc_after = k
                return False
            if ck == 44 and classify_multi(j, wlen, k):
                su_flags[sc_unit] |= su_var
                return False
            su_flags[sc_unit] |= su_eager
            return False
        if c0 == 40:
            k = j + 1
            while p[k] not in (0, 41, 10):
                k += 1
            if p[k] == 41:
                if k > j + 1:
                    su_names[sc_unit].append((j + 1, k - (j + 1)))
                return False
            su_flags[sc_unit] |= su_eager
            return False
        su_flags[sc_unit] |= su_eager
        return False

    def target_cond(j0: int) -> int:
        t = target.encode()
        j = j0
        result = -1
        joiner = 0
        while True:
            if not word_is(j, b'TARGET'):
                return -1
            j = spaces(j + 6)
            if j + 1 >= n or p[j + 1] != 61 or p[j] not in (61, 33):
                return -1
            eq = p[j] == 61
            j = spaces(j + 2)
            if j >= n or p[j] != 34:
                return -1
            s = j + 1
            e = s
            while e < n and p[e] not in (34, 92, 10, 123):
                e += 1
            if e >= n or p[e] != 34:
                return -1
            v = 1 if ((src_bytes[s:e] == t) == eq) else 0
            if joiner == 0:
                result = v
            elif joiner == 1:
                result &= v
            else:
                result |= v
            j = spaces(e + 1)
            if j < n and p[j] == 58:
                c = spaces(j + 1)
                return result if (c >= n or p[c] in (10, 13, 35)) else -1
            if word_is(j, b'and'):
                nxt = 1
            elif word_is(j, b'or'):
                nxt = 2
            else:
                return -1
            if joiner != 0 and joiner != nxt:
                return -1
            joiner = nxt
            j = spaces(j + 4 - nxt)

    def branch_dead(i0: int) -> bool:
        nonlocal sc_when_taken
        if not target:
            return False
        j = i0
        if not word_is(j, b'else'):
            sc_when_taken = False
            if not word_is(j, b'when'):
                return False
        else:
            if sc_when_taken:
                return True
            j = spaces(j + 4)
            if not word_is(j, b'when'):
                return False
        v = target_cond(spaces(j + 4))
        if v == 1:
            sc_when_taken = True
        return v == 0

    def when_lines(i0: int) -> int:
        if branch_dead(i0):
            return next_line0(i0)
        branch = [-1]
        nb = 1
        bt = -1
        i = line_end(i0) + 1
        while i < n:
            j = i
            ind = 0
            while j < n and p[j] in (32, 9, 13):
                if p[j] == 32:
                    ind += 1
                elif p[j] == 9:
                    ind = (ind + 4) & ~3
                j += 1
            if j >= n:
                return n
            c = p[j]
            if c == 10 or c == 35:
                nl = src_bytes.find(b'\n', j)
                i = n if nl < 0 else nl + 1
                continue
            if ind == 0:
                return i
            while nb > 0 and bt >= 0 and ind < bt:
                nb -= 1
                if nb > 0:
                    bt = branch[nb - 1]
            w = -1
            if nb > 0:
                if bt < 0:
                    bt = ind
                    branch[nb - 1] = ind
                if ind == bt:
                    if (c == 119 and word_is(j, b'when')) or (c == 101 and p[j + 1] == 108 and word_is(j, b'else')):
                        if nb < len(branch):
                            branch[nb] = -1
                        else:
                            branch.append(-1)
                        nb += 1
                        bt = -1
                    else:
                        f = su_flags[sc_unit]
                        classify(j)
                        su_flags[sc_unit] |= f & su_when
                w = bt
            i = next_line(j, w)
        return n

    i = 0
    while i < n:
        c = p[i]
        if c == 10:
            i += 1
            continue
        if c in (35, 32, 9, 13):
            i = next_line0(i)
            continue
        if c == 101 and sc_unit >= 0 and (su_flags[sc_unit] & su_when) and word_is(i, b'else'):
            i = when_lines(i)
            continue
        if c in (41, 93, 125):
            if sc_unit >= 0:
                su_flags[sc_unit] |= su_eager
            i = next_line0(i)
            continue
        if sc_attr_open:
            sc_attr_open = False
        else:
            open_unit(i)
        sc_attr_open = classify(i)
        if su_flags[sc_unit] & su_when:
            i = when_lines(i)
        else:
            i = next_line0(sc_after)
    if sc_unit >= 0:
        su_end[sc_unit] = n
    return su_start, su_end, su_flags, su_names


def encode_scan_index(scan_files: list[tuple[int, str, bytes]]) -> bytes:
    targets = ('linux', 'windows', 'macos', 'wasm')
    fdir = bytearray()
    fmeta_rows: list[tuple[int, int, int, int, list[tuple[int, int]], list[tuple[int, int]], list[tuple[bytes, int]], list[bytes]]] = []
    units: list[tuple[int, int, int, int, int]] = []
    tdep_rows: list[bytes] = []
    # name_bytes -> { (file_id, su_id): [tmask, var_tmask] }
    name_posts: dict[bytes, dict[tuple[int, int], list[int]]] = {}

    for sub_id, filename, raw in sorted(scan_files):
        scans = [_scan_jo_units(raw, t) for t in targets]
        starts, ends = scans[0][0], scans[0][1]
        if any(s[0] != starts or s[1] != ends for s in scans[1:]):
            continue
        file_id = len(fmeta_rows)
        if file_id >= 255:
            raise ValueError('too many files in PRELUDE_SCAN_SPEC')
        fn_b = filename.encode()
        if len(fn_b) > 255:
            raise ValueError(f'{filename}: filename longer than 255 bytes')
        fdir.append(sub_id)
        fdir.append(len(fn_b))
        fdir += fn_b

        u0 = len(units)
        nu = len(starts)
        file_eagers: list[tuple[int, int]] = []
        file_exports: list[tuple[int, int]] = []
        file_vars: dict[bytes, int] = {}
        file_names_set: set[bytes] = set()
        for lu in range(nu):
            su_id = len(units)
            if su_id >= 65535:
                raise ValueError('too many units in PRELUDE_SCAN_SPEC')
            fls = [s[2][lu] & 0x3f for s in scans]
            nms = [s[3][lu] for s in scans]
            if all(f == fls[0] for f in fls[1:]):
                fl_const = fls[0]
                tdep_idx = 0xffff
            else:
                fl_const = 0
                tdep_idx = len(tdep_rows)
                if tdep_idx >= 0xffff:
                    raise ValueError('too many target-dependent units in PRELUDE_SCAN_SPEC')
                tdep_rows.append(bytes(fls))
            units.append((starts[lu], ends[lu], file_id, fl_const, tdep_idx))

            eager_tm = 0
            export_tm = 0
            unit_names: dict[bytes, list[int]] = {}
            for ti in range(4):
                bit = 1 << ti
                fl = fls[ti]
                if (fl & 3) != 0:
                    eager_tm |= bit
                else:
                    if (fl & 4) != 0:
                        export_tm |= bit
                    is_var = (fl & 16) != 0
                    for at, ln in nms[ti]:
                        if ln > 255:
                            raise ValueError(f'{filename}: scanned name longer than 255 bytes')
                        nb = raw[at:at + ln]
                        st_nv = unit_names.get(nb)
                        if st_nv is None:
                            unit_names[nb] = [bit, bit if is_var else 0]
                        else:
                            st_nv[0] |= bit
                            if is_var:
                                st_nv[1] |= bit
            if eager_tm:
                file_eagers.append((su_id, eager_tm))
            if export_tm:
                file_exports.append((su_id, export_tm))
            for nb, (tm, vtm) in unit_names.items():
                file_names_set.add(nb)
                if vtm:
                    file_vars[nb] = file_vars.get(nb, 0) | vtm
                mp = name_posts.get(nb)
                if mp is None:
                    mp = {}
                    name_posts[nb] = mp
                key = (file_id, su_id)
                cur_p = mp.get(key)
                if cur_p is None:
                    mp[key] = [tm, vtm]
                else:
                    cur_p[0] |= tm
                    cur_p[1] |= vtm
        fmeta_rows.append((
            _sc_fast_hash_64(raw),
            len(raw),
            u0,
            nu,
            file_eagers,
            file_exports,
            sorted(file_vars.items()),
            sorted(file_names_set),
        ))

    sorted_names = sorted(name_posts.keys())
    name_to_se = {nb: idx for idx, nb in enumerate(sorted_names)}
    nentries = len(sorted_names)
    if nentries >= 65535:
        raise ValueError('too many entries in PRELUDE_SCAN_SPEC')

    entries_blob = bytearray()
    posts_blob = bytearray()
    names_blob = bytearray()
    entry_hashes: list[int] = []
    nposts = 0
    for nb in sorted_names:
        h = _hash_bytes_64(nb)
        entry_hashes.append(h)
        noff = len(names_blob)
        if noff >= 0x1000000:
            raise ValueError('name blob overflow in PRELUDE_SCAN_SPEC')
        names_blob += nb
        plist = sorted(name_posts[nb].items())
        if len(plist) > 255:
            raise ValueError(f'too many postings for {nb!r}')
        post0 = nposts
        if post0 >= 65535:
            raise ValueError('too many postings in PRELUDE_SCAN_SPEC')
        var_tm = 0
        for (fid, su_id), (tm, vtm) in plist:
            var_tm |= vtm
            posts_blob += su_id.to_bytes(2, 'little')
            posts_blob.append(fid)
            posts_blob.append(tm | (16 if vtm else 0))
            nposts += 1
        entries_blob += h.to_bytes(8, 'little')
        entries_blob += (noff | (len(nb) << 24)).to_bytes(4, 'little')
        entries_blob += post0.to_bytes(2, 'little')
        entries_blob.append(len(plist))
        entries_blob.append(var_tm)

    ht_cap = 1024
    while ht_cap < nentries * 2:
        ht_cap *= 2
    ht_mask = ht_cap - 1
    ht = [0] * ht_cap
    for se, h in enumerate(entry_hashes):
        tag = (h >> 16) & 0x1fff
        si = h & ht_mask
        while ht[si] != 0:
            si = (si + 1) & ht_mask
        ht[si] = (tag << 18) | (se + 1)
    ht_blob = bytearray()
    for s in ht:
        ht_blob += s.to_bytes(4, 'little')

    units_blob = bytearray()
    for st, en, fid, fl_const, tdep_idx in units:
        units_blob += st.to_bytes(4, 'little')
        units_blob += en.to_bytes(4, 'little')
        units_blob.append(fid)
        units_blob.append(fl_const)
        units_blob += tdep_idx.to_bytes(2, 'little')
    tdep_blob = b''.join(tdep_rows)

    def pad8(buf: bytearray) -> None:
        rem = len(buf) & 7
        if rem:
            buf += b'\x00' * (8 - rem)

    # Assemble sections: header (56B), fdir, fmeta, units, tdep, entries, posts, ht, aux, names.
    out = bytearray(56)
    off_fdir = len(out)
    out += fdir
    pad8(out)
    off_fmeta = len(out)
    out += bytes(len(fmeta_rows) * 48)
    pad8(out)
    off_units = len(out)
    out += units_blob
    pad8(out)
    off_tdep = len(out)
    out += tdep_blob
    pad8(out)
    off_entries = len(out)
    out += entries_blob
    pad8(out)
    off_posts = len(out)
    out += posts_blob
    pad8(out)
    off_ht = len(out)
    out += ht_blob
    pad8(out)

    # Write aux per-file tables and fill fmeta rows.
    for fi, (fhash, flen, u0, nu, eagers, exports, fvars, fnames) in enumerate(fmeta_rows):
        eager_off = len(out)
        for su_id, tm in eagers:
            out += su_id.to_bytes(2, 'little')
            out.append(tm)
            out.append(0)
        export_off = len(out)
        for su_id, tm in exports:
            out += su_id.to_bytes(2, 'little')
            out.append(tm)
            out.append(0)
        var_off = len(out)
        for nb, vtm in fvars:
            out += name_to_se[nb].to_bytes(2, 'little')
            out.append(vtm)
            out.append(0)
        fnames_off = len(out)
        for nb in fnames:
            out += name_to_se[nb].to_bytes(2, 'little')
        if len(out) & 3:
            out += b'\x00' * (4 - (len(out) & 3))
        row = bytearray()
        row += fhash.to_bytes(8, 'little')
        row += flen.to_bytes(4, 'little')
        row += u0.to_bytes(4, 'little')
        row += nu.to_bytes(4, 'little')
        row += eager_off.to_bytes(4, 'little')
        row += len(eagers).to_bytes(2, 'little')
        row += len(exports).to_bytes(2, 'little')
        row += export_off.to_bytes(4, 'little')
        row += var_off.to_bytes(4, 'little')
        row += len(fvars).to_bytes(2, 'little')
        row += len(fnames).to_bytes(2, 'little')
        row += fnames_off.to_bytes(4, 'little')
        row += (0).to_bytes(4, 'little')
        assert len(row) == 48
        base = off_fmeta + fi * 48
        out[base:base + 48] = row

    off_names = len(out)
    out += names_blob

    hdr = bytearray()
    for val in (
        len(fmeta_rows), len(units), nentries, nposts, ht_mask,
        off_fdir, off_fmeta, off_units, off_tdep, off_entries,
        off_posts, off_ht, off_names, 0x50533200,
    ):
        hdr += val.to_bytes(4, 'little')
    assert len(hdr) == 56
    out[0:56] = hdr
    return bytes(out)


def dewy_bytes(data: bytes) -> str:
    """An array<uint8> literal."""
    return f'0x"{data.hex()}"'


def dewy_string(data: bytes) -> str:
    """A string literal of ASCII bytes (control bytes and the specials escaped as \\u{..})."""
    if any(byte > 127 for byte in data):
        raise ValueError('a prelude index string holds a byte past ASCII')
    return '"' + ''.join(chr(byte) if 32 <= byte <= 126 and chr(byte) not in '"\\{}'
                         else f'\\u{{{byte:02x}}}' for byte in data) + '"'


def generated_block(library: Library) -> str:
    filenames = sorted(set(library.optional['std']) | set(library.optional['game']))
    if len(filenames) > 128:
        raise ValueError('the prelude index has more than 128 file IDs')
    eager_names = {
        name
        for path, names in library.files.items()
        if path.suffix == '.jo' and (
            path.parent == Path('lib/core')
            or (path.parent == Path('lib/std') and path.name not in library.optional['std'])
        )
        for name in names
    }
    non_game_names = set().union(*(library.files[path] for path in library.references))
    game_hooks = set().union(*library.references.values()) - non_game_names
    lines = [
        START,
        '# Run python3 tools/compiler/gen_prelude_index.py to update.',
        'const PRELUDE_FILES=[' + ' '.join(f'"{filename}"' for filename in filenames) + ']',
    ]
    for kind, count in (('std', 256), ('game', 1024)):
        targets = library.game_targets if kind == 'game' else None
        rows, offsets = encode(library.optional[kind], filenames, count, eager_names, targets, game_hooks)
        lines.append(f'const {kind.upper()}_FILE_SPEC={dewy_bytes(rows)}')
        lines.append(f'const {kind.upper()}_PREFIX_SPEC={dewy_bytes(offsets)}')
    dp_rows, dp_offsets = encode_dp(library.optional['dp'], library.dp_files, 64)
    # (a string: prelude_ops.dewy slices the file names out of it)
    lines.append(f'const DP_FILES_SPEC={dewy_string(encode_dp_files(library.dp_files))}')
    lines.append(f'const DP_FILE_SPEC={dewy_bytes(dp_rows)}')
    lines.append(f'const DP_PREFIX_SPEC={dewy_bytes(dp_offsets)}')
    lines.append(f'const PRELUDE_SCAN_SPEC={dewy_bytes(encode_scan_index(library.scan_files))}')
    return '\n'.join([*lines, END])


def replace_block(source: str, block: str) -> str:
    before, found, rest = source.partition(START)
    if not found or START in rest or rest.count(END) != 1:
        raise ValueError('compiler/prelude.dewy must contain one generated prelude index block')
    return before + block + rest.partition(END)[2]


def read_index(source: str, *, game_target: str | None = None) -> dict[str, dict[str, set[str]]]:
    """Read the committed rows the lookup can reach, checking their buckets."""
    block = source.partition(START)[2].partition(END)[0]
    constants = {name: bytes.fromhex(digits)
                 for name, digits in re.findall(r'^const ([A-Z_]+)=0x"([0-9a-f]*)"$', block, re.MULTILINE)}
    constants.update((name, re.sub(rb'\\u\{([0-9a-f]{2})\}', lambda m: bytes((int(m[1], 16),)), text.encode()))
                     for name, text in re.findall(r'^const ([A-Z_]+)="(.*)"$', block, re.MULTILINE))

    def value(key: str) -> bytes:
        if key not in constants:
            raise ValueError(f'generated prelude index is missing {key}')
        return constants[key]

    file_array = re.search(r'^const PRELUDE_FILES=\[(.*)\]$', block, re.MULTILINE)
    if file_array is None:
        raise ValueError('generated prelude index is missing PRELUDE_FILES')
    filenames = re.findall(r'"([^"]+)"', file_array[1])
    dp_raw = value('DP_FILES_SPEC')
    dp_filenames: list[str] = []
    pos = 0
    while pos < len(dp_raw):
        size = dp_raw[pos]
        end = pos + 1 + size
        if not size or end > len(dp_raw):
            raise ValueError(f'invalid dp prelude filename at {pos}')
        dp_filenames.append(dp_raw[pos + 1:end].decode())
        pos = end
    index: dict[str, dict[str, set[str]]] = {}
    for kind in ('std', 'game', 'dp'):
        header = 3 if kind == 'game' else 2
        names = value(f'{kind.upper()}_FILE_SPEC')
        offsets = value(f'{kind.upper()}_PREFIX_SPEC')
        kind_files = dp_filenames if kind == 'dp' else filenames
        starts = [int.from_bytes(offsets[i:i + 2], 'little') for i in range(0, len(offsets), 2)]
        count = len(starts) - 1
        if len(offsets) % 2 or count < 1 or count & (count - 1) or starts[0] != 0 or starts[-1] != len(names):
            raise ValueError(f'invalid {kind} prelude index bucket offsets')
        providers: dict[str, set[str]] = defaultdict(set)
        index[kind] = providers
        for partition, (start, stop) in enumerate(pairwise(starts)):
            if not start <= stop <= len(names):
                raise ValueError(f'invalid {kind} prelude index bucket offset {stop}')
            while start < stop:
                size = names[start]
                end = start + header + size
                if not size or end > stop:
                    raise ValueError(f'invalid {kind} prelude index record at {start}')
                file = names[start + 1] if kind == 'dp' else (names[start + 1] & 127)
                if file >= len(kind_files):
                    raise ValueError(f'invalid {kind} prelude index file ID at {start}')
                name = names[start + header:end]
                if bucket(name, count) != partition:
                    raise ValueError(f'{name.decode()} is in the wrong {kind} prelude index bucket')
                if kind != 'game' or game_target is None or names[start + 2] & TARGET_BITS[game_target]:
                    providers[name.decode()].add(kind_files[file])
                start = end
    return index


def coverage_errors(library: Library, index: dict[str, dict[str, set[str]]]) -> list[str]:
    """Check all declared providers and references, conservatively by spelling."""
    missing: dict[str, set[Path]] = defaultdict(set)
    for kind, files in library.optional.items():
        folder = 'prelude' if kind == 'dp' else kind
        if kind == 'dp':
            seen_dp: set[str] = set()
            for filename in library.dp_files:
                for name in sorted(files.get(filename, ())):
                    if name in seen_dp:
                        continue
                    seen_dp.add(name)
                    if filename not in index['dp'].get(name, ()):
                        missing[name].add(Path('lib', folder, filename))
            continue
        for filename, names in files.items():
            for name in names:
                if filename not in index[kind].get(name, ()):
                    missing[name].add(Path('lib', folder, filename))
    errors = []
    for name, providers in sorted(missing.items()):
        for provider in sorted(providers):
            errors.append(f'{provider}: optional symbol {name} is missing from the prelude index')
            for path, words in library.references.items():
                if path != provider and name in words and name not in library.files[path]:
                    errors.append(f'{path}: cross-file reference to {name} in {provider} is missing from the prelude index')
    return errors


def check(root: Path, source: str) -> None:
    library = read_library(root, source)
    expected = replace_block(source, generated_block(library))
    errors = []
    if source != expected:
        errors.append('stale prelude index, run python3 tools/compiler/gen_prelude_index.py')
    try:
        errors.extend(coverage_errors(library, read_index(source)))
    except ValueError as error:
        errors.append(str(error))
    if errors:
        raise ValueError('\n'.join(errors))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='fail when the index needs regenerating')
    args = parser.parse_args()
    path = ROOT / 'compiler/prelude.dewy'
    source = path.read_text(encoding='utf-8')
    try:
        if args.check:
            check(ROOT, source)
        else:
            updated = replace_block(source, generated_block(read_library(ROOT, source)))
            if updated != source:
                path.write_text(updated, encoding='utf-8')
    except ValueError as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
