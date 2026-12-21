"""Build a live leaf driver once and run each input in a fresh process."""
import os
import re
import subprocess
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from tests import leaf_oracle, whole_oracle
from tests.compiler_modules import module_text
from tests.driver_cache import build_driver
from tests.module_redirects import module_rewriter
from tests.selfhost_effect_double import effect_services, moved_state_doubles, moved_state_reals
from tests.support import ROOT
from tests.waiting import patience


@dataclass(frozen=True)
class LeafDriver:
    binary: Path
    # (a whole-compiler graph prints program images; its oracle is the program's own behaviour)
    probe: bool = True
    run_outputs: bool = True

    def compare(self, arguments=(), status=0, *, with_stderr=False):
        ran = subprocess.run([self.binary, *arguments], capture_output=True, timeout=patience(60), check=False)
        assert ran.returncode == status, ran.stdout[-6000:] + ran.stderr
        output = ran.stdout + ran.stderr if with_stderr else ran.stdout
        if self.probe:
            leaf_oracle.check(arguments, status, output)
        else:
            leaf_oracle.check_entry(lambda: self.whole_outcome(arguments, ran))
        return output

    def whole_outcome(self, arguments, ran):
        """A whole compiler run as `build SOURCE -o TARGET ...` prints its output, then the program image."""
        if len(arguments) < 4 or arguments[0] != 'build' or arguments[2] != '-o':
            # (another command: the directory of the first file it names outside the checkout is the test's)
            named = [Path(a) for a in arguments if os.path.isabs(a) and not Path(a).is_relative_to(ROOT)]
            return whole_oracle.build(arguments, ran.returncode, ran.stdout, ran.stderr, (),
                                      named[0].parent if named else None)
        target = Path(arguments[3])
        files = whole_oracle.outputs(target)
        image = target.read_bytes() if target in files else b''
        stdout = ran.stdout.removesuffix(image + b'\n') if image else ran.stdout
        return whole_oracle.build(arguments, ran.returncode, stdout, ran.stderr, files, target.parent,
                                  run_outputs=self.run_outputs)


def redirected(stem, *modules, to='driver.jo'):
    """A leaf whose imports from `modules` name the driver instead: the driver defines their
    doubles under the real names (shared state and host functions alike)."""
    text = module_text(ROOT / f'compiler/{stem}.dewy')
    for module in modules:
        assert f'p"{module}"' in text, (stem, module)
    return {stem: {'dewy': to_driver(text, modules, to)}}


def to_driver(text, modules, to='driver.jo'):
    """The text with its imports from `modules` naming `to` instead."""
    for module in modules:
        text = text.replace(f'p"{module}"', f'p"{to}"')
    return text


def build_leaf_driver(compiler, release, driver, extra_stems=(), doubles=None, jo_doubles=None, *, services):
    # doubles: {stem: {extension: text}}, modules standing in for compiler ones; jo_doubles:
    # {file: text}, Jo modules a Dewy module imports by file name, in both builds.
    # Supply the resolver's direct services to every derived leaf driver.
    arguments = getattr(jo_doubles, 'arguments', ())
    run_outputs = getattr(jo_doubles, 'run_outputs', True)
    if arguments:
        driver = jo_doubles.runtime_driver(driver)
    jo_doubles = dict(jo_doubles or {})
    # (a whole compiler supplies every service itself)
    for module, functions in () if 'main.jo' in jo_doubles else services.items():
        text = jo_doubles.get(module, "use 'driver.jo'\nuse 'checker_resolve.dewy'\n")
        if module == 'effects.jo' and 'struct EffectSummary:' in text:
            continue
        for name, definition in functions.items():
            # (a driver that defines the service itself is its home)
            if not re.search(r'(?m)^' + re.escape(name) + r'\s*=', text + '\n' + driver):
                text += definition + '\n'
        if "use 'checker_resolve.dewy'" not in text:
            text = "use 'checker_resolve.dewy'\n" + text
        if "use 'driver.jo'" not in text:
            text = "use 'driver.jo'\n" + text
        jo_doubles[module] = text
    doubles = doubles or {}
    stems = ('node_store', 'source_types', 'checker_types', 'checker_state', 'checker_tokens',
             'refinement_types', 'refine_predicates', 'refine_queries', 'intervals', 'refine_intervals',
             'packed_bits', 'type_queries',
             'type_intern', 'type_inference', 'type_constructors', 'type_labels',
             'type_unions', 'checker_alias', 'checker_resolve', 'checker_coerce') + tuple(doubles) + extra_stems
    if ('main.jo' not in jo_doubles and 'checker_expr' in stems
            and 'intrinsic_expressions' not in stems and 'expr.jo' in jo_doubles):
        # The isolated call checker has no bundled JSON writer to specialize.
        expr = jo_doubles['expr.jo']
        if 'json_ordered_call = ' not in expr:
            jo_doubles['expr.jo'] = expr + '\njson_ordered_call = (n: int, called: int): return\n'
    if 'main.jo' not in jo_doubles and 'unpack_branches' not in stems:
        jo_doubles.setdefault('unpack_branches.dewy', 'unpack_join=(n:int64 expected:int64):>int64=>expected\n')
    # Isolated checker drivers have no bundled iteration module or borrowed parameters.
    if 'main.jo' not in jo_doubles and 'iterable_parameters' not in stems:
        jo_doubles.setdefault('iterable_parameters.dewy', """
const IT_LOCAL=134217728
const IT_PARAM=134217728
let iterable_decl:int64=0
iterable_reset=():>void=>{}
iterable_elem=(t:int64):>int64=>0
iterable_cost=(a:int64 elem:int64 @binds:array<int64>):>int64=>-1
iterable_match=(a:int64 pat:int64 @binds:array<int64>):>int64=>-1
iterable_binds=(d:int64 args:array<int64> base:array<int64>):>array<int64>=>base
iterable_local=(l:int64 pos:int64 t:int64):>int64=>0
iterable_read=(n:int64 l:int64):>void=>{}
iterable_mark=():>int64=>0
iterable_end=(mark:int64):>void=>{}
iterable_wrap=(a:int64 pt:int64):>void=>{}
iterable_loop=(call:int64 n:int64 t:int64):>int64=>0
iterable_literal=(n:int64 ex:int64):>void=>{}
iterable_parallel=(call:int64):>void=>{}
iterable_signature=<T>(d:int64 @sig:T):>void=>{}
""")
    # These isolated resolver drivers have no nominal error hierarchy.
    if 'main.jo' not in jo_doubles:
        jo_doubles.setdefault('one_off_errors.dewy',
            'let open_error_locals:dict<int64 array<int64>>=[]\n'
            'open_error_local_branches=(n:int64 bases:array<int64>):>void=>{}\n'
            'open_error_local_start=(s:int64 t:int64):>void=>{}\n'
            'open_error_local_target=(n:int64 expected:int64 value:int64):>int64=>expected\n'
            'let open_error_returns:dict<int64 array<int64>>=[]\n'
            'open_error_return=(f:int64 s:int64):>void=>{}\n'
            'open_error_admit_type=(f:int64 t:int64):>void=>{}\n'
            'open_error_tail_join=(n:int64 left:int64 right:int64 expected:int64):>int64=>expected\n'
            'open_error_self_signature=(f:int64 ft:int64):>int64=>ft\n'
            'resolve_error_row=(lhs:int64 row:int64 at:int64):>int64=>0\n'
            'error_message_value=(n:int64 arg:int64 expected:int64):>int64=>0\n')
    # These isolated resolver drivers have no passing of `@x` for a refined mutable parameter.
    if 'main.jo' not in jo_doubles and 'mut_widen' not in stems:
        jo_doubles.setdefault('mut_widen.dewy',
            'mut_widen_eligible=(a:int64 pt:int64 storage:int64):>bool=>false\n'
            'mut_widen_apply=(a:int64 pt:int64):>void=>{}\n'
            'mut_lend_eligible=(a:int64 pt:int64 storage:int64):>bool=>false\n'
            'mut_lend_apply=(a:int64 storage:int64):>void=>{}\n'
            'mut_widen_wrap=(n:int64 decls_mark:int64 places_mark:int64 r:int64):>int64=>r\n'
            'let mut_lend_value_calls:int64=0\n')
    # These isolated leaves have no inferred list declarations. The complete
    # compiler exercises local and global rechecking in the inference tests.
    if 'main.jo' not in jo_doubles:
        if ('checker_loops' in stems or 'checker_for_loops' in stems) and 'checker_loop_routes' not in stems:
            jo_doubles.setdefault('checker_loop_routes.dewy',
                'value_loop_open=(loop_:int64):>int64=>0\n'
                'value_loop_validate=(mark:int64 loop_:int64):>void=>{}\n'
                'value_loop_close=(mark:int64):>void=>{}\n')
        if 'integer_list_inference' not in stems:
            jo_doubles.setdefault('integer_list_inference.dewy',
                'let list_sites:dict<int64 int64>=[]\n'
                'list_local_hint=(d:int64 owner:int64 block:int64):>int64=>0\n'
                'empty_dict_hint=(d:int64 block:int64):>int64=>0\n'
                'return_fill_hint=(d:int64 block:int64 start_idx:int64 ret0:int64 inst:int64):>int64=>0\n'
                'return_local_hint=(d:int64 block:int64 start_idx:int64 ret0:int64 inst:int64):>int64=>0\n'
                'list_expected=(owner:int64 pos:int64):>int64=>0\n')
        if 'decimal_ops' not in stems:
            if 'decimals.jo' in jo_doubles:
                for name, definition in {
                    'decimal_root': 'decimal_root = () -> int: 0',
                    'list_argument': 'list_argument = (n: int, t: int, commit: bool) -> bool: false',
                }.items():
                    if f'{name} = ' not in jo_doubles['decimals.jo']:
                        jo_doubles['decimals.jo'] += definition + '\n'
            jo_doubles.setdefault('decimal_ops.dewy',
                'decimal_root=():>int64=>0\n'
                'list_argument=(n:int64 t:int64 commit:bool):>bool=>false\n')
    # Snapshot behavior is exercised by the full compiler differential. Other
    # leaf drivers have no marked literal blocks and need only its interface.
    if 'literal_snapshots' not in stems and 'main.jo' not in jo_doubles:
        jo_doubles.setdefault('literal_snapshots.dewy',
            'literal_snapshot_context=(_block:int64 _expected:int64):>void=>{return}\n'
            'literal_snapshot_argument=(_block:int64):>int64=>0\n'
            'literal_sequence_context=(_block:int64 _expected:int64):>void=>{return}\n')
        jo_doubles.setdefault('literal_snapshots.jo',
            'literal_snapshot_context = (block: int, expected: int): return\n'
            'literal_snapshot_argument = (block: int) -> int: 0\n'
            'literal_sequence_context = (block: int, expected: int): return\n')
    # General value-parameter behavior is covered by whole-compiler twins.
    # Isolated resolver drivers have no integer-bound type symbols.
    if 'type_value_arguments' not in stems and 'main.jo' not in jo_doubles:
        jo_doubles.setdefault('type_value_arguments.dewy',
            'parameterized_array_type=(_node:int64 _element:int64):>int64=>0\n'
            'integer_parameter_literal=(_node:int64):>int64=>0\n'
            'integer_parameter_type=(_node:int64):>int64=>0\n')
        jo_doubles.setdefault('type_value_arguments.jo',
            'parameterized_array_type = (node: int, element: int) -> int: 0\n'
            'integer_parameter_literal = (node: int) -> int: 0\n'
            'integer_parameter_type = (node: int) -> int: 0\n')
    sources = tuple((f'{stem}.dewy', doubles[stem]['dewy'] if stem in doubles else
                     module_text(ROOT / f'compiler/{stem}.dewy')) for stem in stems)
    modules = _graph(stems, sources, tuple(jo_doubles.items()), driver)
    return LeafDriver(build_driver(compiler, modules, release), 'main.jo' not in jo_doubles, run_outputs)


def isolated_source(text, doubles=None, present=None, served=()):
    """A compiler leaf copied into an isolated probe: its imports of compiler Jo state, and (given the
    modules `present`) of Dewy modules the probe lacks, name the probe's double where one defines
    them, else the driver, which does. Imports of names `served` (by the probe's own later rewrites)
    stay as they are."""
    doubles = doubles or {}
    def route(m):
        module = m.group(1)
        if module.endswith('.dewy') and (present is None or module in present or module in doubles
                                         or set(m.group(2).split()) <= set(served)):
            return m.group(0)
        return _from_driver(module, m.group(2).split(), doubles)
    return re.sub(r'(?m)^from p"(\w+\.(?:jo|dewy))" import \(([^)\n]*)\)$', route, text)


def _from_driver(module, names, modules):
    """Import lines for `names` from `module`: the ones its double does not define come from the driver."""
    double = modules.get(module, '')
    own = [n for n in names if re.search(r'(?m)^(?:const |struct |enum |let )?' + re.escape(n) + r'\b\s*[=:(]', double)]
    rest = [n for n in names if n not in own]
    lines = [f'from p"{module}" import ({" ".join(own)})'] if own else []
    return '\n'.join(lines + ([f'from p"driver.jo" import ({" ".join(rest)})'] if rest else []))


def _state_defaults(sources, modules, driver, doubles=()):
    """The driver, given the compiler's own declaration of each piece of state a leaf imports from
    Jo, or from a Dewy module the build lacks, that neither a double nor the driver defines."""
    defaults = {}
    for text in sources:
        for module, names in re.findall(r'(?m)^from p"(\w+\.(?:jo|dewy))" import \(([^)\n]*)\)$', text):
            # (a Dewy double gives the driver only what it lacks)
            if module.endswith('.dewy') and module in modules and module not in doubles:
                continue
            for name in names.split():
                defined = r'(?m)^(?:const |struct |enum |let )?' + re.escape(name) + r'\b\s*[=:(]'
                if name in defaults or any(re.search(defined, t) for t in (modules.get(module, ''), driver)):
                    continue
                declaration = _declaration(module, name)
                if declaration:
                    defaults[name] = declaration
    if not defaults:
        return driver
    # (first, so that the driver's functions may assign them)
    return '\n'.join(defaults.values()) + '\n' + driver


def _declaration(module, name):
    """The compiler's Jo declaration of a piece of state, from its Jo or Dewy home (simple types only)."""
    found = _declaration_in(module, name)
    if found is None and _function_homes().get(name, module) != module:
        # (a service an isolated harness redirected to a double's home)
        found = _declaration_in(_function_homes()[name], name)
    return found


@lru_cache(maxsize=None)
def _function_homes():
    """Each compiler function's home file, by name."""
    homes = {}
    for path in sorted((ROOT / 'compiler').glob('*.dewy')):
        for name in re.findall(r'(?m)^(\w+)=\(', _module_source(path)):
            homes.setdefault(name, path.name)
    return homes


def _declaration_in(module, name):
    stem = module.rsplit('.', 1)[0]
    jo, dewy = ROOT / 'compiler' / f'{stem}.jo', ROOT / 'compiler' / f'{stem}.dewy'
    if jo.exists():
        found = re.search(r'(?m)^' + re.escape(name) + r'(?:\s*:[^=\n]+)?(?:\s*=\s*([^\n]*))?$', _module_source(jo))
        if found and not (found.group(1) or '').startswith('('):
            return re.sub(r'\s+#.*$', '', found.group(0))
        function = re.search(r'(?m)^' + re.escape(name) + r' = (\([^)\n]*\))(?:\s*->\s*(\w+))?:', _module_source(jo))
        if function:
            defaults = {None: 'pass', 'int': '0', 'bool': 'false', 'str': '""'}
            if function.group(2) in defaults:
                ret = f' -> {function.group(2)}' if function.group(2) else ''
                return f'{name} = {function.group(1)}{ret}: {defaults[function.group(2)]}'
    if dewy.exists():
        found = re.search(r'(?m)^let ' + re.escape(name) + r':([^=\n]+)=(.*?)(?:\s+#.*)?$', _module_source(dewy))
        if found:
            kind, value = _jo_type(found.group(1).strip()), found.group(2).strip()
            if kind and re.fullmatch(r'-?\d+|true|false|""', value):
                return f'{name}: {kind} = {value}'
            if kind and re.fullmatch(r'\[\[?\]\]?|(?:array|dict)<.*>\(\)', value):
                if value == '[[]]':
                    return f'{name}: {kind} = [[]]'
                return f'{name}: {kind}'
            # (a record, or an array holding one zero record: the Jo zero value)
            record = re.fullmatch(r'(\[)?([A-Z]\w*)\[\](\])?', value)
            if record and bool(record[1]) == bool(record[3]) and found.group(1).strip() in (record[2], f'array<{record[2]}>'):
                return f'{name}: {kind} = [{record[2]}()]' if record[1] else f'{name} = {record[2]}()'
        return _function_stub(name, _module_source(dewy))
    return None


def _function_stub(name, source):
    """A do-nothing Jo stand-in for a Dewy function no double or driver defines: an isolated
    probe that never reaches the service still links (scalar signatures only)."""
    found = re.search(r'(?m)^' + re.escape(name) + r'=\(([^)]*)\):>([\w<> ]+?)=>', source)
    if not found:
        return None
    params = []
    for part in re.findall(r'(@?\w+):((?:\w+<[^>]*>)|\w+)(?:=\S+)?', found.group(1)):
        kind = 'int' if re.fullmatch(r'\w*Word', part[1]) else _jo_type(part[1]) or (
            part[1] if re.fullmatch(r'[A-Z]\w*', part[1]) else None)
        if not kind:
            return None
        params.append(f'{part[0][1:]}: mut {kind}' if part[0].startswith('@') else f'{part[0]}: {kind}')
    ret = found.group(2).strip()
    signature = f'{name} = ({", ".join(params)})'
    if ret == 'void':
        return signature + ': pass'
    kind = 'int' if re.fullmatch(r'\w*Word', ret) else _jo_type(ret)
    defaults = {'int': '0', 'i32': 'i32(0)', 'bool': 'false', 'str': '""'}
    if kind in defaults:
        return f'{signature} -> {kind}: {defaults[kind]}'
    # (a record of the probe's own leaves: its zero value)
    return f'{signature} -> {ret}: {ret}()' if re.fullmatch(r'[A-Z]\w*', ret) else None


def _jo_type(kind):
    """A Dewy type spelled in Jo (scalars, arrays and maps of them), or None."""
    scalars = {'int64': 'int', 'bool': 'bool', 'string': 'str', 'int32': 'i32'}
    if kind in scalars:
        return scalars[kind]
    inner = re.fullmatch(r'array<(.+)>', kind)
    if inner:
        element = scalars.get(inner[1]) or (inner[1] if re.fullmatch(r'\w+', inner[1]) else _jo_type(inner[1]))
        return f'{element}[]' if element else None
    pair = re.fullmatch(r'dict<(\w+) (\w+)>', kind)
    if pair and pair[1] in scalars and pair[2] in scalars:
        return f'{{{scalars[pair[1]]}: {scalars[pair[2]]}}}'
    return None


@lru_cache(maxsize=None)
def _module_source(path):
    return path.read_text()


@lru_cache(maxsize=64)
def _graph(stems, sources, jo_doubles, driver):
    jo_doubles = dict(jo_doubles)
    rewrite = module_rewriter(effect_services, jo_doubles)
    modules = {name: rewrite(text) for name, text in sources}
    modules.update((name, rewrite(text)) for name, text in jo_doubles.items())
    # Control-storage joins are host context in isolated checker drivers;
    # full compiler differentials cover their lexical and DA integration.
    if 'scope_joins' not in stems:
        modules['scope_joins.dewy'] = ('scope_join_begin=(n:int64):>int64=>0\n'
                                       'scope_join_end=(n:int64 state:int64 t:int64):>void=>{}\n'
                                       'scope_join_decl=(s:int64 l:int64 t:int64):>void=>{}\n'
                                       'scope_join_pattern=(s:int64):>void=>{}\n'
                                       'scope_call_alias=(n:int64 name:int64 symbol:int64 local:int64):>int64=>name\n'
                                       'scope_call_owns=(t:int64):>bool=>false\n'
                                       'scope_call_prepare=(n:int64):>int64=>n\n')
        modules['scope_joins.jo'] = ('scope_join_begin = (n: int) -> int: 0\n'
                                     'scope_join_end = (n: int, state: int, t: int): pass\n'
                                     'scope_join_decl = (s: int, l: int, t: int): pass\n'
                                     'scope_join_pattern = (s: int): pass\n'
                                     'scope_call_alias = (n: int, name: int, symbol: int, local: int) -> int: name\n'
                                     'scope_call_owns = (t: int) -> bool: false\n'
                                     'scope_call_prepare = (n: int) -> int: n\n')
    if 'main.jo' not in jo_doubles:
        driver = _state_defaults([modules[name] for name, _ in sources], modules, driver, jo_doubles)
    # (a leaf's import of compiler Jo state, or of a Dewy module the build lacks, that no double
    # defines names the driver, which does)
    for name, _ in sources:
        modules[name] = re.sub(r'(?m)^from p"(\w+\.(?:jo|dewy))" import \(([^)\n]*)\)$',
                               lambda m: m.group(0) if m.group(1).endswith('.dewy') and m.group(1) in modules
                               and m.group(1) not in jo_doubles
                               else _from_driver(m.group(1), m.group(2).split(), modules), modules[name])
    modules['driver.jo'] = moved_state_reals(moved_state_doubles(''.join(f"use '{s}.dewy'\n" for s in stems) + driver, jo_doubles), modules)
    return modules
