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
import fractions
import re
import struct

import lldb
from dewy_format import quoted_text, rational_text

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
    text = quoted_text(raw.decode("utf-8", "replace"))
    return text[:-1] + '..."' if n > TEXT_LIMIT else text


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
    return rational_text(n, d, v.GetChildMemberWithName("_shown").GetValueAsUnsigned(0))


def _enum_member(v, t):
    """The declared member text, including an empty string literal."""
    name = t.GetName() or ""
    if name.startswith("'"):
        tag = v.GetValueAsUnsigned(0)
        members = t.GetEnumMembers()
        for member in members:
            if member.GetValueAsUnsigned() == tag:
                return member.GetName() or ""
        # LLDB omits the DWARF enumerator with an empty name. Literal unions
        # number their members consecutively and have at most one empty member.
        if "''" in name and tag <= members.GetSize():
            return ""
    return None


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
        member = _enum_member(v, c)
        return quoted_text(member) if member is not None else v.GetValue() or ""
    if c.GetTypeClass() == lldb.eTypeClassArray and v.GetName() == "result" and name.startswith("char["):
        # (a text this file's evaluate computed)
        data = v.GetData()
        return bytes(data.GetUnsignedInt8(lldb.SBError(), i) for i in range(data.GetByteSize())).rstrip(b"\0").decode("utf-8", "replace")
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


# ---- expressions: what a watch, a hover, a breakpoint's condition or the console asks, written
# as Dewy: names, fields, indexes, `.length`, arithmetic, comparisons, `and`/`or`/`not`, `in?`
# and `is?`. Anything that would run the program's own code (a call) is refused.
TOKEN = re.compile(r"""\s*(?:(?P<number>0x[0-9a-fA-F_]+|\d[\d_]*(?:\.\d[\d_]*)?(?:e[+-]?\d+)?)
    |(?P<text>"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')
    |(?P<word>(?:not=\?|is\?|isnt\?|in\?)|[^\W\d]\w*)
    |(?P<op>=\?|>=\?|<=\?|>\?|<\?|!=|==|>=|<=|//|\.\.|[-+*/%^().\[\]<>,]))""", re.X)
COMPARE = {"=?": "=", "==": "=", "not=?": "not", "!=": "not", "<?": "<", "<": "<", ">?": ">", ">": ">",
           "<=?": "<=", "<=": "<=", ">=?": ">=", ">=": ">="}


class _Problem(Exception):
    pass


def _tokens(text):
    out = []
    at = 0
    while text[at:].strip():
        m = TOKEN.match(text, at)
        if not m or m.end() == at:
            raise _Problem("cannot read `%s` here" % text[at:].strip())
        out.append((m.lastgroup, m.group(m.lastgroup)))
        at = m.end()
    return out


class _Reader:
    """one expression, evaluated as it is read: a Python value, or an SBValue for one of the
    program's that has parts"""

    def __init__(self, text, frame):
        self.tokens = _tokens(text)
        self.at = 0
        self.frame = frame

    def peek(self):
        return self.tokens[self.at][1] if self.at < len(self.tokens) else None

    def take(self, *texts):
        if self.peek() in texts and self.tokens[self.at][0] != "text":
            self.at += 1
            return self.tokens[self.at - 1][1]
        return None

    def need(self, text):
        if not self.take(text):
            raise _Problem("expected `%s`" % text)

    def whole(self):
        value = self.either()
        if self.at < len(self.tokens):
            raise _Problem("cannot evaluate `%s` while the program is stopped" % "".join(t for _, t in self.tokens[self.at:]))
        return value

    def either(self):
        value = self.both()
        while self.take("or"):
            right = self.both()
            value = _plain(value) or _plain(right)
        return value

    def both(self):
        value = self.inverted()
        while self.take("and"):
            right = self.inverted()
            value = _plain(value) and _plain(right)
        return value

    def inverted(self):
        if self.take("not"):
            return not _plain(self.inverted())
        return self.compared()

    def compared(self):
        left = self.sum()
        op = self.take("is?", "isnt?", "in?", *COMPARE)
        if op is None and self.peek() == "not" and self.at + 1 < len(self.tokens) and self.tokens[self.at + 1][1] in ("=?", "in?"):
            self.at += 2
            right = _plain(self.sum())
            return _plain(left) != right if self.tokens[self.at - 1][1] == "=?" else _plain(left) not in right
        if op is None:
            return left
        if op in ("is?", "isnt?"):
            self.need("none")
            return (_plain(left) is None) == (op == "is?")
        right = _plain(self.sum())
        left = _plain(left)
        if op == "in?":
            return left in right
        c = COMPARE[op]
        if c in ("=", "not"):
            return (left == right) == (c == "=")
        return {"<": left < right, ">": left > right, "<=": left <= right, ">=": left >= right}[c]

    def sum(self):
        value = self.product()
        while True:
            op = self.take("+", "-")
            if not op:
                return value
            right = _plain(self.product())
            value = _plain(value) + right if op == "+" else _plain(value) - right

    def product(self):
        value = self.power()
        while True:
            op = self.take("*", "//", "/", "%")
            if not op:
                return value
            left, right = _plain(value), _plain(self.power())
            if op == "*":
                value = left * right
            elif op == "//":
                value = left // right
            elif op == "%":
                value = left % right
            else:
                value = fractions.Fraction(left, right) if isinstance(left, int) and isinstance(right, int) else left / right

    def power(self):
        if self.take("-"):
            return -_plain(self.power())
        value = self.postfix()
        if self.take("^"):
            return _plain(value) ** _plain(self.power())
        return value

    def postfix(self):
        value = self.primary()
        while True:
            if self.take("."):
                value = _field(value, self.word())
            elif self.take("["):
                index = _plain(self.either())
                self.need("]")
                value = _index(value, index)
            elif self.peek() == "(":
                raise _Problem("a call cannot run while the program is stopped here")
            else:
                return value

    def word(self):
        if self.at >= len(self.tokens) or self.tokens[self.at][0] not in ("word", "number"):
            raise _Problem("expected a name")
        self.at += 1
        return self.tokens[self.at - 1][1]

    def primary(self):
        if self.at >= len(self.tokens):
            raise _Problem("the expression is not finished")
        kind, text = self.tokens[self.at]
        self.at += 1
        if kind == "number":
            text = text.replace("_", "")
            return int(text, 0) if text.lower().startswith("0x") else int(text) if text.isdigit() else float(text)
        if kind == "text":
            return re.sub(r"\\(.)", lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), text[1:-1])
        if text == "(":
            value = self.either()
            self.need(")")
            return value
        if kind != "word":
            raise _Problem("cannot read `%s` here" % text)
        if text in ("true", "false", "none"):
            return {"true": True, "false": False, "none": None}[text]
        return _variable(self.frame, text)


def _variable(frame, name):
    v = frame.FindVariable(name)
    if not v.IsValid():
        for kind in (lldb.eValueTypeVariableStatic, lldb.eValueTypeVariableGlobal):
            v = frame.FindValue(name, kind)
            if v.IsValid():
                break
    if not v.IsValid():
        raise _Problem("no variable `%s` here" % name)
    if v.GetError().Fail():
        raise _Problem("`%s` has no value yet" % name)
    return v


def _inner(v):
    """what an optional, a union or a box holds (none: None)"""
    while True:
        v = v.GetNonSyntheticValue()
        t = v.GetType()
        c = t.GetCanonicalType()
        fields = _fields(c) if c.IsAggregateType() else []
        if fields == ["value", "has"] and (t.GetName() or "").endswith("?"):
            if not v.GetChildMemberWithName("has").GetValueAsUnsigned(0):
                return None
            v = v.GetChildMemberWithName("value")
        elif c.IsPointerType() and (c.GetPointeeType().GetName() or "").endswith(" box"):
            pointer = v.GetValueAsUnsigned(0)
            if pointer == 0:
                return None
            v = v.CreateValueFromAddress("value", pointer + 8, c.GetPointeeType().GetFieldAtIndex(1).GetType())
        elif fields[:1] == ["tag"] and c.GetFieldAtIndex(0).GetType().GetCanonicalType().GetTypeClass() == lldb.eTypeClassEnumeration:
            tag = v.GetChildMemberWithName("tag").GetValue() or ""
            if tag not in fields:
                return None if tag == "none" else tag
            member = v.GetChildMemberWithName(tag)
            if _fields(member.GetType().GetCanonicalType()) != ["0"]:
                return member
            v = member.GetChildMemberWithName("0")
        else:
            return v


def _plain(v):
    """an SBValue as the Python value that computes as it does: a number, a text, a truth, a list"""
    if not isinstance(v, lldb.SBValue):
        return v
    v = _inner(v)
    if not isinstance(v, lldb.SBValue):
        return v
    t = v.GetType()
    c = t.GetCanonicalType()
    if t.GetName() == "string":
        pointer = v.GetValueAsUnsigned(0)
        n = _length(v.GetProcess(), pointer)
        return v.GetProcess().ReadMemory(pointer + DATA, n, lldb.SBError()).decode("utf-8", "replace") if n else ""
    if c.GetTypeClass() == lldb.eTypeClassBuiltin:
        shown = show(v)
        if shown in ("true", "false", "none"):
            return {"true": True, "false": False, "none": None}[shown]
        return float(shown) if c.GetBasicType() in (lldb.eBasicTypeFloat, lldb.eBasicTypeDouble) else int(shown)
    if c.GetTypeClass() == lldb.eTypeClassEnumeration:
        member = _enum_member(v, c)
        return member if member is not None else v.GetValue()
    if c.IsAggregateType() and sorted(_fields(c)) == sorted(FRACTION):
        return fractions.Fraction(*(int(show(v.GetChildMemberWithName(f))) for f in FRACTION[:2]))
    if c.IsAggregateType() and _fields(c) == DICTIONARY:
        return {_plain(k): x for k, x in _entries(v)}
    if c.IsPointerType() or c.GetTypeClass() == lldb.eTypeClassArray:
        return [_plain(x) for _, x in children(v)]
    return show(v)


def _field(v, name):
    if name == "length":
        if isinstance(v, lldb.SBValue):
            inner = _inner(v)
            if isinstance(inner, lldb.SBValue) and (inner.GetType().GetName() or "").startswith("array<"):
                return _length(inner.GetProcess(), inner.GetValueAsUnsigned(0))
        return len(_plain(v))
    if isinstance(v, lldb.SBValue):
        v = _inner(v)
    if isinstance(v, lldb.SBValue) and v.GetType().GetCanonicalType().IsAggregateType():
        member = v.GetChildMemberWithName(name)
        if member.IsValid():
            return member
    raise _Problem("`%s` is not a field here" % name)


def _index(v, index):
    if isinstance(v, lldb.SBValue):
        v = _inner(v)
    if isinstance(v, str) or isinstance(v, lldb.SBValue) and v.GetType().GetName() == "string":
        text = _plain(v)
        if not 0 <= index < len(text):
            raise _Problem("index %d is outside the string's %d characters" % (index, len(text)))
        return text[index]
    if isinstance(v, lldb.SBValue):
        c = v.GetType().GetCanonicalType()
        if c.IsAggregateType() and _fields(c) == DICTIONARY:
            for k, x in _entries(v):
                if _plain(k) == index:
                    return x
            raise _Problem("no such key")
        parts = children(v)
        if isinstance(index, int) and 0 <= index < len(parts):
            return parts[index][1]
        raise _Problem("index %s is outside the array's %d elements" % (index, len(parts)))
    raise _Problem("this has no elements")


def _written(x):
    """a computed value as Dewy writes it"""
    if x is None:
        return "none"
    if isinstance(x, bool):
        return "true" if x else "false"
    if isinstance(x, str):
        return quoted_text(x)
    if isinstance(x, list):
        return "[" + " ".join(_written(i) for i in x) + "]"
    return str(x)


def evaluate(text):
    """a Dewy expression in the stopped frame: one of the program's values, to open, or a text"""
    frame = lldb.frame
    try:
        value = _Reader(text, frame).whole()
    except _Problem:
        raise
    except (TypeError, ValueError, ZeroDivisionError, KeyError, AttributeError) as error:
        raise _Problem(str(error)) from None
    return value if isinstance(value, lldb.SBValue) else _written(value)


def holds(text):
    """a breakpoint's condition: whether the Dewy expression is true (stopping where it cannot be read)"""
    try:
        return bool(_plain(_Reader(text, lldb.frame).whole()))
    except Exception as error:
        print("the condition `%s` was not understood: %s" % (text, error))
        return True


def _is_dewy(t, internal_dict):
    """a record, optional, union or dictionary (not an array or string header)"""
    c = t.GetCanonicalType()
    name = t.GetName() or ""
    if c.IsPointerType():
        return (c.GetPointeeType().GetName() or "").endswith(" box")
    if c.GetTypeClass() == lldb.eTypeClassEnumeration:
        return name.startswith("'")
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
