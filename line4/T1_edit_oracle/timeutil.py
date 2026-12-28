"""Exact time helpers. All timeline time is a Fraction. Floats are rejected."""

from __future__ import annotations

from fractions import Fraction


class TimeError(ValueError):
    pass


def F(value):
    if isinstance(value, Fraction):
        return value
    if isinstance(value, bool):
        raise TimeError("bool is not a time")
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip()
        if text == "":
            raise TimeError("empty time")
        if "/" in text:
            num, den = text.split("/", 1)
            return Fraction(int(num.strip()), int(den.strip()))
        if "." in text:
            # Decimal strings are exact: "1.5" -> 3/2. Binary floats are not accepted.
            try:
                return Fraction(text)
            except (ValueError, ZeroDivisionError):
                raise TimeError("cannot read time from %r" % (value,))
        try:
            return Fraction(int(text))
        except ValueError:
            raise TimeError("cannot read time from %r" % (value,))
    if isinstance(value, float):
        raise TimeError("float time is not allowed; use a string fraction")
    raise TimeError("cannot read time from %r" % (value,))


def S(value):
    frac = F(value)
    if frac.denominator == 1:
        return str(frac.numerator)
    return "%s/%s" % (frac.numerator, frac.denominator)


def require_non_negative(value, name):
    frac = F(value)
    if frac < 0:
        raise TimeError("%s is negative" % name)
    return frac
