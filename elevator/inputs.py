"""Turns raw input rows into valid requests in time order, plus the rows skipped and why (D2, D8).

Called by simulate, so it is tested through simulate.
"""

from collections.abc import Iterable, Mapping, Sequence

from elevator.model import Request, SkippedRow

Row = Mapping[str, object] | Sequence[object]
"""One input row: a mapping with the brief's columns (time, id, source, dest), or those four values in order."""

COLUMNS = ("time", "id", "source", "dest")


def read_requests(rows: Iterable[Row], floors: int) -> tuple[list[Request], list[SkippedRow]]:
    requests: list[Request] = []
    skipped: list[SkippedRow] = []
    used_ids: set[str] = set()
    for number, row in enumerate(rows, start=1):
        values = tuple(row.get(c) for c in COLUMNS) if isinstance(row, Mapping) else tuple(row)
        checked = _check(values, floors, used_ids)
        if isinstance(checked, Request):
            requests.append(checked)
            used_ids.add(checked.passenger)
        else:
            skipped.append(SkippedRow(number, values, checked))
    return sorted(requests, key=lambda request: request.time), skipped  # stable sort: ties keep file order


class _BadRow(Exception):
    pass


def _check(values: tuple, floors: int, used_ids: set[str]) -> Request | str:
    """The valid request, or the reason the row is skipped."""
    if len(values) != len(COLUMNS):
        return f"expected 4 values (time, id, source, dest), got {len(values)}"
    time, passenger, source, dest = values
    try:
        time, source, dest = _whole("time", time), _whole("source", source), _whole("dest", dest)
    except _BadRow as bad:
        return str(bad)
    passenger = "" if passenger is None else str(passenger).strip()
    if not passenger:
        return "id is missing"
    if time < 0:
        return "time is before 0"
    for floor in (source, dest):
        if not 1 <= floor <= floors:
            return f"floor {floor} is outside 1..{floors}"
    if source == dest:
        return f"origin and destination are the same floor ({source})"
    if passenger in used_ids:
        return f"id {passenger} is already used by an earlier row"
    return Request(time, passenger, source, dest)


def _whole(column: str, value: object) -> int:
    if value is None or (isinstance(value, str) and not value.strip()):
        raise _BadRow(f"{column} is missing")
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    if isinstance(value, str):
        try:
            return int(value.strip())
        except ValueError:
            pass
    raise _BadRow(f"{column} is not a whole number: {value!r}")
