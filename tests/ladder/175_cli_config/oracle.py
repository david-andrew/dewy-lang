"""Independent command-line and config parser for the same tool; run with --write to refresh expected.out."""
from pathlib import Path
import json
import sys

HERE = Path(__file__).parent


def opt(name, short, kind, default, low=0, high=0, choices=(), help=''):
    return dict(name=name, short=short, kind=kind, default=default, low=low, high=high, choices=list(choices), help=help)


COMMANDS = [
    dict(name='build', files=True, help='compile FILEs', opts=[
        opt('jobs', 'j', 'int', '1', 1, 64, help='parallel jobs'),
        opt('release', 'r', 'flag', 'no', help='optimize'),
        opt('target', 't', 'choice', 'linux', choices=['linux', 'mac', 'windows', 'wasm'], help='platform')]),
    dict(name='serve', files=False, help='serve the site', opts=[
        opt('port', 'p', 'int', '8080', 1, 65535, help='port to listen on'),
        opt('host', '', 'text', 'localhost', help='address to bind'),
        opt('open', 'o', 'flag', 'no', help='open a browser')]),
]
VERBOSE = opt('verbose', 'v', 'int', '0', 0, 3, help='more output')


class Problem(Exception):
    pass


def whole(text):
    t = text[1:] if text[:1] in '+-' else text
    return t.isdigit() and t.isascii()


def checked(o, text):
    if o['kind'] == 'int':
        if not whole(text):
            raise Problem(f"--{o['name']} wants a whole number, not '{text}'")
        n = int(text)
        if n < o['low'] or n > o['high']:
            raise Problem(f"--{o['name']} must be from {o['low']} to {o['high']}, not {n}")
        return str(n)
    if o['kind'] == 'flag':
        w = text.lower()
        if w in ('yes', 'true', 'on', '1'):
            return 'yes'
        if w in ('no', 'false', 'off', '0'):
            return 'no'
        raise Problem(f"--{o['name']} is yes or no, not '{text}'")
    if o['kind'] == 'choice' and text not in o['choices']:
        raise Problem(f"--{o['name']} is one of {', '.join(o['choices'])}, not '{text}'")
    return text


def distance(a, b):
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
        prev = row
    return prev[-1]


def unknown(word, opts):
    name = word
    for prefix in ('--', '-'):
        if name.startswith(prefix):
            name = name[len(prefix):]
            break
    name = name.split('=')[0]
    close = [o for o in opts if distance(name, o['name']) <= 2]
    return Problem(f'unknown option {word}' + (f" (did you mean --{close[0]['name']}?)" if close else ''))


def option_named(key, section):
    if key == 'verbose':
        return VERBOSE
    for c in COMMANDS:
        if section in (c['name'], 'defaults') or section.startswith('profile.'):
            for o in c['opts']:
                if o['name'] == key:
                    return o
    return None


def config_in(text, file):
    sections, notes, section = {}, [], ''
    for n, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.startswith('['):
            if not line.endswith(']'):
                notes.append(f'{file}:{n}: unclosed section header')
                continue
            section = line.strip('[]').strip()
            sections.setdefault(section, {})
            continue
        parts = line.split('=')
        if len(parts) != 2 or not section:
            notes.append(f'{file}:{n}: expected KEY = VALUE in a section')
            continue
        key = parts[0].strip()
        o = option_named(key, section)
        if o is None:
            notes.append(f"{file}:{n}: [{section}] has no setting '{key}'")
            continue
        try:
            sections[section][key] = checked(o, parts[1].strip())
        except Problem as p:
            notes.append(f'{file}:{n}: {p}')
    return sections, notes


def words_in(line):
    out, word, quoted, started = [], '', False, False
    for c in line:
        if c == '"':
            quoted, started = not quoted, True
        elif c == ' ' and not quoted:
            if started:
                out.append(word)
            word, started = '', False
        else:
            word, started = word + c, True
    if quoted:
        raise Problem('unterminated quote')
    if started:
        out.append(word)
    return out


def help_text(topic):
    if not topic:
        return '\n'.join(f"{c['name']}: {c['help']}" for c in COMMANDS)
    found = [c for c in COMMANDS if c['name'] == topic]
    if not found:
        raise Problem(f"no help for '{topic}'")
    c = found[0]
    lines = [f"usage: tool [-v] [--profile NAME] {c['name']} [options]{' FILE...' if c['files'] else ''}", f"  {c['help']}"]
    for o in c['opts']:
        flag = f"-{o['short']}, " if o['short'] else '    '
        value = '' if o['kind'] == 'flag' else (' ' + '|'.join(o['choices']) if o['kind'] == 'choice' else ' ' + o['name'].upper())
        lines.append(f"  {flag}--{o['name']}{value}: {o['help']} (default {o['default']})")
    return '\n'.join(lines)


def parse(words, sections):
    verbose, saw, profile, i = 0, False, '', 0
    while i < len(words) and words[i].startswith('-'):
        w = words[i]
        i += 1
        if w == '--verbose':
            verbose, saw = verbose + 1, True
        elif not w.startswith('--') and len(w) > 1 and set(w[1:]) == {'v'}:
            verbose, saw = verbose + len(w) - 1, True
        elif w == '--profile':
            if i >= len(words):
                raise Problem('--profile needs a value')
            profile = words[i]
            i += 1
        elif w.startswith('--profile='):
            profile = w[len('--profile='):]
        else:
            raise unknown(w, [VERBOSE, opt('profile', '', 'text', '')])
    if i >= len(words):
        raise Problem('no command given (build, serve or help)')
    name = words[i]
    i += 1
    if name == 'help':
        return help_text(words[i] if i < len(words) else '')
    found = [c for c in COMMANDS if c['name'] == name]
    if not found:
        close = [c for c in COMMANDS if distance(name, c['name']) <= 2]
        raise Problem(f"unknown command '{name}'" + (f" (did you mean {close[0]['name']}?)" if close else ''))
    command = found[0]
    if profile and f'profile.{profile}' not in sections:
        raise Problem(f"no profile '{profile}' in the config")
    settings = {}
    for o in command['opts'] + [VERBOSE]:
        settings[o['name']] = (o['default'], 'default')
        for section in ('defaults', command['name'], f'profile.{profile}'):
            if o['name'] in sections.get(section, {}):
                settings[o['name']] = (sections[section][o['name']], f'config {section}')
    if saw:
        settings['verbose'] = (checked(VERBOSE, str(verbose)), 'command line')
    files, only = [], False
    opts = command['opts']
    while i < len(words):
        w = words[i]
        i += 1
        if only or not w.startswith('-') or w == '-':
            files.append(w)
            continue
        if w == '--':
            only = True
            continue
        if w.startswith('--'):
            body = w[2:]
            head, has_value, rest = body.partition('=')
            negated = head.startswith('no-')
            match = [o for o in opts if o['name'] == head or (negated and o['kind'] == 'flag' and 'no-' + o['name'] == head)]
            if not match:
                raise unknown(w, opts)
            o = match[0]
            if has_value:
                value = rest
            elif negated:
                value = 'no'
            elif o['kind'] == 'flag':
                value = 'yes'
            else:
                if i >= len(words):
                    raise Problem(f"--{o['name']} needs a value")
                value = words[i]
                i += 1
            if negated and has_value:
                raise Problem(f'--{head} takes no value')
            settings[o['name']] = (checked(o, value), 'command line')
            continue
        cluster = w[1:]
        for k, ch in enumerate(cluster):
            match = [o for o in opts if o['short'] == ch]
            if not match:
                raise unknown('-' + ch, opts)
            o = match[0]
            if o['kind'] == 'flag':
                settings[o['name']] = ('yes', 'command line')
                continue
            rest = cluster[k + 1:]
            if rest:
                value = rest
            else:
                if i >= len(words):
                    raise Problem(f"-{o['short']} needs a value")
                value = words[i]
                i += 1
            settings[o['name']] = (checked(o, value), 'command line')
            break
    if command['files'] and not files:
        raise Problem(f"{command['name']} needs at least one FILE")
    if not command['files'] and files:
        raise Problem(f"{command['name']} takes no arguments, got '{files[0]}'")
    return command, settings, files


def run(text, config_path):
    sections, notes = config_in(config_path.read_text(encoding='utf-8'), config_path.name)
    out = list(notes)
    for line in text.splitlines():
        if not line.strip():
            continue
        out.append(f'$ tool {line}')
        try:
            result = parse(words_in(line), sections)
        except Problem as p:
            out.append(f'  error: {p}')
            continue
        if isinstance(result, str):
            out += [f'  {l}' for l in result.splitlines()]
            continue
        command, settings, files = result
        for o in command['opts'] + [VERBOSE]:
            value, source = settings[o['name']]
            out.append(f"  {o['name']} = {value} ({source})")
        if files:
            out.append('  files: ' + ' '.join(f'"{f}"' if ' ' in f else f for f in files))
    return '\n'.join(out) + '\n'


def main():
    args = json.loads((HERE.parent / 'ladder.json').read_text())['programs'][HERE.name]['args']
    config = Path(args[0].replace('{dir}', str(HERE)))
    got = run((HERE / 'stdin.txt').read_text(encoding='utf-8'), config)
    target = HERE / 'expected.out'
    if '--write' in sys.argv:
        target.write_text(got, encoding='utf-8')
    elif target.read_text(encoding='utf-8') != got:
        sys.exit('expected.out is stale')


if __name__ == '__main__':
    main()
