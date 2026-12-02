"""Independent Markdown renderer for the same subset; run with --write to refresh expected.out."""
from pathlib import Path
import json
import re
import sys

HERE = Path(__file__).parent
ESCAPABLE = set('\\`*_[]()#+-.!>')


def escape(text):
    return text.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


class Page:
    def __init__(self):
        self.headings = []
        self.ids = {}
        self.notes = []


def inline(text, n, page):
    out = []
    i = 0
    while i < len(text):
        c = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ''
        if c == '\\' and nxt in ESCAPABLE and nxt:
            out.append(escape(nxt))
            i += 2
            continue
        if c == '`':
            close = text.find('`', i + 1)
            if close > i:
                out.append(f'<code>{escape(text[i + 1:close])}</code>')
                i = close + 1
                continue
        if c == '*' and nxt == '*':
            close = text.find('**', i + 2)
            if close > i + 2:
                out.append(f'<strong>{inline(text[i + 2:close], n, page)}</strong>')
                i = close + 2
                continue
        if c == '_' and not (i > 0 and text[i - 1].isalnum()):
            close = None
            for j in range(i + 2, len(text)):
                if text[j] == '_' and not (j + 1 < len(text) and text[j + 1].isalnum()):
                    close = j
                    break
            if close is not None:
                out.append(f'<em>{inline(text[i + 1:close], n, page)}</em>')
                i = close + 1
                continue
        if c == '[':
            mid = text.find('](', i + 1)
            close = text.find(')', mid + 2) if mid > i else -1
            if close > mid + 1 and mid > i:
                label = text[i + 1:mid]
                url = text[mid + 2:close].strip()
                if not url:
                    page.notes.append(f"line {n + text[:i].count(chr(10))}: link '{label}' has no target")
                out.append(f'<a href="{escape(url)}">{inline(label, n, page)}</a>')
                i = close + 1
                continue
        out.append(escape(c))
        i += 1
    return ''.join(out)


def heading(text):
    m = re.match(r'(#{1,6})(?:$| (.*))', text)
    if not m or text.startswith('#######'):
        return None
    words = (m.group(2) or '').strip()
    closing = words.rstrip('#')
    if closing == '' or closing.endswith(' '):
        words = closing.strip()
    return len(m.group(1)), words


def is_rule(text):
    t = text.strip()
    return len(t) >= 3 and t[0] in '-*_' and t.count(t[0]) == len(t)


def marker(text):
    for b in '-*+':
        if text.startswith(b + ' '):
            return b, 0, 2, text[2:]
    m = re.match(r'([0-9]{1,9})\. ', text)
    if not m:
        return None
    return '1.', int(m.group(1)), len(m.group(1)) + 2, text[m.end():]


def starts_block(text):
    return text.lstrip().startswith('```') or heading(text) is not None or is_rule(text) or text.startswith('>') or marker(text) is not None


def slug(text, page, n):
    out = []
    for c in text.lower():
        if c.isalnum():
            out.append(c)
        elif c in ' -' and out and out[-1] != '-':
            out.append('-')
    if out and out[-1] == '-':
        out.pop()
    base = ''.join(out) or 'section'
    uses = page.ids.get(base, 0)
    page.ids[base] = uses + 1
    if uses == 0:
        return base
    new = f'{base}-{uses + 1}'
    page.notes.append(f"line {n}: heading id '{base}' taken, using '{new}'")
    return new


def dedent(text, count):
    k = 0
    while k < count and k < len(text) and text[k] == ' ':
        k += 1
    return text[k:]


def render(lines, page, tight):
    blocks = []
    i = 0
    while i < len(lines):
        n, text = lines[i]
        t = text.lstrip()
        if not t:
            i += 1
            continue
        if t.startswith('```'):
            lang = t[3:].strip()
            code = []
            i += 1
            closed = False
            while i < len(lines):
                inner = lines[i][1]
                i += 1
                if inner.lstrip().startswith('```'):
                    closed = True
                    break
                code.append(escape(inner))
            if not closed:
                page.notes.append(f'line {n}: code fence never closed')
            cls = f' class="language-{escape(lang)}"' if lang else ''
            blocks.append((f'<pre><code{cls}>' + '\n'.join(code) + '</code></pre>', False))
            continue
        h = heading(t)
        if h:
            level, words = h
            hid = slug(words, page, n)
            page.headings.append((level, words, hid))
            blocks.append((f'<h{level} id="{hid}">{inline(words, n, page)}</h{level}>', False))
            i += 1
            continue
        if is_rule(t):
            blocks.append(('<hr>', False))
            i += 1
            continue
        if t.startswith('>'):
            quoted = []
            while i < len(lines) and lines[i][1].lstrip().startswith('>'):
                q = lines[i][1].lstrip()[1:]
                quoted.append((lines[i][0], q[1:] if q.startswith(' ') else q))
                i += 1
            inner = '\n'.join(b for b, _ in render(quoted, page, False))
            blocks.append((f'<blockquote>\n{inner}\n</blockquote>', False))
            continue
        first = marker(t)
        if first:
            items = []
            while i < len(lines):
                ln, ltext = lines[i]
                m = marker(ltext)
                if m:
                    if m[0] != first[0]:
                        break
                    items.append([(ln, m[3])])
                else:
                    if not ltext.startswith(' ') or not ltext.strip() or not items:
                        break
                    items[-1].append((ln, dedent(ltext, first[2])))
                i += 1
            tag = 'ol' if first[0] == '1.' else 'ul'
            shown = [f'<ol start="{first[1]}">' if tag == 'ol' and first[1] != 1 else f'<{tag}>']
            for item in items:
                parts = render(item, page, True)
                if len(parts) == 1 and parts[0][1]:
                    shown.append(f'<li>{parts[0][0]}</li>')
                else:
                    shown.append('<li>' + '\n'.join(p for p, _ in parts) + '</li>')
            shown.append(f'</{tag}>')
            blocks.append(('\n'.join(shown), False))
            continue
        para = [t.strip()]
        i += 1
        while i < len(lines) and lines[i][1].strip() and not starts_block(lines[i][1]):
            para.append(lines[i][1].strip())
            i += 1
        html = inline('\n'.join(para), n, page)
        blocks.append((html, True) if tight else (f'<p>{html}</p>', False))
    return blocks


def run(text, argv):
    depth = 3
    out = []
    for arg in argv:
        parts = arg.split('=')
        value = int(parts[1]) if len(parts) > 1 and re.fullmatch(r'-?\d+', parts[1]) else -1
        if parts[0] == 'toc' and 1 <= value <= 6:
            depth = value
        else:
            out.append(f'ignored `{arg}`')
    lines = list(enumerate(text.split('\n'), 1))
    if lines and lines[-1][1] == '':
        lines.pop()
    page = Page()
    blocks = render(lines, page, False)
    out += [b for b, _ in blocks]
    out.append('--- contents')
    for level, words, hid in page.headings:
        if level <= depth:
            out.append(f'{"  " * (level - 1)}- [{words}](#{hid})')
    out.append(f'--- {len(blocks)} blocks, {len(page.headings)} headings, {len(page.notes)} notes')
    out += page.notes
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
