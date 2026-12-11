"""Value spellings shared by the native debugger formatters."""


def quoted_text(text):
    """A string inside a Dewy container, as in lib/core/fmt.jo."""
    escapes = {'"': r'\"', "\\": r"\\", "{": r"\{", "\n": r"\n", "\t": r"\t", "\r": r"\r", "\0": r"\0"}
    return '"' + "".join(
        escapes.get(c, f"\\u{{{ord(c):x}}}" if ord(c) < 32 or ord(c) == 127 else c)
        for c in text
    ) + '"'


def rational_text(numerator, denominator, shown):
    """The spelling selected by lib/rational.dewy's __as__."""
    if denominator == 1:
        return str(numerator)
    fraction = f"{numerator}/{denominator}"
    if not shown & 1 or denominator <= 0:
        return fraction

    rest = denominator
    places = 0
    for prime in (2, 5):
        count = 0
        while rest % prime == 0:
            rest //= prime
            count += 1
        places = max(places, count)
    if rest != 1 and shown != 1:
        return fraction

    whole, remainder = divmod(abs(numerator), denominator)
    sign = "-" if numerator < 0 else ""
    prefix, remainder = divmod(remainder * 10 ** places, denominator)
    digits = str(prefix).zfill(places) if places else ""
    if not remainder:
        return f"{sign}{whole}.{digits}"
    start = remainder
    cycle = []
    for _ in range(64):
        digit, remainder = divmod(remainder * 10, denominator)
        cycle.append(str(digit))
        if remainder == start:
            return f"{sign}{whole}.{digits}({''.join(cycle)})"
    return fraction
