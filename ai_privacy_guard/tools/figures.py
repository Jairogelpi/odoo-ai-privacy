# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

"""Recognition of the amounts and dates of records when written in a text.

A figure is compared by what it is worth, not by how it is written: ``2.000``,
``2,000.00`` and ``2k`` are the same amount.
"""

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from .field_types import DATE_TYPES
from .folding import fold_with_positions

# Shorter numbers are everywhere: hiding them would make texts unreadable.
MIN_FIGURE = 100
# From this size on, cents are often left out.
ROUNDED_FROM = 1000

_GROUP = r"[.,'’ \u00a0\u202f]"
# Not a part of a code, a reference or a longer number.
NUMBER_RE = re.compile(
    # ... nor of a date, although ranges ("2.000-3.000") do count.
    r"(?<![\w#])(?<![^\W\d][/-])(?<!\d[.,])(?<!\d\d[/-]\d\d[/-])"
    rf"(\d{{1,3}}(?:({_GROUP})\d{{3}})(?:\2\d{{3}}){{0,4}}(?:[.,]\d{{1,2}})?"
    r"|\d{1,15}(?:[.,]\d{1,2})?)"
    r"(?![.,]?\d)(?![/-]\d\d[/-]\d\d(?!\d))"
    r"(?:\s?(k|mil)(?!\w))?"
    r"(?=(?:eur|euros?|usd|gbp|dolares|dollars)?(?!\w))(?!\s?%)",
)
# The ids of records in serialized data are not figures.
ID_RE = re.compile(r'"(?:\w+_)?ids?"\s*:\s*\[?[\d,\s]*\Z')
ID_WINDOW = 80

NUMERIC_DATE_RE = re.compile(
    r"(?<![\w/.-])(?:(\d{4})([/.-])(\d{1,2})\2(\d{1,2})"
    r"|(\d{1,2})([/.-])(\d{1,2})\6(\d{4}|\d{2}))(?![\w/-])"
)
_MONTHS = {
    name: number
    for number, names in enumerate(
        (
            "enero ene january jan",
            "febrero feb february",
            "marzo mar march",
            "abril abr april apr",
            "mayo may",
            "junio jun june",
            "julio jul july",
            "agosto ago august aug",
            "septiembre setiembre sep sept september",
            "octubre oct october",
            "noviembre nov november",
            "diciembre dic december dec",
        ),
        start=1,
    )
    for name in names.split()
}
_MONTH = "|".join(sorted(_MONTHS, key=len, reverse=True))
WRITTEN_DATE_RE = re.compile(
    rf"(?<!\w)(?:(\d{{1,2}})(?:\s+de)?\s+({_MONTH})\.?(?:\s+del?)?,?\s+(\d{{4}})"
    rf"|({_MONTH})\.?\s+(\d{{1,2}}),?\s+(\d{{4}}))(?!\w)"
)


def _number_key(number):
    return f"n:{abs(Decimal(number)).normalize():f}"


def figure_keys(value, field_type):
    """Return the keys that identify the value of a field, if worth hiding."""
    if field_type in DATE_TYPES:
        return {f"d:{str(value)[:10]}"}
    amount = abs(Decimal(str(value)))
    if amount < MIN_FIGURE:
        return set()
    amounts = {amount, round(amount, 2)}
    if amount >= ROUNDED_FROM:
        amounts |= {Decimal(int(amount)), Decimal(round(amount))}
    return {_number_key(amount) for amount in amounts}


def _parse_number(text, multiplier):
    """Return the values a number may have, as separators differ by country."""
    digits = re.sub(r"\D", "", text)
    readings = set()
    parts = re.split(r"\D", text)
    if len(parts) == 1 or all(len(part) == 3 for part in parts[1:]):
        readings.add(digits)
    if len(parts) > 1 and (len(parts[-1]) < 3 or multiplier > 1):
        readings.add(f"{''.join(parts[:-1])}.{parts[-1]}")
    result = set()
    for reading in readings:
        try:
            result.add(_number_key(Decimal(reading) * multiplier))
        except InvalidOperation:
            continue
    return result


def _find_numbers(folded):
    for match in NUMBER_RE.finditer(folded):
        before = folded[max(match.start() - ID_WINDOW, 0) : match.start()]
        if ID_RE.search(before):
            continue
        multiplier = 1000 if match[3] else 1
        yield match.start(), match.end(), _parse_number(match[1], multiplier)


def _date_keys(year, *day_and_month):
    """Return the keys of a date whose day and month may be in any order."""
    year = int(year)
    if year < 100:
        year += 2000 if year <= date.today().year % 100 + 10 else 1900
    first, second = map(int, day_and_month)
    keys = set()
    for month, day in ((first, second), (second, first)):
        try:
            keys.add(f"d:{date(year, month, day).isoformat()}")
        except ValueError:
            continue
    return keys


def _find_dates(folded):
    for match in NUMERIC_DATE_RE.finditer(folded):
        if match[1]:
            keys = _date_keys(match[1], match[3], match[4])
        else:
            keys = _date_keys(match[8], match[5], match[7])
        yield match.start(), match.end(), keys
    for match in WRITTEN_DATE_RE.finditer(folded):
        day, month, year = match.group(1, 2, 3) if match[1] else match.group(5, 4, 6)
        try:
            key = date(int(year), _MONTHS[month], int(day)).isoformat()
        except ValueError:
            continue
        yield match.start(), match.end(), {f"d:{key}"}


def find_figures(text):
    """Yield the ``(start, end, keys)`` of the dates and numbers of a text."""
    folded, positions = fold_with_positions(text)
    for find in (_find_dates, _find_numbers):
        for start, end, keys in find(folded):
            if keys:
                yield positions[start], positions[end - 1] + 1, keys
