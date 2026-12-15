"""Check live compiler probes against recorded outputs, or capture replacements for review."""
import argparse
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from tools.merge_leaf_fixtures import SHARED, canonical, fixture_text

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / 'tests' / 'fixtures' / 'leaf_outputs'
MODES = ('expected', 'capture')
SHARED_FIELDS = ('args', 'stdout', 'stderr', 'files')

mode = 'expected'
capture_dir = None
_ordinals = defaultdict(int)
_loaded = {}


def configure(config):
    global mode, capture_dir
    mode = config.getoption('leaf_oracle')
    capture_dir = config.getoption('leaf_capture')
    if mode == 'capture':
        if not capture_dir:
            raise ValueError('--leaf-oracle=capture needs --leaf-capture DIR')
        Path(capture_dir).mkdir(parents=True, exist_ok=True)


def extensions(pair=('dewy',)):
    """Select the live module from a probe's list of source variants."""
    return pair[:1]


def agree(outputs, arguments=(), status=0, directory=None):
    """Check the output of an inline probe against its record."""
    output, = outputs
    return check_value(output, arguments, status, directory)


def check_value(output, arguments=(), status=0, directory=None):
    # (structured output is recorded as its repr)
    data = output if isinstance(output, bytes) else (output if isinstance(output, str) else repr(output)).encode()
    check(arguments, status, data if directory is None else without(directory, data))
    return output


current = None  # (module stem, test name), set by tests/conftest.py for each test


def _current():
    """(module stem, test name, ordinal) of this run within the running test."""
    assert current is not None, 'a leaf probe ran outside a test'
    ordinal = _ordinals[current]
    _ordinals[current] += 1
    return (*current, ordinal)


def record(arguments, status, output):
    # (a test's own directory differs from run to run: an absolute path keeps its name only)
    names = (os.fsdecode(a) for a in arguments)
    return {'args': ['<tmp>/' + Path(a).name if os.path.isabs(a) else a for a in names],
            'status': status, 'stdout': output.decode(errors='surrogateescape')}


def without(directory, output):
    """The output with the test's own directory and the checkout (both differ between runs and machines)
    named <tmp> and <root>: as text, as a flattened file name and as a list of byte values."""
    named = ((directory, b'<tmp>'), (ROOT, b'<root>')) if directory is not None else ((ROOT, b'<root>'),)
    for path, name in ((os.fsencode(place), name) for place, name in named):
        for form in (path, path.replace(b'/', b'_'), ', '.join(map(str, path)).encode()):
            output = output.replace(form, name)
    return output


@lru_cache(maxsize=1)
def _shared(directory):
    path = directory / f'{SHARED}.json'
    return json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}


def _read(module):
    path = FIXTURES / f'{module}.json'
    tests = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    shared = _shared(FIXTURES)
    for runs in tests.values():
        for index, entry in enumerate(runs):
            if isinstance(entry, (str, int)):
                entry = shared[str(entry)]
            run = {}
            for key, value in entry.items():
                if key.startswith('$') and key[1:] in SHARED_FIELDS:
                    run[key[1:]] = shared[value]
                elif key in SHARED_FIELDS and isinstance(value, int) and str(value) in shared:
                    run[key] = shared[str(value)]
                else:
                    run[key] = value
            runs[index] = run
    return tests


def _expected(module):
    if module not in _loaded:
        indexed = defaultdict(list)
        for test, runs in _read(module).items():
            for run in runs:
                indexed[test, tuple(run['args'])].append(run)
        _loaded[module] = indexed
    return _loaded[module]


_logs = []
_recording = set()


def recording(binary, tmp_path, cli=True):
    """A stand-in for binary that records each invocation (tests/leaf_record.py) for check_logs().
    cli: binary is the compiler's command line, which starts the interactive prompt bare."""
    stand_in = Path(tmp_path) / f'leaf-compiler-{len(_logs)}'
    log = stand_in.with_suffix('.jsonl')
    stand_in.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{ROOT / "tests/leaf_record.py"}" '
                        f'"{log}" "{binary}" "{tmp_path}" {int(cli)} "$0" "$@"\n')
    stand_in.chmod(0o755)
    _logs.append(log)
    _recording.add(str(stand_in))
    return stand_in


def recorded(binary):
    """Whether this compiler is a recording stand-in (its sessions are recorded by the caller)."""
    return str(binary) in _recording


def drop_logs():
    _logs.clear()


def check_logs():
    """Hold the invocations the stand-ins recorded in this test to their records."""
    logs = list(_logs)
    _logs.clear()
    for log in logs:
        for line in log.read_text().splitlines() if log.exists() else ():
            check_entry(lambda line=line: json.loads(line))


def check(arguments, status, output):
    """Hold this probe run to its recorded output (or record it, when capturing)."""
    check_entry(lambda: record(arguments, status, output))


# A diagnostic's first line (`at: severity: message`) and its indented notes and help. Records keep
# where each diagnostic is and how severe, and drop its wording, which the golden cases' .err files
# hold (tests/cases), so rewording a message changes no record.
DIAGNOSTIC = re.compile(r'^(?P<at>[^\s:][^:\n]*:\d+:\d+|<unknown>): (?P<severity>error|warning|note|help): .*$')
ADVICE = re.compile(r'^[ \t]+(?:note|help): ')
# What a probe's own error stubs print: `error:12:message`, `fatal:101:message`, `1001:note: message`.
STUB = re.compile(r'^(?P<at>(?:error|warning|warn|note|fatal):(?:-?\d+:)*)[^\d\s:-][^\n]*\s[^\n]*$'
                  r'|^(?P<place>-?\d+:(?:error|warning|note|help)): \S.*$')


# A panic trace names library frames by line (`in pow (math_int.jo:84)`); those lines move whenever the
# library is edited, so records keep the library file and drop its line. Program frames keep theirs.
LIBRARY_FRAME = re.compile(r'(\(|\s)([\w.-]+\.jo):\d+\)')
# The same holds for any library place a diagnostic, note or report names (`<root>/lib/core/rt.jo:741:12`,
# or `lib/prelude/text.dewy:3:13` as a note shows it): both are recorded as `<root>/lib/...`.
LIBRARY_PLACE = re.compile(r'(?:<root>/|(?<![\w/.<>-]))(lib/[^\s:]+):\d+(?::\d+)?')


def wordless(text):
    """Output with each diagnostic's message reduced to its place and severity, and library places and
    panic frames to their file."""
    if ':' not in text:
        return text
    if '.jo:' in text:
        text = LIBRARY_FRAME.sub(r'\1\2)', text)
    kept, inside = [], False
    for line in text.splitlines(keepends=True):
        body = line.rstrip('\r\n')
        end = line[len(body):]
        header = DIAGNOSTIC.match(body)
        if header:
            inside = True
            kept.append(f'{header["at"]}: {header["severity"]}{end}')
            continue
        if inside and body[:1] in (' ', '\t'):
            if not ADVICE.match(body):
                kept.append(line)
            continue
        inside = False
        stub = STUB.match(body)
        kept.append(stub['at'] + end if stub and stub['at'] else stub['place'] + end if stub else line)
    result = ''.join(kept)
    return LIBRARY_PLACE.sub(r'<root>/\1', result) if 'lib/' in result else result


def _wordless_tree(value, key=None):
    if isinstance(value, str):
        return value if key == 'args' else wordless(value)
    if isinstance(value, dict):
        return {k: _wordless_tree(v, key if key == 'args' else k) for k, v in value.items()}
    if isinstance(value, list):
        return [_wordless_tree(v, key) for v in value]
    return value


# A completion reply lists every name in scope, the whole prelude and library included, so it changes
# whenever a library name or form is added. A session record keeps the items it is about (the program's
# own names, the keywords, and the names its source uses: `names` in the entry, from the session's
# documents) in full, and states how many others there were in a power-of-two bucket, with their kinds
# and fields, so the protocol shape of the rest is still held.
LISTED = {'label', 'kind', 'detail', 'documentation', 'sortText'}


def _bucket(count):
    return f'{1 << (count.bit_length() - 1)}+' if count else '0'


def _in_scope_library(item, names):
    """Whether a completion item is a plain scope name (sort group 1) the session's source never uses."""
    return (isinstance(item, dict) and item.get('label') not in names and set(item) <= LISTED
            and str(item.get('sortText', ''))[:1] == '1')


def _reduced_message(message, names):
    result = message.get('result') if isinstance(message, dict) else None
    items = result.get('items') if isinstance(result, dict) else None
    if not isinstance(items, list) or 'isIncomplete' not in result:
        return message
    omitted = [item for item in items if _in_scope_library(item, names)]
    if not omitted:
        return message
    summary = {'count': _bucket(len(omitted)), 'kinds': sorted({i.get('kind') for i in omitted}),
               'fields': [list(f) for f in sorted({tuple(sorted(i)) for i in omitted})]}
    kept = [item for item in items if not _in_scope_library(item, names)]
    return {**message, 'result': {**result, 'items': kept, 'omitted': summary}}


def reduced(entry):
    """An editor session's completion lists without the names its source does not use."""
    names, out = entry.get('names'), entry.get('stdout')
    if names is None or not isinstance(out, list):
        return entry
    names = set(names)
    return {**entry, 'stdout': [_reduced_message(m, names) for m in out]}


def normalized(value):
    """An entry with diagnostics' wording dropped from every output (arguments stay as given) and an
    editor session's completion lists reduced to the names its source uses."""
    return reduced(_wordless_tree(value))


def _compact(entry):
    # Omitted status is zero. Omitted output and file fields are empty.
    return {key: value for key, value in entry.items() if value or key == 'args'}


def check_entry(make):
    """Hold this run's entry (make() builds it) to its record, or record it when capturing."""
    module, test, ordinal = _current()
    got = _compact(normalized(make()))
    if mode == 'capture':
        line = json.dumps({'module': module, 'test': test, 'ordinal': ordinal, 'entry': got})
        target = Path(capture_dir) / f'{os.environ.get("PYTEST_XDIST_WORKER", "main")}-{os.getpid()}.jsonl'
        with target.open('a') as stream:
            stream.write(line + '\n')
        return
    # (a run is found by its arguments, in order among runs with the same arguments, so a test whose
    # inputs come from a directory keeps its records when a case is added beside them)
    key = tuple(got['args'])
    same = _ordinals[(module, test, key)]
    _ordinals[(module, test, key)] += 1
    runs = _expected(module).get((test, key), ())
    assert same < len(runs), (f'{module}::{test} run {ordinal} ({got["args"]}): no recorded output in '
                              f'tests/fixtures/leaf_outputs/{module}.json; record it with '
                              f'--leaf-oracle=capture --leaf-capture DIR, then python3 -m tests.leaf_oracle DIR')
    want = normalized(runs[same])
    assert got == want, f'{module}::{test} run {ordinal} differs from its recorded output:\n got {got}\nwant {want}'


def _write(module, data):
    path = FIXTURES / f'{module}.json'
    if not data:
        path.unlink(missing_ok=True)
        return
    data = fixture_text(module, data).encode('utf-8')
    if not path.exists() or data != path.read_bytes():
        path.write_bytes(data)


KEY_LENGTH = 20


def _intern(values, shared, ids):
    """Store repeated canonical JSON values when a reference saves space."""
    pool = {}
    for value, count in sorted(Counter(values).items()):
        if (len(value) - KEY_LENGTH - 3) * (count - 1) <= KEY_LENGTH + 8:
            continue
        if value not in ids:
            digest = hashlib.sha256(value.encode('utf-8')).hexdigest()
            for length in range(KEY_LENGTH, len(digest) + 1, 4):
                key = digest[:length]
                if key not in shared:
                    ids[value] = key
                    shared[key] = value
                    break
            else:
                raise ValueError(f'leaf fixture hash collision: {digest}')
        pool[value] = ids[value]
    return pool


def _write_fixtures(modules):
    # Keep existing hash lengths across rewrites, including extended collision keys.
    shared = {key: canonical(value) for key, value in _shared(FIXTURES).items()
              if len(key) >= KEY_LENGTH}
    ids = {value: key for key, value in shared.items()}
    fields = _intern((canonical(entry[field]) for tests in modules.values() for runs in tests.values()
                      for entry in runs for field in SHARED_FIELDS if field in entry), shared, ids)

    def pack(entry):
        record = {}
        for key, value in entry.items():
            ref = fields.get(canonical(value)) if key in SHARED_FIELDS else None
            if ref is None:
                record[key] = value
            else:
                record['$' + key] = ref
        return canonical(record)

    packed = {module: {test: [pack(entry) for entry in runs] for test, runs in tests.items()}
              for module, tests in modules.items()}
    entries = _intern((entry for tests in packed.values() for runs in tests.values() for entry in runs),
                      shared, ids)
    for module, tests in packed.items():
        _write(module, {test: [entries[entry] if entry in entries else json.loads(entry) for entry in runs]
                        for test, runs in tests.items()})
    _write(SHARED, {key: json.loads(value) for value, key in (fields | entries).items()})
    _shared.cache_clear()
    _loaded.clear()


def merge(directory, *, replace=False):
    """Fold captured runs into the fixture files. A run captured twice must agree with itself."""
    found = defaultdict(lambda: defaultdict(dict))
    for path in sorted(Path(directory).glob('*.jsonl')):
        for line in path.read_text().splitlines():
            item = json.loads(line)
            runs = found[item['module']][item['test']]
            previous = runs.setdefault(item['ordinal'], item['entry'])
            assert previous == item['entry'], (item['module'], item['test'], item['ordinal'])
    FIXTURES.mkdir(parents=True, exist_ok=True)
    modules = {path.stem: {} if replace else _read(path.stem)
               for path in sorted(FIXTURES.glob('*.json')) if path.stem != SHARED}
    for module, tests in found.items():
        merged = modules.setdefault(module, {})
        for test, runs in tests.items():
            assert sorted(runs) == list(range(len(runs))), (module, test)
            merged[test] = [runs[i] for i in range(len(runs))]
    if found:
        _write_fixtures(modules)
    return sum(len(tests) for tests in found.values())


def normalize():
    """Rewrite every record without diagnostic wording (a branch's records taken from before it)."""
    modules = {path.stem: {test: [_compact(normalized(run)) for run in runs] for test, runs in _read(path.stem).items()}
               for path in sorted(FIXTURES.glob('*.json')) if path.stem != SHARED}
    _write_fixtures(modules)
    return len(modules)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', nargs='?')
    parser.add_argument('--replace', action='store_true', help='remove tests absent from a complete capture')
    parser.add_argument('--normalize', action='store_true',
                        help='drop diagnostic wording from the existing records (no capture needed)')
    args = parser.parse_args()
    if args.normalize:
        print(f'{normalize()} modules normalized')
    if args.directory:
        print(f'{merge(args.directory, replace=args.replace)} tests recorded')
    elif not args.normalize:
        parser.error('give a capture directory or --normalize')
