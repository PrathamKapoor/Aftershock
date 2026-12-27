"""Import organizer room closures from in-memory CSV text."""

import csv
import io
import re
from collections.abc import Iterable

_HEADER = ["room", "start", "end"]
_ROOMS = {"A", "B", "C", "D"}
_MAX_BYTES = 4096
_MAX_ROWS = 12
_TIME = re.compile(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]")
_ID = re.compile(r"[A-Za-z][A-Za-z0-9_-]{0,23}")


def template() -> str:
    """Return a CSV template containing the opening room closure."""
    return "room,start,end\nA,10:00,14:00\n"


def _minutes(value: str, field: str, row_number: int) -> int:
    if not _TIME.fullmatch(value):
        raise ValueError(
            f"Row {row_number} needs {field} in HH:MM format from 00:00 to 23:59."
        )
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


def _formula(value: str) -> bool:
    return value.startswith(("\t", "\r", "\n")) or value.lstrip().startswith(
        ("=", "+", "-", "@")
    )


def parse_csv(text: str, rooms: Iterable[str] | None = None) -> list[dict]:
    """Parse validated closure rows into v1 local-minute intervals."""
    if not isinstance(text, str):
        raise ValueError("Provide the CSV contents as text.")
    if len(text) > _MAX_BYTES:
        raise ValueError("Keep the closure CSV within 4 KiB (4096 bytes).")
    try:
        size = len(text.encode("utf-8"))
    except UnicodeEncodeError:
        raise ValueError("Provide closure CSV as valid UTF-8 text.") from None
    if size > _MAX_BYTES:
        raise ValueError("Keep the closure CSV within 4 KiB (4096 bytes).")
    allowed = _ROOMS
    if rooms is not None:
        if isinstance(rooms, (str, bytes)) or not isinstance(rooms, Iterable):
            raise ValueError("Provide room IDs as an iterable of IDs.")
        allowed = set()
        for room in rooms:
            if not isinstance(room, str) or not _ID.fullmatch(room):
                raise ValueError("The room list contains an invalid room ID.")
            allowed.add(room)

    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    closures = []
    first_rows = {}
    row_number = 1
    try:
        if next(reader, None) != _HEADER:
            raise ValueError("Use room,start,end as the exact header in row 1.")
        row_number = reader.line_num + 1
        for row in reader:
            if len(closures) == _MAX_ROWS:
                raise ValueError(
                    f"Remove row {row_number} and keep at most 12 closure rows."
                )
            if len(row) != len(_HEADER):
                raise ValueError(
                    f"Row {row_number} must contain exactly room, start, and end."
                )
            for field, value in zip(_HEADER, row, strict=True):
                if _formula(value):
                    raise ValueError(
                        f"Replace the formula in row {row_number}, field {field}."
                    )
            room, raw_start, raw_end = row
            if room not in allowed:
                if rooms is None:
                    raise ValueError(f"Choose room A, B, C, or D in row {row_number}.")
                raise ValueError(f"Choose a configured room ID in row {row_number}.")
            start = _minutes(raw_start, "start", row_number)
            end = _minutes(raw_end, "end", row_number)
            if start >= end:
                raise ValueError(f"Row {row_number} must end after it starts.")
            key = (room, start, end)
            if key in first_rows:
                raise ValueError(
                    f"Remove closure in row {row_number} because it duplicates row {first_rows[key]}."
                )
            first_rows[key] = row_number
            closures.append({"room": room, "start": start, "end": end})
            row_number = reader.line_num + 1
    except csv.Error:
        raise ValueError(
            f"Correct the CSV quoting or separators in row {row_number}."
        ) from None
    return closures
