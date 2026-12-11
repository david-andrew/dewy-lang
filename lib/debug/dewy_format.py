"""Value spellings shared by the native debugger formatters."""

import math
import struct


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


def _float_fast_digits(value, single):
    # Mirror __shortest's small-value path, including its rounding of ties.
    scaled = value
    exponent = 0
    if scaled >= 1e10:
        scaled /= 1e10
        exponent = 10
    while scaled >= 10:
        scaled /= 10
        exponent += 1
    while scaled < 1:
        scaled *= 10
        exponent -= 1
    for precision in range(1, 16):
        shift = precision - 1 - exponent
        scaled = value * float(10 ** shift) if shift >= 0 else value / float(10 ** -shift)
        digits = math.floor(scaled + 0.5)
        adjusted = exponent
        if digits >= 10 ** precision:
            digits //= 10
            adjusted += 1
        shift = precision - 1 - adjusted
        back = digits / float(10 ** shift) if shift >= 0 else digits * float(10 ** -shift)
        if single:
            back = struct.unpack("f", struct.pack("f", back))[0]
        if back == value:
            return str(digits), adjusted
    return None


def _float_exact_digits(value, single):
    # __shortest_exact with Python integers. Work with the rounding interval
    # between the midpoints to the adjacent floats at the value's width.
    precision, last_exponent = (24, -149) if single else (53, -1074)
    exponent2 = max(math.frexp(value)[1] - precision, last_exponent)
    mantissa = int(math.ldexp(value, -exponent2))
    even = mantissa % 2 == 0
    unequal = mantissa == 1 << (precision - 1) and exponent2 > last_exponent
    remainder, divisor, upper, lower = 2 * mantissa, 2, 1, 1
    if unequal:
        remainder, divisor, upper = 2 * remainder, 2 * divisor, 2
    if exponent2 >= 0:
        remainder <<= exponent2
        upper <<= exponent2
        lower <<= exponent2
    else:
        divisor <<= -exponent2
    exponent = math.ceil(math.log10(value) - 1e-10)
    if exponent >= 0:
        divisor *= 10 ** exponent
    else:
        scale = 10 ** -exponent
        remainder, upper, lower = remainder * scale, upper * scale, lower * scale
    while remainder + upper > divisor or (even and remainder + upper == divisor):
        divisor *= 10
        exponent += 1
    while (remainder + upper) * 10 < divisor or (not even and (remainder + upper) * 10 == divisor):
        remainder, upper, lower = remainder * 10, upper * 10, lower * 10
        exponent -= 1

    digits, place = 0, 1
    while True:
        digit, remainder = divmod(remainder * 10, divisor)
        upper, lower = upper * 10, lower * 10
        low = remainder < lower or (even and remainder == lower)
        high = remainder + upper > divisor or (even and remainder + upper == divisor)
        place *= 10
        if low or high:
            if high and (not low or remainder * 2 > divisor or (remainder * 2 == divisor and digit % 2)):
                digit += 1
            digits = digits * 10 + digit
            if digits == place:
                exponent += 1
            return str(digits).rstrip("0"), exponent - 1
        digits = digits * 10 + digit


def float_text(value, single=False):
    """The shortest decimal and exponent spelling used by lib/core/fmt.jo."""
    if not math.isfinite(value) or value == 0:
        return str(value)
    sign = "-" if value < 0 else ""
    value = abs(value)
    fast = _float_fast_digits(value, single) if 1e-5 <= value < 1e15 else None
    digits, exponent = fast or _float_exact_digits(value, single)
    if exponent >= 16 or exponent < -5:
        significand = digits[0] + ("." + digits[1:] if len(digits) > 1 else "")
        return f"{sign}{significand}e{exponent:+d}"
    if exponent < 0:
        return sign + "0." + "0" * (-exponent - 1) + digits
    whole = digits[:exponent + 1].ljust(exponent + 1, "0")
    return sign + whole + "." + (digits[exponent + 1:] or "0")
