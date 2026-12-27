"""Catch per-instance storage failures at the owner and public API boundary."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack

import pytest
from fastapi.testclient import TestClient

from app import create_app
from qa.production_smoke import approve


def scenario(writer, reader, other_writer):
    seed = writer.post("/api/v1/runs", json={}).json()
    base = "/api/v1/runs/" + seed["id"]
    public = "/api/v1/public/" + seed["token"]

    def post(client, action, body):
        response = client.post(base + "/" + action, json=body)
        assert response.status_code == 200
        return response.json()

    planned = post(
        writer,
        "incidents",
        dict(revision=1, closures=[dict(room="A", start=600, end=840)]),
    )
    old = approve(planned, "D11", "first", True)
    paused = post(writer, "approve", old)
    assert paused["status"] == "paused"
    assert reader.get(base).status_code == 404
    assert reader.get(public + "/schedule").json()["revision"] == 1
    other_writer.cookies.update(writer.cookies)
    changed = post(
        other_writer,
        "faults",
        dict(
            revision=paused["revision"],
            closures=[dict(room=r, start=660, end=720) for r in "DB"],
        ),
    )
    assert writer.post(base + "/approve", json=old).status_code == 409
    approve_body = approve(changed, "B10", "replacement")
    done = post(other_writer, "approve", approve_body)
    assert len(done["checks"]) == 7 and all(c["ok"] for c in done["checks"])
    assert all(x["scope"] == "database" for x in done["checks"][:5])
    assert all(x["scope"] == "in_process_http" for x in done["checks"][5:])
    assert post(writer, "approve", approve_body) == done
    assert [r["key"] for r in done["receipts"]].count("redirect") == 1
    for _ in range(5):
        response = reader.get(public + "/schedule")
        assert (
            response.status_code == 200
            and response.headers["cache-control"] == "no-store"
        )
        schedule = response.json()
        assert schedule["revision"] == done["event"]["revision"]
        assert {s["id"]: (s["room"], s["start"]) for s in schedule["sessions"]} == {
            "K": ("B", 600),
            "W": ("C", 600),
            "L": ("L", 780),
        }
    assert reader.get(public + "/calendar.ics").status_code == 200
    assert not reader.cookies
    return base


def test_shared_file_survives_independent_app_instances(tmp_path):
    with ExitStack() as stack:
        clients = [
            stack.enter_context(TestClient(create_app(tmp_path / "shared.sqlite")))
            for _ in range(3)
        ]
        for client in clients:
            stack.callback(client.app.state.store.db.close)
        scenario(*clients)


def test_production_refuses_temporary_fallback(monkeypatch):
    monkeypatch.delenv("AFTERSHOCK_DATABASE_URL", raising=False)
    with TestClient(create_app(require_shared=True)) as client:
        assert client.get("/healthz").status_code == 200
        assert client.get("/readyz").status_code == 503
        assert client.get("/api/v1/config").json()["storage"] == "unconfigured"
        assert client.post("/api/v1/runs", json={}).status_code == 503
        response = client.get("/api/v1/public/token/schedule")
        assert response.status_code == 503
        assert response.headers["cache-control"] == "no-store"


@pytest.mark.skipif(
    not os.getenv("AFTERSHOCK_TEST_DATABASE_URL"),
    reason="PostgreSQL integration database unavailable",
)
def test_postgres_cross_instance_and_concurrent_approval(monkeypatch):
    monkeypatch.setenv(
        "AFTERSHOCK_DATABASE_URL", os.environ["AFTERSHOCK_TEST_DATABASE_URL"]
    )
    with ExitStack() as stack:
        writer, guest, peer = [
            stack.enter_context(TestClient(create_app(require_shared=True)))
            for _ in range(3)
        ]
        assert writer.get("/readyz").json()["storage"] == "postgresql"
        scenario(writer, guest, peer)
        seed = writer.post("/api/v1/runs", json={}).json()
        base = "/api/v1/runs/" + seed["id"]
        planned = writer.post(
            base + "/incidents",
            json=dict(revision=1, closures=[dict(room="A", start=600, end=840)]),
        ).json()
        peer.cookies.update(writer.cookies)

        def publish(pair):
            client, key = pair
            return client.post(base + "/approve", json=approve(planned, "B11", key))

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(publish, [(writer, "race-a"), (peer, "race-b")]))
        assert sorted(item.status_code for item in results) == [200, 409]
        outcome = next(item.json() for item in results if item.status_code == 200)
        assert len(outcome["receipts"]) == 4
        assert [r["key"] for r in outcome["receipts"]].count("redirect") == 1
        with TestClient(create_app(require_shared=True)) as cold:
            assert (
                cold.get("/api/v1/public/" + seed["token"] + "/schedule").status_code
                == 200
            )
