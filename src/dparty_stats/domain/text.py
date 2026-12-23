"""Figure formats and ages for the pictures (data-model.md, "Figure formats"). ASCII only."""

from __future__ import annotations

_UNITS = ("k", "M", "G", "T")


def _trim(number: str) -> str:
    return number.rstrip("0").rstrip(".") if "." in number else number


def _short(n: int, significant: int) -> str:
    for power, unit in enumerate(_UNITS, start=1):
        value = n / 1000**power
        decimals = max(0, significant - (len(str(int(value))) if value >= 1 else 1))
        text = f"{value:.{decimals}f}"
        if float(text) < 1000 or unit == _UNITS[-1]:
            return _trim(text) + unit
    raise AssertionError("unreachable")  # pragma: no cover


def figure(n: int | None) -> tuple[str, ...]:
    """Candidates from longest to shortest: the whole figure, then four and three significant digits with a unit."""
    if n is None:
        return ("--",)
    candidates = [f"{n:,}"]
    if n >= 1000:
        candidates += [_short(n, 4), _short(n, 3)]
    return tuple(dict.fromkeys(candidates))


def age(seconds: float) -> str:
    """How old a reading is: "3m ago", "2h ago" from an hour, "3d ago" from two days (at most "99d ago")."""
    minutes = max(0, int(round(seconds, 3) // 60))  # round first: 59.9999999 s of float arithmetic is a minute
    if minutes >= 48 * 60:
        return f"{min(minutes // (24 * 60), 99)}d ago"
    return f"{minutes // 60}h ago" if minutes >= 60 else f"{minutes}m ago"
