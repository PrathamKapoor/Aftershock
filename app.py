"""One origin for the organizer, attendee view and sandbox API."""

import asyncio
import os
import secrets
import sqlite3
import time
from collections import Counter
from pathlib import Path
from typing import Literal

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

import engine
import event_io
from engine.validate import validate
from service import Error, Store
from service.readback import check
from service.storage import StorageUnavailable

ROOT = Path(__file__).resolve().parent
API = "/api/v1"
RUN = API + "/runs/{id}"
PUB = API + "/public/{token}"


class Fields(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Revision(Fields):
    revision: int = Field(ge=1)


class Closure(Fields):
    room: str = Field(pattern=event_io.CODE)
    start: int = Field(ge=0, lt=1440)
    end: int = Field(gt=0, le=1440)

    @model_validator(mode="after")
    def ordered(self):
        if self.start >= self.end:
            raise ValueError("The closure must end later than it starts.")
        return self


Objective = Literal["fewest", "time", "cost"]


class Preview(Revision):
    event: dict
    rooms_csv: str | None = None
    sessions_csv: str | None = None


class Confirm(Revision):
    event: dict
    digest: str = Field(pattern="^[a-f0-9]{64}$")


class Incident(Revision):
    objective: Objective = "fewest"
    confirm_constraints: bool = False
    closures: list[Closure] | None = Field(None, min_length=1, max_length=12)
    text: str | None = Field(None, min_length=1, max_length=500)
    csv: str | None = Field(None, min_length=1, max_length=4096)


class Fault(Revision):
    closures: list[Closure] = Field(min_length=1, max_length=12)


class Simulation(Fault):
    objective: Objective = "fewest"


class Reissue(Revision):
    digest: str = Field(pattern="^[a-f0-9]{64}$")


class Approval(Revision):
    plan_id: str = Field(max_length=50)
    digest: str = Field(pattern="^[a-f0-9]{64}$")
    effects: list[str] = Field(max_length=4)
    key: str = Field(pattern="^[a-zA-Z0-9._-]{1,100}$")
    pause: bool = False


def owner(request: Request):
    return request.cookies.get("aftershock", "")


def error(code, detail):
    return JSONResponse(
        {"detail": detail}, status_code=code, headers={"Cache-Control": "no-store"}
    )


def create_app(path=None, *, require_shared=False):
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    database_url = os.getenv("AFTERSHOCK_DATABASE_URL") if path is None else None
    if database_url:
        store = Store(database_url=database_url)
    elif require_shared:
        store = None
    else:
        store = Store(path or os.getenv("AFTERSHOCK_DB", str(ROOT / "demo.sqlite")))
    api.state.store = store
    hits = Counter()
    window = 0

    @api.middleware("http")
    async def boundary(request, call_next):
        nonlocal window
        if request.url.path.startswith(API):
            now = int(time.monotonic() // 60)
            if window != now:
                hits.clear()
                window = now
            ip = request.client.host if request.client else "local"
            bucket = (ip, request.method)
            hits[bucket] += 1
            if hits[bucket] > (90 if request.method == "POST" else 600):
                return error(429, "Please wait a minute before retrying.")
            if request.method == "POST":
                if request.headers.get("sec-fetch-site", "same-origin") not in (
                    "same-origin",
                    "none",
                ):
                    return error(403, "Use this site's controls.")
                if (
                    request.headers.get("content-type", "").split(";")[0]
                    != "application/json"
                ):
                    return error(415, "JSON required.")
                length = request.headers.get("content-length", "")
                if (
                    not length.isdecimal()
                    or len(length) > 5
                    or int(length)
                    > (
                        49152
                        if request.url.path.endswith(("/import", "/import-preview"))
                        else 8192
                    )
                    or "transfer-encoding" in request.headers
                ):
                    return error(
                        413,
                        "Limit import requests to 48 KiB and other requests to 8 KiB.",
                    )
        if (
            store is None
            and request.url.path.startswith(API)
            and request.url.path != API + "/config"
        ):
            return error(503, "Shared schedule storage is not configured.")
        res = await call_next(request)
        res.headers.update(
            {
                "Referrer-Policy": "no-referrer",
                "X-Content-Type-Options": "nosniff",
                "X-Frame-Options": "DENY",
                "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            }
        )
        if request.url.path.startswith(API):
            res.headers["Cache-Control"] = "no-store"
            res.headers["Vercel-CDN-Cache-Control"] = "no-store"
            res.headers["CDN-Cache-Control"] = "no-store"
        return res

    @api.exception_handler(Error)
    async def problem(req, exc):
        return error(exc.status, exc.detail)

    @api.exception_handler(RequestValidationError)
    async def invalid(req, exc):
        return error(
            422, "Check the fields, room and time range. End must be later than start."
        )

    @api.get("/healthz")
    def health():
        return {"ok": True}

    @api.exception_handler(StorageUnavailable)
    async def storage_error(req, exc):
        return error(503, "Schedule store unavailable. Try again shortly.")

    @api.get("/readyz")
    def ready():
        if store is None:
            return error(503, "Shared schedule storage is not configured.")
        try:
            store.ready()
        except (sqlite3.Error, StorageUnavailable):
            return error(503, "Schedule store unavailable.")
        return {"ready": True, "storage": "postgresql" if store.shared else "sqlite"}

    @api.get(API + "/config")
    def config():
        from service.intake import configured, selected_model

        live = store is not None and configured()
        return {
            "live": live,
            "model": selected_model() if live else None,
            "storage": ("postgresql" if store.shared else "sqlite")
            if store
            else "unconfigured",
        }

    @api.post(API + "/runs")
    def create(req: Request, response: Response, body: Fields):
        key = owner(req) or secrets.token_urlsafe(32)
        response.set_cookie(
            "aftershock",
            key,
            httponly=True,
            samesite="strict",
            secure=req.url.scheme == "https",
            max_age=604800,
        )
        return store.create(key)

    @api.get(RUN)
    def read(req: Request, id: str):
        return store.read(owner(req), id)

    @api.get(RUN + "/events")
    def events(req: Request, id: str, after: int = 0):
        return store.events(owner(req), id, after)

    @api.get(API + "/template.csv")
    def template():
        from engine.closures import template

        return Response(
            template(),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=closures.csv"},
        )

    @api.get(API + "/examples/{key}")
    def example(key: str):
        return event_io.example(key)

    @api.get(API + "/templates/{key}.csv")
    def sample(key: str):
        return Response(
            event_io.csv_template(key),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename={key}.csv"},
        )

    @api.get(RUN + "/export")
    def export(req: Request, id: str, response: Response):
        response.headers["Content-Disposition"] = "attachment; filename=event-v1.json"
        return store.original(owner(req), id)

    def current(req, id, revision):
        state = store.read(owner(req), id)
        if revision != state["revision"]:
            raise Error(409, "Schedule changed. Refresh before replanning.")
        return state

    @api.post(RUN + "/import-preview")
    def preview(req: Request, id: str, body: Preview):
        current(req, id, body.revision)
        event = event_io.normalize(body.event, body.rooms_csv, body.sessions_csv)
        return {
            "event": event,
            "digest": event_io.fingerprint(id, body.revision, event),
        }

    @api.post(RUN + "/import")
    def confirm(req: Request, id: str, body: Confirm):
        current(req, id, body.revision)
        event = event_io.normalize(body.event)
        if event_io.fingerprint(id, body.revision, event) != body.digest:
            raise Error(409, "Event changed. Preview again before importing.")
        return store.create(owner(req), event, source=(id, body.revision))

    def check_rows(state, rows, require_hit=True):
        if not rows:
            raise Error(422, "Add at least one closure below the header.")
        rooms = {r["id"] for r in state["event"]["rooms"]}
        if any(c["room"] not in rooms for c in rows):
            raise Error(422, "Unknown room. Choose a room from this event.")
        if require_hit and not any(
            s["room"] == c["room"]
            and s["start"] < c["end"]
            and c["start"] < s["start"] + s["duration"]
            for s in state["event"]["sessions"]
            for c in rows
        ):
            raise Error(
                422, "No published session overlaps that closure. No repair is needed."
            )

    @api.post(RUN + "/simulate")
    def simulate(req: Request, id: str, body: Simulation):
        state = current(req, id, body.revision)
        rows = [x.model_dump() for x in body.closures]
        check_rows(state, rows)
        result = engine.solve(state["event"], rows, body.objective)
        for plan in result["plans"]:
            if validate(state["event"], rows, plan):
                raise Error(409, "Invalid preview. Recalculate.")
        state.update(result)
        state.update(
            closures=rows,
            objective=body.objective,
            selected=None,
            preview=True,
            checks=[],
            trace=[],
            published=False,
            mode="manual",
            agent={},
        )
        return state

    @api.post(RUN + "/incidents")
    def incident(req: Request, id: str, body: Incident):
        state = current(req, id, body.revision)
        if sum(x is not None for x in (body.closures, body.csv, body.text)) != 1:
            raise Error(422, "Choose structured closures, CSV or one incident note.")
        mode = "manual"
        trace = []
        objective = body.objective
        agent = None
        changed = None

        def emit(*args):
            store.observe(owner(req), id, body.revision, *args)

        try:
            if body.text:
                from constraints import confirmed, ground_note
                from service.agent import investigate
                from service.intake import configured

                if body.text.strip().lower().rstrip(".!?") == "move it later":
                    raise Error(422, "Which session should move, and to what time?")
                note = ground_note(body.text, state["event"], body.confirm_constraints)
                changed = confirmed(note, state["event"], body.confirm_constraints)
                if not configured():
                    raise Error(503, "Text intake is offline. Use the room controls.")
                if changed:
                    state["event"] = changed
                emit(
                    "agent",
                    "investigate",
                    "started",
                    "Reading the current schedule",
                    "No reservation or publication yet",
                )
                agent = investigate(note, state, emit)
                rows, trace, objective = (
                    agent["closures"],
                    agent["trace"],
                    agent["objective"],
                )
                mode = "live"
            elif body.csv:
                from engine.closures import parse_csv

                rows = parse_csv(body.csv, [r["id"] for r in state["event"]["rooms"]])
            else:
                rows = [x.model_dump() for x in body.closures]
        except ValueError as e:
            if body.text:
                emit(
                    "agent",
                    "investigate",
                    "stopped",
                    "No changes made",
                    "Clarification required",
                )
            raise Error(422, str(e)) from None
        except RuntimeError:
            emit(
                "agent",
                "investigate",
                "offline",
                "Investigation interrupted",
                "Use the room controls",
            )
            raise Error(503, "Text intake failed. Use the room controls.") from None
        check_rows(state, rows)
        for c in rows:
            trace.append(
                f"{c['room']} closed {clock(c['start'])}–{clock(c['end'])} IST"
            )
        for s in state["event"]["sessions"]:
            if s["pinned"]:
                trace.append(f"{s['name']} · locked at {clock(s['start'])}")
            elif any(c["room"] == s["room"] for c in rows):
                trace.append(
                    f"{s['name']} · {s['people']} seats · finish by {clock(s['until'])}"
                )
        if agent is None:
            agent = {
                "incident": rows,
                "observations": [],
                "budget": {"model_turns": 0},
                "reason": "Ranked by the selected preference.",
            }
        return store.incident(
            owner(req), id, rows, body.revision, trace, mode, objective, agent, changed
        )

    def read_back(key, id, state):
        selected = next(
            (p for p in state["plans"] if p["id"] == state.get("selected")), None
        )
        if not selected or not state.get("published"):
            raise Error(409, "Publish an approved schedule before checking it.")

        async def fetch():
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=api),
                base_url="http://aftershock.local",
            ) as client:
                checks = await check(client, state, selected)
            return [dict(item, scope="in_process_http") for item in checks]

        return store.verify(key, id, state["revision"], asyncio.run(fetch()))

    @api.post(RUN + "/approve")
    def approve(req: Request, id: str, body: Approval):
        current = store.read(owner(req), id)
        if current["revision"] == body.revision and not current.get("published"):
            candidate = next(
                (p for p in current["plans"] if p["id"] == body.plan_id), None
            )
            if candidate is None or validate(
                current["event"], current["closures"], candidate
            ):
                raise Error(409, "Plan no longer passes validation. Recalculate.")
        state = store.approve(owner(req), id, body.model_dump())
        if not body.pause and state["status"] == "ready":
            return read_back(owner(req), id, state)
        return state

    @api.post(RUN + "/faults")
    def faults(req: Request, id: str, body: Fault):
        check_rows(
            current(req, id, body.revision),
            [x.model_dump() for x in body.closures],
            False,
        )
        return store.faults(owner(req), id, body.model_dump())

    @api.post(RUN + "/verify")
    def verify(req: Request, id: str, body: Revision):
        state = store.read(owner(req), id)
        if state["revision"] != body.revision:
            raise Error(409, "Refresh this run before checking.")
        return read_back(owner(req), id, state)

    @api.post(RUN + "/repair-calendar")
    def repair(req: Request, id: str, body: Reissue):
        state = store.reissue(owner(req), id, body.revision, body.digest)
        return read_back(owner(req), id, state)

    @api.post(RUN + "/reset")
    def reset(req: Request, id: str, body: Revision):
        return store.reset(owner(req), id, body.revision)

    @api.get(PUB + "/schedule")
    def schedule(token: str):
        return store.public(token)

    @api.get(PUB + "/calendar.ics")
    def calendar(token: str):
        return Response(
            store.calendar(token),
            media_type="text/calendar",
            headers={"Content-Disposition": "attachment; filename=event.ics"},
        )

    if (ROOT / "web/out").is_dir():
        api.mount("/", StaticFiles(directory=ROOT / "web/out", html=True))
    return api


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"
