"""Guard compiler/ and lib/ Dewy sources against bare calls to hidden surface names."""
import re
import subprocess
from pathlib import Path

import pytest

from tests.support import ROOT, compiler  # noqa: F401
from tests.waiting import patience

# Names removed as bare calls that are not listed in ds_word_flags.
REMOVED_BARE_NAMES = {'bytes', 'str_from_bytes', 'list_directory'}

# Names that appear in ds_word_flags only to hide a specific module/overload while
# keeping a valid free Dewy function or constructor.
FREE_DEWY_NAMES = {'exit', 'clear', 'flatten', 'size', 'set', 'in_zone'}

IDENT_CHAR = re.compile(r'[A-Za-z_0-9\x80-\U0010ffff]')
CODE_SKIP = re.compile(r'[^#"\']+')
BARE_CALL = re.compile(r'([a-z][a-z0-9_]*)\(', re.ASCII)
LOCAL_FN = re.compile(r'(?m)^[ \t]*(?:export[ \t]+)?([A-Za-z_][A-Za-z0-9_]*)[ \t]*=[ \t]*(?:<[^>\n]*>)?[ \t]*\(', re.ASCII)
LOCAL_BIND = re.compile(r'\b(?:let|const)[ \t]+([A-Za-z_][A-Za-z0-9_]*)\b', re.ASCII)
PARAM_DECL = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]*)[ \t]*:', re.ASCII)
IMPORT_GROUP = re.compile(r'\bimport[ \t]*\(([^)]*)\)', re.ASCII)
IMPORT_SINGLE = re.compile(r'\bimport[ \t]+([A-Za-z_][A-Za-z0-9_]*)\b', re.ASCII)
IDENT_WORD = re.compile(r'\b([A-Za-z_][A-Za-z0-9_]*)\b', re.ASCII)
STR_CHUNK = re.compile(r'[^"\\{\n]+')
INTERP_CHUNK = re.compile(r'[^"\'{}]+')
BLOCK_COMMENT_DELIM = re.compile(r'#\{|\}#')
NON_NEWLINE = re.compile(r'[^\n]')


def hidden_bare_names() -> set[str]:
    source = (ROOT / 'compiler/surface_names.dewy').read_text(encoding='utf-8')
    match = re.search(r'ds_word_flags=.*?\n\}', source, re.S)
    assert match, 'ds_word_flags not found in compiler/surface_names.dewy'
    words = set(re.findall(r'"([a-z][a-z0-9_]*)"', match.group(0)))
    return (words | REMOVED_BARE_NAMES) - FREE_DEWY_NAMES


def _is_raw_string(text: str, pos: int) -> bool:
    return pos > 0 and text[pos - 1] == 'r' and (
        pos == 1 or not IDENT_CHAR.fullmatch(text[pos - 2])
    )


def _blank(chunk: str) -> str:
    return NON_NEWLINE.sub(' ', chunk) if '\n' in chunk else ' ' * len(chunk)


def _mask_single_quote(text: str, start: int, out: list[str]) -> int:
    i = start + 1
    n = len(text)
    while i < n and text[i] != '\n':
        if text[i] == '\\' and i + 1 < n:
            i += 2
            continue
        if text[i] == "'":
            i += 1
            break
        i += 1
    out.append(' ' * (i - start))
    return i


def _mask_string(text: str, start: int, out: list[str]) -> int:
    """Mask string literal text with spaces while preserving `{...}` interpolation code."""
    raw = _is_raw_string(text, start)
    quote = '"""' if text.startswith('"""', start) else '"'
    out.append(' ' * len(quote))
    i = start + len(quote)
    n = len(text)
    while i < n:
        if text.startswith(quote, i):
            out.append(' ' * len(quote))
            return i + len(quote)
        m = STR_CHUNK.match(text, i)
        if m:
            out.append(' ' * (m.end() - i))
            i = m.end()
            continue
        c = text[i]
        if c == '\n':
            out.append('\n')
            i += 1
        elif not raw and c == '\\' and i + 1 < n:
            out.append(' \n' if text[i + 1] == '\n' else '  ')
            i += 2
        elif not raw and c == '{':
            if text.startswith('{{', i):
                out.append('  ')
                i += 2
                continue
            following = text[i + 2:i + 3]
            if (i == start + 1 and text.startswith(quote, i + 1)
                    and not following.isalnum() and following not in ('_', '"', "'")):
                out.append(' ')
                i += 1
                continue
            out.append('{')
            i += 1
            depth = 1
            while i < n and depth > 0:
                ic = INTERP_CHUNK.match(text, i)
                if ic:
                    out.append(ic.group(0))
                    i = ic.end()
                    continue
                ch = text[i]
                if ch == '"':
                    i = _mask_string(text, i, out)
                elif ch == "'":
                    i = _mask_single_quote(text, i, out)
                elif ch == '{':
                    depth += 1
                    out.append('{')
                    i += 1
                elif ch == '}':
                    depth -= 1
                    out.append('}')
                    i += 1
        else:
            out.append(' ')
            i += 1
    return n


def strip_dewy_code(source: str) -> str:
    """Replace comments and non-interpolated string text with spaces, keeping line numbers."""
    out: list[str] = []
    i = 0
    n = len(source)
    while i < n:
        m = CODE_SKIP.match(source, i)
        if m:
            out.append(m.group(0))
            i = m.end()
            if i >= n:
                break
        c = source[i]
        if c == '#':
            if source.startswith('#{', i):
                depth = 0
                end = n
                for delim in BLOCK_COMMENT_DELIM.finditer(source, i):
                    depth += 1 if delim.group(0) == '#{' else -1
                    if depth == 0:
                        end = delim.end()
                        break
                out.append(_blank(source[i:end]))
                i = end
            else:
                nl = source.find('\n', i)
                end = n if nl < 0 else nl
                out.append(' ' * (end - i))
                i = end
        elif c == '"':
            i = _mask_string(source, i, out)
        elif c == "'":
            i = _mask_single_quote(source, i, out)
        else:
            out.append(c)
            i += 1
    return ''.join(out)


def scan_dewy_source(source: str, hidden: set[str], label: str) -> list[str]:
    clean = strip_dewy_code(source)
    candidates: list[tuple[int, int, str]] = []
    for match in BARE_CALL.finditer(clean):
        name = match.group(1)
        if name not in hidden:
            continue
        start = match.start()
        if start > 0:
            prev = clean[start - 1]
            if prev in '.@_' or prev.isalnum():
                continue
        candidates.append((start, match.end(), name))
    if not candidates:
        return []

    local_names = set(LOCAL_FN.findall(clean))
    local_names.update(LOCAL_BIND.findall(clean))
    local_names.update(PARAM_DECL.findall(clean))
    for block in IMPORT_GROUP.finditer(clean):
        local_names.update(IDENT_WORD.findall(block.group(1)))
    local_names.update(IMPORT_SINGLE.findall(clean))

    hits: list[str] = []
    raw_lines: list[str] | None = None
    for start, end, name in candidates:
        if name in local_names:
            continue
        line_start = clean.rfind('\n', 0, start) + 1
        prefix = clean[line_start:end]
        if re.search(rf'\b{re.escape(name)}[ \t]*=[ \t]*(?:<[^>\n]*>)?[ \t]*\($', prefix):
            continue
        lineno = clean.count('\n', 0, start) + 1
        if raw_lines is None:
            raw_lines = source.splitlines()
        hits.append(f'{label}:{lineno}: bare `{name}(` — {raw_lines[lineno - 1].strip()}')
    return hits


@pytest.mark.core_quick
def test_surface_scan_catches_bare_hidden_call():
    hidden = hidden_bare_names()
    assert {'cap', 'trim', 'bytes', 'str_from_bytes', 'contains'} <= hidden

    bad = '''
f = (xs:array<int64> s:string):>string => {
    if cap(xs) <? 4 {xs.reserve(4)}
    let t = trim(s)
    let bs = bytes(t)
    "{cap(xs)}:{bs.length}"
}
'''
    hits = scan_dewy_source(bad, hidden, 'bad.dewy')
    assert len(hits) == 4, hits
    assert any('bare `cap(`' in h for h in hits)
    assert any('bare `trim(`' in h for h in hits)
    assert any('bare `bytes(`' in h for h in hits)

    good = '''
from p"@lib/core/str.jo" import starts_with
# cap(xs) in comment
#{ trim(s) in block comment }#
helper = (xs:array<int64> s:string):>bool => {
    let n = xs.cap()
    let t = s.trim
    let msg = "cap(xs) trim(s) bytes(t)"
    let cap = (v:int64):>int64 => v + 1
    cap(n) >? 0 and starts_with(t msg)
}
'''
    assert scan_dewy_source(good, hidden, 'good.dewy') == []


@pytest.mark.core_quick
def test_compiler_and_lib_no_bare_hidden_calls():
    hidden = hidden_bare_names()
    violations: list[str] = []
    for folder in ('compiler', 'lib'):
        for path in sorted((ROOT / folder).rglob('*.dewy')):
            rel = path.relative_to(ROOT).as_posix()
            violations.extend(scan_dewy_source(path.read_text(encoding='utf-8'), hidden, rel))
    assert violations == [], 'Bare calls to hidden Dewy surface names:\n' + '\n'.join(violations)


@pytest.mark.core_quick
def test_compiler_sources_check_with_compact_core(compiler):
    result = subprocess.run(
        [compiler, 'check', ROOT / 'compiler/main.jo'],
        capture_output=True,
        text=True,
        timeout=patience(120),
    )
    assert result.returncode == 0, result.stdout + result.stderr
