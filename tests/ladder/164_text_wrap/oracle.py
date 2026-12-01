"""Independent paragraph formatter over Unicode grapheme clusters; run with --write to refresh expected.out."""
from pathlib import Path
import json
import sys
import unicodedata

HERE = Path(__file__).parent
PUNCTUATION = '.,;:!?«»"“”()।'


def graphemes(text):
    return [text[s.start:s.end] for s in unicodedata.iter_graphemes(text)]


def glen(text):
    return len(graphemes(text))


def pad_end(text, n, fill=' '):
    return text + fill * max(0, n - glen(text))


def pad_start(text, n):
    return ' ' * max(0, n - glen(text)) + text


def pad_center(text, n):
    spare = max(0, n - glen(text))
    return ' ' * (spare // 2) + text + ' ' * (spare - spare // 2)


def options(argv):
    opts = {'width': 24, 'align': 'justify', 'preview': 16, 'find': ''}
    for arg in argv:
        name, eq, value = arg.partition('=')
        n = int(value) if value.lstrip('-').isdigit() else 0
        if name == 'width' and 8 <= n <= 80:
            opts['width'] = n
        elif name == 'preview' and 4 <= n <= 80:
            opts['preview'] = n
        elif name == 'align' and value in ('left', 'right', 'center', 'justify'):
            opts['align'] = value
        elif name == 'find' and value:
            opts['find'] = value
    return opts


def paragraphs(lines):
    out, words = [], []
    for line in lines + ['']:
        ws = line.split()
        if ws:
            words += ws
        elif words:
            out.append(words)
            words = []
    return out


def pieces(words, width):
    out = []
    for w in words:
        g = graphemes(w)
        while len(g) > width:
            out.append(''.join(g[:width - 1]) + '-')
            g = g[width - 1:]
        out.append(''.join(g))
    return out


def wrap(words, width):
    lines, line, used = [], [], 0
    for w in pieces(words, width):
        n = glen(w)
        if line and used + 1 + n > width:
            lines.append(line)
            line, used = [], 0
        used += n if not line else n + 1
        line.append(w)
    if line:
        lines.append(line)
    return lines


def justify(line, width):
    if len(line) < 2:
        return ' '.join(line)
    gaps = len(line) - 1
    spare = width - sum(glen(w) for w in line)
    out = line[0]
    for i in range(1, len(line)):
        out += ' ' * (spare // gaps + (1 if i <= spare % gaps else 0)) + line[i]
    return out


def layout(line, last, align, width):
    text = ' '.join(line)
    if align == 'justify' and not last:
        return justify(line, width)
    if align == 'right':
        return pad_start(text, width)
    if align == 'center':
        return pad_center(text, width)
    return text


def show(words, align, width, out):
    lines = wrap(words, width)
    for i, line in enumerate(lines):
        out.append('|' + pad_end(layout(line, i == len(lines) - 1, align, width), width) + '|')
    out.append('')


def preview(text, n):
    g = graphemes(text)
    if len(g) <= n:
        return text
    return ''.join(g[:n - 1]).rstrip() + '…'


def columns(text, part):
    """grapheme columns where part starts: graphemes beginning before the match"""
    starts = [s.start for s in unicodedata.iter_graphemes(text)]
    found, at = [], 0
    while True:
        k = text.find(part, at)
        if k < 0:
            return found
        col = sum(1 for s in starts if s < k)
        found.append(col)
        if col + 1 > len(starts):
            return found
        at = starts[col + 1] if col + 1 < len(starts) else len(text)


def run(text, argv):
    opts = options(argv)
    w = opts['width']
    lines = text.splitlines()
    if lines and lines[0].startswith('# '):
        title, body = lines[0][2:].strip(), lines[1:]
    else:
        title, body = 'Untitled', lines
    out = []
    out.append(pad_center(title.upper(), w))
    out.append('=' * glen(title.upper()))
    out.append('reversed: ' + ''.join(reversed(graphemes(title))))
    out.append('')
    paras = paragraphs(body)
    for p in paras:
        show(p, opts['align'], w, out)
    if len(paras) > 3:
        for align in ('left', 'right', 'center'):
            if align != opts['align']:
                show(paras[3], align, w, out)
    out.append(f"{len(paras)} paragraphs at width {w}, {opts['align']}")
    for n, words in enumerate(paras):
        t = ' '.join(words)
        longest = max(words, key=glen)
        label = pad_end(f'¶{n + 1}', 4)
        out.append(f"{label}{glen(t):>4} graphemes {len(t.encode()):>4} bytes {len(words):>3} words "
                   f"{len(wrap(words, w)):>2} lines; longest {longest} ({glen(longest)})")
    out.append('')
    if paras:
        out.append('lowercased: ' + ' '.join(paras[-1]).lower())
    out.append('previews:')
    for words in paras:
        out.append('  ' + preview(' '.join(words), opts['preview']))
    counts = {}
    for words in paras:
        for word in words:
            key = word.strip(PUNCTUATION).lower()
            if key:
                counts[key] = counts.get(key, 0) + 1
    ranked = sorted(sorted(counts), key=lambda k: -counts[k])
    out.append('')
    out.append(f'{len(counts)} distinct words; most frequent:')
    for k in ranked[:6]:
        out.append(f'  {pad_end(k, 10, ".")}{counts[k]:>3}')
    if opts['find']:
        f = opts['find']
        out.append('')
        total = 0
        for n, words in enumerate(paras):
            at = columns(' '.join(words), f)
            if at:
                total += len(at)
                out.append(f"`{f}` in ¶{n + 1} at [{' '.join(map(str, at))}]")
        out.append(f'`{f}` found {total} times ({glen(f)} graphemes, {len(f.encode())} bytes)')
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
