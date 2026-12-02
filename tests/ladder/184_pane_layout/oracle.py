"""Classify each screen cell by walking from the root to its owning pane."""
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

HERE = Path(__file__).parent


@dataclass
class Node:
    tag: str
    size: tuple
    children: tuple = ()
    weights: tuple = ()


def parse(tokens, gap):
    stack, names = [], set()
    for token in tokens:
        fields = token.split(':')
        if len(fields) != 3:
            raise ValueError(f'expected NAME:W:H or AXIS:P:Q at {token}')
        tag, x, y = fields
        if not re.fullmatch('[0-9]+', x) or not re.fullmatch('[0-9]+', y):
            raise ValueError(f'invalid number in {token}')
        p, q = int(x), int(y)
        if tag in ('row', 'col'):
            if p + q == 0:
                raise ValueError('a split needs positive total weight')
            if len(stack) < 2:
                raise ValueError(f'{tag} needs two panes')
            a, b = stack[-2:]
            aw, ah = a.size
            bw, bh = b.size
            minimum = (aw + bw + gap, max(ah, bh)) if tag == 'row' else (max(aw, bw), ah + bh + gap)
            stack[-2:] = [Node(tag, minimum, (a, b), (p, q))]
        else:
            if not re.fullmatch('[A-Z]', tag):
                raise ValueError(f'invalid pane {tag}')
            if tag in names:
                raise ValueError(f'duplicate pane {tag}')
            if min(p, q) == 0:
                raise ValueError(f'{tag} needs positive dimensions')
            names.add(tag)
            stack.append(Node(tag, (p, q)))
    if len(stack) != 1:
        raise ValueError(f'expected one layout, found {len(stack)}')
    return stack.pop()


def cell(node, extent, coord, gap):
    """Carry only the subrectangle containing this pixel, in local coordinates."""
    while node.children:
        axis = 0 if node.tag == 'row' else 1
        a, b = node.children
        p, q = node.weights
        extra = extent[axis] - node.size[axis]
        # Give the second child the ceiling of its share.
        bsize = b.size[axis] + (extra * q + p + q - 1) // (p + q)
        offset = extent[axis] - bsize
        if coord[axis] >= offset:
            coord[axis] -= offset
            extent[axis] = bsize
            node = b
        elif coord[axis] < offset - gap:
            extent[axis] = offset - gap
            node = a
        else:
            return '.', 0, 0
    return node.tag, *coord


def compose(w, gap):
    if len(w) < 4:
        raise ValueError('expected view NAME WIDTH HEIGHT and a layout')
    for name, field in zip(('width', 'height'), w[2:4]):
        if not re.fullmatch('[0-9]+', field):
            raise ValueError(f'invalid screen {name}')
    width, height = map(int, w[2:4])
    if not (1 <= width <= 80 and 1 <= height <= 32):
        raise ValueError('screen must fit 80 by 32 cells')
    root = parse(w[4:], gap)
    mw, mh = root.size
    if width < mw or height < mh:
        raise ValueError(f'needs {mw} by {mh}, has {width} by {height}')
    pixels = [[cell(root, [width, height], [x, y], gap) for x in range(width)] for y in range(height)]
    lines = [f'{w[1]}: {width} by {height}, minimum {mw} by {mh}']
    lines += ['  |' + ''.join(glyph for glyph, _, _ in row) + '|' for row in pixels]
    return pixels, lines


def pointer(words, pixels):
    if len(words) != 3:
        return 'expected at X Y'
    for label, num in zip('xy', words[1:]):
        if not re.fullmatch('[+-]?[0-9]+', num):
            return f'invalid {label}'
    x, y = map(int, words[1:])
    if pixels is None:
        return 'no screen'
    owner = 'outside'
    if 0 <= y < len(pixels) and 0 <= x < len(pixels[y]):
        name, px, py = pixels[y][x]
        owner = 'gutter' if name == '.' else f'{name} local {px},{py}'
    return f'at {x},{y}: {owner}'


def run(text, args):
    gap, pixels, lines = 1, None, []
    for arg in args:
        if (m := re.fullmatch('gap=([+-]?[0-9]+)', arg)) and 0 <= int(m[1]) <= 3:
            gap = int(m[1])
        else:
            lines.append(f'ignored `{arg}`')
    for n, line in enumerate(text.splitlines(), 1):
        words = line.split()
        if not words or words[0].startswith('#'):
            continue
        try:
            if words[0] == 'view':
                pixels, screen_lines = compose(words, gap)
                lines.extend(screen_lines)
            elif words[0] == 'at':
                lines.append(pointer(words, pixels))
            else:
                raise ValueError(f'unknown command {words[0]}')
        except ValueError as exc:
            lines.append(f'line {n}: {exc}')
    return ''.join(line + '\n' for line in lines)


if __name__ == '__main__':
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    output = run((HERE / 'stdin.txt').read_text(), args)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(output)
    elif target.read_text() != output:
        sys.exit('expected.out is stale')
