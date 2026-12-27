"""Public input boundary for one-day IST event snapshots and separate CSV tables."""

import csv
import hashlib
import io
import json
import re
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from engine.validate import validate
from service import Error

CODE = r"^[A-Za-z][A-Za-z0-9_-]{0,23}$"


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    id: str = Field(pattern=CODE)
    name: str = Field(min_length=1, max_length=72)

    @field_validator("name", "city", check_fields=False)
    @classmethod
    def display(cls, v):
        if (
            v != v.strip()
            or not v.isprintable()
            or v[0] in "=+-@"
            or re.search(
                r"[<>{}\\]|ignore (?:all |previous )|(?:system|developer) (?:prompt|message)|instructions?|tool_calls|https?://|override|exfiltrate",
                v,
                re.I,
            )
        ):
            raise ValueError("use a plain display name")
        return v


class Room(Model):
    reserved_for: str | None = Field(default=None, pattern=CODE)
    capacity: int = Field(gt=0, le=100000)
    av: bool
    projector: bool
    opens: int = Field(ge=0, lt=1440)
    closes: int = Field(default=1440, gt=0, le=1440)
    cost: int = Field(default=0, ge=0, le=100000000)


class Session(Model):
    room: str = Field(pattern=CODE)
    start: int = Field(ge=0, lt=1440)
    duration: int = Field(gt=0, le=720)
    people: int = Field(gt=0, le=100000)
    need: Literal["av", "projector"] | None
    speaker: str | None = Field(default=None, pattern=CODE)
    cohort: str | None = Field(default=None, pattern=CODE)
    resource: str | None = Field(default=None, pattern=CODE)
    pinned: bool = False
    until: int = Field(default=1440, gt=0, le=1440)


class Event(Model):
    version: int = Field(ge=1, le=1)
    revision: int = Field(default=1, ge=1)
    city: str = Field(min_length=1, max_length=48)
    date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    zone: Literal["Asia/Kolkata"]
    offset: Literal["+05:30"] = "+05:30"
    buffer: int = Field(default=0, ge=0, le=240)
    budget: int = Field(default=0, ge=0, le=1000000000)
    volunteer: str | None = Field(default=None, pattern=CODE)
    redirect_room: str | None = Field(default=None, pattern=CODE)
    starts: list[int] = Field(min_length=1, max_length=8)
    rooms: list[Room] = Field(min_length=1, max_length=8)
    sessions: list[Session] = Field(min_length=1, max_length=12)


TABLES = {"rooms": Room, "sessions": Session}


def example(key):
    if key not in ("harbour", "tidal"):
        raise Error(404, "Unknown example.")
    file = "event" if key == "harbour" else key
    return json.loads(
        (Path(__file__).parent / "contracts" / (file + ".json")).read_text(
            encoding="utf8"
        )
    )


def csv_template(key):
    if key not in TABLES:
        raise Error(404, "Unknown template.")
    out = io.StringIO()
    writer = csv.DictWriter(out, fieldnames=TABLES[key].model_fields)
    writer.writeheader()
    for item in example("tidal")[key]:
        writer.writerow(TABLES[key].model_validate(item).model_dump())
    return out.getvalue()


def parse(key, text):
    fields = list(TABLES[key].model_fields)
    reader = csv.reader(io.StringIO(text), strict=True)
    out = []
    try:
        if next(reader, None) != fields:
            raise Error(422, f"{key} row 1 must be {','.join(fields)}")
        for num, row in enumerate(reader, 2):
            if len(row) != len(fields):
                raise Error(422, f"{key} row {num} has the wrong number of columns.")
            record = {}
            for k, v in zip(fields, row, strict=True):
                if not v:
                    if k == "need":
                        record[k] = None
                    continue
                if k in ("av", "projector", "pinned") and v.lower() in (
                    "true",
                    "false",
                ):
                    record[k] = v.lower() == "true"
                elif k in (
                    "capacity",
                    "opens",
                    "closes",
                    "cost",
                    "start",
                    "duration",
                    "people",
                    "until",
                ) and re.fullmatch("[0-9]{1,10}", v):
                    record[k] = int(v)
                else:
                    record[k] = v
            out.append(record)
    except csv.Error as e:
        raise Error(422, f"{key} row {reader.line_num} has invalid quoting.") from e
    return out


def normalize(raw, rooms_csv=None, sessions_csv=None):
    raw = raw.copy()
    csv_mode = rooms_csv is not None or sessions_csv is not None
    if csv_mode:
        if not rooms_csv or not sessions_csv:
            raise Error(422, "Supply both CSV tables.")
        raw.update(
            rooms=parse("rooms", rooms_csv), sessions=parse("sessions", sessions_csv)
        )
    try:
        e = Event.model_validate(raw).model_dump()
    except ValidationError as ex:
        err = ex.errors(include_input=False)[0]
        loc = list(err["loc"])
        if len(loc) > 1 and isinstance(loc[1], int):
            loc[1] = f"row {loc[1] + (2 if csv_mode else 1)}"
        raise Error(422, f"{' '.join(map(str, loc))} · {err['msg']}") from None
    try:
        date.fromisoformat(e["date"])
    except ValueError:
        raise Error(422, "Use a valid YYYY-MM-DD date.") from None
    if len(set(e["starts"])) != len(e["starts"]) or any(
        not 0 <= n < 1440 for n in e["starts"]
    ):
        raise Error(422, "Use distinct starts between 0 and 1439 minutes.")
    if not 1970 <= int(e["date"][:4]) <= 2099:
        raise Error(422, "Event date must be between 1970 and 2099.")
    e["revision"] = 1
    room_ids = {r["id"] for r in e["rooms"]}
    for key in TABLES:
        seen = set()
        for n, r in enumerate(e[key], 2 if csv_mode else 1):

            def fail(msg, where=f"{key} row {n}"):
                raise Error(422, where + " · " + msg)

            if r["id"] in seen:
                fail("duplicate ID")
            seen.add(r["id"])
            if key == "rooms":
                if r["opens"] >= r["closes"]:
                    fail("opens must precede closes")
                if r["reserved_for"] and r["reserved_for"] not in {
                    s["id"] for s in e["sessions"]
                }:
                    fail("unknown reserved session")
            else:
                if r["room"] not in room_ids:
                    fail("unknown room")
                room = next(x for x in e["rooms"] if x["id"] == r["room"])
                if (
                    not room["opens"]
                    <= r["start"]
                    < r["start"] + r["duration"]
                    <= min(room["closes"], r["until"])
                ):
                    fail("session falls outside room or speaker availability")
                if r["people"] > room["capacity"] or (
                    r["need"]
                    and not room[r["need"]]
                    and not (r["need"] == "projector" and room["av"])
                ):
                    fail("initial room lacks capacity or equipment")
    if e["redirect_room"] and (
        e["redirect_room"] not in room_ids or not e["volunteer"]
    ):
        raise Error(422, "Specify an existing redirect room and volunteer.")
    if sum(not s["pinned"] for s in e["sessions"]) > 6:
        raise Error(422, "Use at most six flexible sessions.")
    cost = sum(
        next(r["cost"] for r in e["rooms"] if r["id"] == s["room"])
        for s in e["sessions"]
    )
    reasons = validate(
        e,
        [],
        dict(id="seed", sessions=e["sessions"], changes=[], score=[0, 0, 0, cost]),
    )
    if reasons:
        raise Error(422, "Initial schedule · " + " ".join(reasons[:3]))
    return e


def fingerprint(run, revision, event):
    return hashlib.sha256(
        json.dumps(
            [run, revision, event], sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()
