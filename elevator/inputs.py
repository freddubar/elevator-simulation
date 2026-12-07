"""Turns raw input rows into valid requests in time order, plus the rows skipped and why (D2, D8).

Called by simulate, so it is tested through simulate.
"""

import re
from collections.abc import Iterable, Mapping, Sequence

from elevator.model import Request, SkippedRow

COLUMNS = ("time", "id", "source", "dest")

Row = Mapping[str, object] | Sequence[object]
"""One input row: a mapping with the brief's columns (time, id, source, dest), or those four values in order."""

_WHOLE_NUMBER = re.compile(r"[+-]?[0-9]+")


class _BadRow(Exception):
    """A row that is skipped; the message is the reason shown in the summary."""


def read_requests(rows: Iterable[Row], floors: int) -> tuple[list[Request], list[SkippedRow]]:
    """Valid requests sorted by time (ties keep input order), and every skipped row with its reason.

    Rows are numbered in input order from 1. A blank line (no value, or one made of spaces) is ignored
    but still counted.
    """
    requests: list[Request] = []
    skipped: list[SkippedRow] = []
    used_ids: set[str] = set()
    for number, row in enumerate(rows, start=1):
        if _is_list(row) and len(row) <= 1 and not any(_text(value) for value in row):
            continue
        try:
            request = _check(_values(row), floors, used_ids)
        except _BadRow as bad:
            skipped.append(SkippedRow(number, _shown(row), str(bad)))
            continue
        requests.append(request)
        used_ids.add(request.passenger)
    return sorted(requests, key=lambda request: request.time), skipped


def _is_list(row: object) -> bool:
    return isinstance(row, Sequence) and not isinstance(row, (str, bytes))


def _values(row: object) -> tuple:
    if isinstance(row, Mapping):
        extra = row.get(None) or []  # csv.DictReader puts values beyond the header under None
        if extra:
            raise _BadRow(f"expected {len(COLUMNS)} values ({', '.join(COLUMNS)}), got {len(COLUMNS) + len(extra)}")
        return tuple(row.get(column) for column in COLUMNS)
    if _is_list(row):
        if len(row) != len(COLUMNS):
            raise _BadRow(f"expected {len(COLUMNS)} values ({', '.join(COLUMNS)}), got {len(row)}")
        return tuple(row)
    raise _BadRow(f"expected a row of {len(COLUMNS)} values ({', '.join(COLUMNS)})")


def _shown(row: object) -> tuple:
    """The row's values as given, for the summary."""
    if isinstance(row, Mapping):
        return tuple(row.get(column) for column in COLUMNS)
    if _is_list(row):
        return tuple(row)
    return (row,)


def _check(values: tuple, floors: int, used_ids: set[str]) -> Request:
    time, passenger, source, dest = values
    time, source, dest = _whole("time", time), _whole("source", source), _whole("dest", dest)
    passenger = _text(passenger)  # surrounding spaces are not part of an id
    if not passenger:
        raise _BadRow("id is missing")
    if time < 0:
        raise _BadRow("time is before 0")
    for floor in (source, dest):
        if not 1 <= floor <= floors:
            raise _BadRow(f"floor {floor} is outside 1..{floors}")
    if source == dest:
        raise _BadRow(f"origin and destination are the same floor ({source})")
    if passenger in used_ids:
        raise _BadRow(f"id {passenger} is already used by an earlier row")
    return Request(time, passenger, source, dest)


def _text(value: object) -> str:
    return "" if value is None else str(value).strip()


def _whole(column: str, value: object) -> int:
    """A whole number written with digits 0-9 (an int, or text such as ' 12')."""
    if not _text(value):
        raise _BadRow(f"{column} is missing")
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str) and _WHOLE_NUMBER.fullmatch(value.strip()):
        try:
            return int(value)
        except ValueError:  # Python refuses to read numbers of more than 4,300 digits
            raise _BadRow(f"{column} is too large") from None
    raise _BadRow(f"{column} is not a whole number: {value!r}")
