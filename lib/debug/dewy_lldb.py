# lldb formatters for Dewy programs built with `dewy build -g`: every value shows as
# Dewy prints it inside a container (`"{[value]}"`): a string quoted, an array
# or record as its literal, an optional or union as its value, an `int` as its
# number (word or BigInt). Load them with
#     lldb -o "command script import <dewy>/lib/debug/dewy_lldb.py" ./program
# (or put that command in ~/.lldbinit; CodeLLDB in VS Code: "initCommands").
#
# A string or an array is a pointer to [rc][len][cap][data...] (null: empty); an
# optional `T?` is its value followed by a flag, except `int?` and `ptr<T>?`, which
# are one word (zero: none; an `int?` word has its low bit flipped; a `ptr<T>?` is
# the pointer); a field whose type holds the
# record it is in (next: Node?) is a pointer to [rc][value] (null: none). An
# `int` is a word: even, the value shifted left one bit; odd, one more than the
# address of a one-element BigInt array header ([sign:int64 limbs:array<uint64>],
# each limb 32 bits of the magnitude, least significant first).
import struct

import lldb

LIMIT = 200         # elements shown of a long array
TEXT_LIMIT = 10000  # bytes shown of a long string
DATA = 24           # where the elements start, after rc, len and cap
MASK = (1 << 64) - 1
CHILDREN = 1000     # parts an array opens to
DEPTH = 16          # nesting shown before `…`


def _word(process, address):
    err = lldb.SBError()
    w = process.ReadUnsignedFromMemory(address, 8, err)
    if not err.Success():
        raise ValueError("unreadable memory")
    return w


def _signed(w):
    return w - (1 << 64) if w >> 63 else w


def _length(process, pointer):
    if pointer == 0:
        return 0
    n = _signed(_word(process, pointer + 8))
    return n if 0 < n < (1 << 40) else 0


def _text(process, pointer):
    n = _length(process, pointer)
    if n == 0:
        return '""'
    err = lldb.SBError()
    raw = process.ReadMemory(pointer + DATA, min(n, TEXT_LIMIT), err)
    if not err.Success():
        return "<unreadable>"
    text = raw.decode("utf-8", "replace").replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return '"' + text + ('..."' if n > TEXT_LIMIT else '"')


def tagged_int(process, word):
    """the value of an `int` word"""
    if word & 1 == 0:
        return _signed(word) >> 1
    big = ((word - 1) & MASK) + DATA
    sign = _signed(_word(process, big))
    limbs = _word(process, big + 8)
    value = 0
    for i in range(_length(process, limbs)):
        value += _word(process, limbs + DATA + 8 * i) << (32 * i)
    return -value if sign < 0 else value


def _fields(t):
    return [t.GetFieldAtIndex(i).GetName() for i in range(t.GetNumberOfFields())]


RANGE = ["_first", "_stride", "_count", "_up", "_empty"]
FRACTION = ["numerator", "denominator", "_shown"]
DICTIONARY = ["__keys", "vals", "slots", "hashes", "gone", "ngone"]


def _float(v, size):
    """a float, with the fewest digits that give it back"""
    err = lldb.SBError()
    if size == 8:
        return repr(v.GetData().GetDouble(err, 0))
    x = v.GetData().GetFloat(err, 0)
    for digits in range(1, 10):
        text = "%.*g" % (digits, x)
        if struct.pack("f", float(text)) == struct.pack("f", x):
            return repr(float(text))
    return repr(x)


def _function(v):
    """a function value: the name of its code"""
    code = v.GetChildMemberWithName("code").GetValueAsUnsigned(0)
    if code == 0:
        return "none"
    symbol = v.GetTarget().ResolveLoadAddress(code).GetSymbol()
    return "<function %s>" % symbol.GetName() if symbol.IsValid() else "<function>"


def _range(v):
    first, stride, count = (v.GetChildMemberWithName(n).GetValueAsSigned(0) for n in RANGE[:3])
    if v.GetChildMemberWithName("_empty").GetValueAsUnsigned(0):
        return "[%d..%d)" % (first, first)
    step = stride if v.GetChildMemberWithName("_up").GetValueAsUnsigned(1) else -stride
    last = first + (count - 1) * step
    return "[%d..%d]" % (first, last) if step == 1 else "[%d,%d..%d]" % (first, first + step, last)


def _fraction(v):
    n, d = (int(show(v.GetChildMemberWithName(f))) for f in FRACTION[:2])
    if v.GetChildMemberWithName("_shown").GetValueAsUnsigned(0) == 1 and d:
        rest = d
        for p in (2, 5):
            while rest % p == 0:
                rest //= p
        if rest == 1:  # (a decimal)
            places = 0
            while 10 ** places % d:
                places += 1
            digits = "%0*d" % (places + 1, abs(n) * 10 ** places // d)
            whole = digits[:-places] + "." + digits[-places:] if places else digits
            return "-" + whole if n < 0 else whole
    return str(n) if d == 1 else "%d/%d" % (n, d)


def _element_type(t):
    """an array pointer's element type, from its header's flexible data member"""
    header = t.GetCanonicalType().GetPointeeType()
    for i in range(header.GetNumberOfFields()):
        f = header.GetFieldAtIndex(i)
        if f.GetName() == "data":
            return f.GetType().GetArrayElementType()
    return None


def _array(v, pointer, elem, depth):
    process = v.GetProcess()
    n = _length(process, pointer)
    if n == 0 or elem is None or not elem.IsValid():
        return "[]"
    shown = min(n, LIMIT)
    size = elem.GetByteSize()
    items = [show(v.CreateValueFromAddress("[%d]" % i, pointer + DATA + i * size, elem), depth + 1) for i in range(shown)]
    return "[" + " ".join(items) + (" …" if n > shown else "") + "]"


def show(v, depth=0):
    """a value as Dewy text"""
    if depth > DEPTH:
        return "…"
    v = v.GetNonSyntheticValue()
    t = v.GetType()
    name = t.GetName() or ""
    if name.startswith("secret<") or name.startswith("secret["):
        return "<redacted>"
    if t.IsTypedefType() and name.startswith("int<"):  # (a refined `int`)
        name = t.GetTypedefedType().GetName() or ""
    c = t.GetCanonicalType()
    process = v.GetProcess()
    if name.endswith("?") and (c.GetTypeClass() == lldb.eTypeClassBuiltin or (
            c.IsPointerType() and not (c.GetPointeeType().GetName() or "").endswith(" box"))):
        word = v.GetValueAsUnsigned(0)
        if word == 0:
            return "none"
        return "0x%x" % word if c.IsPointerType() else str(tagged_int(process, word ^ 1))
    # (lldb calls an int32 "int" too)
    if name == "int" and c.GetTypeClass() == lldb.eTypeClassBuiltin and c.GetByteSize() == 8:
        return str(tagged_int(process, v.GetValueAsUnsigned(0)))
    if name == "string":
        return _text(process, v.GetValueAsUnsigned(0))
    if c.IsPointerType():
        target = c.GetPointeeType()
        tname = target.GetName() or ""
        pointer = v.GetValueAsUnsigned(0)
        if tname.endswith(" box"):
            if pointer == 0:
                return "none"
            inner = target.GetFieldAtIndex(1).GetType()
            return show(v.CreateValueFromAddress("value", pointer + 8, inner), depth + 1)
        if tname.endswith(" header") or name.startswith("array<"):
            return _array(v, pointer, _element_type(t), depth)
        return v.GetValue() or ""
    if c.GetTypeClass() == lldb.eTypeClassBuiltin:
        if c.GetBasicType() == lldb.eBasicTypeBool:
            return "true" if v.GetValueAsUnsigned(0) else "false"
        if c.GetBasicType() in (lldb.eBasicTypeFloat, lldb.eBasicTypeDouble):
            return _float(v, c.GetByteSize())
        if c.GetByteSize() == 1:  # (else shown as a character)
            signed = c.GetBasicType() in (lldb.eBasicTypeChar, lldb.eBasicTypeSignedChar)
            return str(v.GetValueAsSigned(0) if signed else v.GetValueAsUnsigned(0))
        return v.GetValue() or ""
    if c.GetTypeClass() == lldb.eTypeClassEnumeration:
        return v.GetValue() or ""
    if c.GetTypeClass() == lldb.eTypeClassArray:
        return "[" + " ".join(show(v.GetChildAtIndex(i), depth + 1) for i in range(v.GetNumChildren())) + "]"
    if not c.IsAggregateType():
        return v.GetValue() or ""
    fields = _fields(c)
    if fields == ["value", "has"] and name.endswith("?"):
        has = v.GetChildMemberWithName("has").GetValueAsUnsigned(0)
        return show(v.GetChildMemberWithName("value"), depth + 1) if has else "none"
    if fields == DICTIONARY:
        return _dict(v, depth)
    if fields == ["code", "env"]:
        return _function(v)
    if fields == RANGE:
        return _range(v)
    if sorted(fields) == sorted(FRACTION):
        return _fraction(v)
    if fields[:1] == ["tag"] and c.GetFieldAtIndex(0).GetType().GetCanonicalType().GetTypeClass() == lldb.eTypeClassEnumeration:
        tag = v.GetChildMemberWithName("tag").GetValue() or ""
        if tag not in fields:
            return tag
        member = v.GetChildMemberWithName(tag)
        if _fields(member.GetType().GetCanonicalType()) == ["0"]:
            return show(member.GetChildMemberWithName("0"), depth + 1)
        return tag + _record(member, depth)
    return _record(v, depth)


def _record(v, depth):
    c = v.GetType().GetCanonicalType()
    parts = []
    for i in range(c.GetNumberOfFields()):
        f = c.GetFieldAtIndex(i).GetName()
        if f:
            parts.append((f, show(v.GetChildMemberWithName(f), depth + 1)))
    if parts and all(f.isdigit() for f, _ in parts):  # (several values)
        return "(" + " ".join(x for _, x in parts) + ")"
    parts = ["%s=%s" % part for part in parts]
    return "[" + " ".join(parts) + "]"


def _entries(v):
    """a dictionary's keys and values, in order"""
    process = v.GetProcess()
    keys = v.GetChildMemberWithName("__keys")
    values = v.GetChildMemberWithName("vals")
    gone = v.GetChildMemberWithName("gone").GetValueAsUnsigned(0)
    key_type, value_type = _element_type(keys.GetType()), _element_type(values.GetType())
    kp, vp = keys.GetValueAsUnsigned(0), values.GetValueAsUnsigned(0)
    err = lldb.SBError()
    for i in range(min(_length(process, kp), LIMIT)):
        if gone and i < _length(process, gone) and process.ReadUnsignedFromMemory(gone + DATA + i, 1, err) != 0:
            continue
        k = v.CreateValueFromAddress("key", kp + DATA + i * key_type.GetByteSize(), key_type)
        x = v.CreateValueFromAddress("value", vp + DATA + i * value_type.GetByteSize(), value_type)
        yield k, x


def _dict(v, depth):
    entries = ["%s -> %s" % (show(k, depth + 1), show(x, depth + 1)) for k, x in _entries(v)]
    return "[" + " ".join(entries) + "]" if entries else "[->]"


def dewy_summary(valobj, internal_dict):
    try:
        return show(valobj)
    except (ValueError, TypeError) as error:
        return "<unreadable: %s>" % error


def children(v):
    """a value's parts, to open in a debugger: [name, value] each"""
    v = v.GetNonSyntheticValue()
    t = v.GetType()
    name = t.GetName() or ""
    c = t.GetCanonicalType()
    if name.startswith(("secret<", "secret[")) or name == "string":
        return []
    if c.IsPointerType():
        target = c.GetPointeeType()
        pointer = v.GetValueAsUnsigned(0)
        if pointer == 0:
            return []
        if (target.GetName() or "").endswith(" box"):
            inner = target.GetFieldAtIndex(1).GetType()
            return children(v.CreateValueFromAddress("value", pointer + 8, inner))
        elem = _element_type(t) if (target.GetName() or "").endswith(" header") or name.startswith("array<") else None
        if elem is None or not elem.IsValid():
            return []
        size = elem.GetByteSize()
        count = min(_length(v.GetProcess(), pointer), CHILDREN)
        return [("[%d]" % i, v.CreateValueFromAddress("[%d]" % i, pointer + DATA + i * size, elem)) for i in range(count)]
    if c.GetTypeClass() == lldb.eTypeClassArray:
        return [("[%d]" % i, v.GetChildAtIndex(i)) for i in range(min(v.GetNumChildren(), CHILDREN))]
    if not c.IsAggregateType():
        return []
    fields = _fields(c)
    if fields == ["value", "has"] and name.endswith("?"):
        return children(v.GetChildMemberWithName("value")) if v.GetChildMemberWithName("has").GetValueAsUnsigned(0) else []
    if fields in (["code", "env"], RANGE) or sorted(fields) == sorted(FRACTION):
        return []
    if fields == DICTIONARY:
        return [("[%s]" % show(k), x) for k, x in _entries(v)]
    if fields[:1] == ["tag"] and c.GetFieldAtIndex(0).GetType().GetCanonicalType().GetTypeClass() == lldb.eTypeClassEnumeration:
        tag = v.GetChildMemberWithName("tag").GetValue() or ""
        if tag not in fields:
            return []
        member = v.GetChildMemberWithName(tag)
        inner = _fields(member.GetType().GetCanonicalType())
        if inner == ["0"]:
            return children(member.GetChildMemberWithName("0"))
        return [(f, member.GetChildMemberWithName(f)) for f in inner if f]
    return [(f, v.GetChildMemberWithName(f)) for f in fields if f]


class Children:
    """what a value opens to: an array's elements, a record's fields, a dictionary's entries"""

    def __init__(self, valobj, internal_dict):
        self.valobj = valobj
        self.parts = None

    def list(self):
        if self.parts is None:
            try:
                self.parts = children(self.valobj)
            except (ValueError, TypeError, AttributeError):
                self.parts = []
        return self.parts

    def update(self):
        self.parts = None
        return False

    def num_children(self):
        return len(self.list())

    def get_child_index(self, name):
        for i, (n, _) in enumerate(self.list()):
            if n == name:
                return i
        return -1

    def get_child_at_index(self, i):
        if not 0 <= i < len(self.list()):
            return None
        name, value = self.list()[i]
        address = value.GetLoadAddress()
        if value.GetName() == name or address == lldb.LLDB_INVALID_ADDRESS:
            return value
        return self.valobj.CreateValueFromAddress(name, address, value.GetType())

    def has_children(self):
        return bool(self.list())


def _is_dewy(t, internal_dict):
    """a record, optional, union or dictionary (not an array or string header)"""
    c = t.GetCanonicalType()
    name = t.GetName() or ""
    if c.IsPointerType():
        return (c.GetPointeeType().GetName() or "").endswith(" box")
    return c.IsAggregateType() and c.GetTypeClass() != lldb.eTypeClassArray and \
        not name.endswith(" header") and not name.endswith(" box")


def __lldb_init_module(debugger, internal_dict):
    m = __name__
    run = debugger.HandleCommand
    for pattern in ("^int(<.+>)?$", "^int\\?$", "^ptr<.+>\\?$", "^string$", "^array<.+>$", "^secret<.+>$", "^.+\\[[0-9]+\\]$",
                    # (a number's: lldb knows it by its C name)
                    "^((un)?signed )?char$", "^float$", "^double$"):
        run('type summary add -w dewy -v -x "%s" -F %s.dewy_summary' % (pattern, m))
    for pattern in ("^ptr<.+>\\?$", "^string$", "^array<.+>$", "^secret<.+>$"):
        run('type synthetic add -w dewy -x "%s" -l %s.Children' % (pattern, m))
    # records, optionals, unions and dictionaries by what they hold: an lldb with
    # recognizer functions (else they show field by field)
    ci = debugger.GetCommandInterpreter()
    res = lldb.SBCommandReturnObject()
    ci.HandleCommand("type summary add -w dewy -v --recognizer-function %s._is_dewy -F %s.dewy_summary" % (m, m), res)
    if res.Succeeded():
        run("type synthetic add -w dewy --recognizer-function %s._is_dewy -l %s.Children" % (m, m))
    run("type category enable dewy")
