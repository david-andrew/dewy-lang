"""Git merge driver for the leaf oracle's shared pool and per-module records."""
import json
import subprocess
import sys
from pathlib import Path

SHARED = '_shared'

DRIVER = 'python3 -m tools.merge_leaf_fixtures %O %A %B %P'


def canonical(value):
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    try:
        text.encode('utf-8')
    except UnicodeEncodeError:
        return json.dumps(value, sort_keys=True, separators=(',', ':'))
    return text


def fixture_text(module, data):
    lines = []
    for key, value in sorted(data.items()):
        body = (canonical(value) if module == SHARED else
                '[\n  ' + ',\n  '.join(map(canonical, value)) + '\n ]')
        lines.append(f' {canonical(key)}: {body}')
    return '{\n' + ',\n'.join(lines) + '\n}\n'


def configure(root):
    """Set the clone's default once, respecting an explicitly configured driver."""
    if (root / '.git').exists():
        setting = 'merge.dewy-leaf.driver'
        current = subprocess.run(['git', 'config', '--get', setting], cwd=root, stdout=subprocess.DEVNULL)
        if current.returncode == 1:
            subprocess.run(['git', 'config', '--local', setting, DRIVER], cwd=root)


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f'duplicate JSON key {key!r}')
        result[key] = value
    return result


def read(path):
    # Git supplies an empty ancestor when both branches added the file.
    text = path.read_text(encoding='utf-8')
    obj = json.loads(text, object_pairs_hook=unique_object) if text else {}
    if not isinstance(obj, dict):
        raise ValueError('expected a JSON object')
    return obj


def merge(module, base, ours, theirs):
    result = {}
    for key in ours.keys() | theirs.keys():
        # Compare canonical JSON: Python would equate true, 1 and 1.0.
        old, left, right = (canonical(side[key]) if key in side else None for side in (base, ours, theirs))
        if module == SHARED:
            if len({value for value in (old, left, right) if value is not None}) > 1:
                raise ValueError(f'shared key {key!r} has different values')
            result[key] = ours[key] if key in ours else theirs[key]
        elif left == right or right == old:
            if key in ours:
                result[key] = ours[key]
        elif left == old:
            if key in theirs:
                result[key] = theirs[key]
        else:
            raise ValueError(f'both branches changed test {key!r}')
    return result


def main(base, ours, theirs, filename):
    try:
        module = Path(filename).stem
        merged = merge(module, *(read(Path(path)) for path in (base, ours, theirs)))
        Path(ours).write_bytes(fixture_text(module, merged).encode('utf-8'))
    except (OSError, ValueError) as error:
        print(f'{filename}: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(*sys.argv[1:]))
