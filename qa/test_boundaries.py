import pytest
from fastapi.testclient import TestClient

from app import create_app


def test_manual(tmp_path, monkeypatch):
    monkeypatch.delenv("AFTERSHOCK_LIVE", raising=False)
    app = create_app(tmp_path / "manual.db")
    client = TestClient(app)
    assert not client.get("/api/v1/config").json()["live"]
    state = client.post("/api/v1/runs", json={}).json()
    url = "/api/v1/runs/" + state["id"]
    assert client.get("/api/v1/runs/" + state["token"]).status_code == 404
    assert client.get("/api/v1/public/" + state["id"] + "/schedule").status_code == 404
    for values, code in [
        ({"text": "Move it later"}, 422),
        ({"text": "A is closed"}, 503),
        ({"csv": "room,start,end\n"}, 422),
        ({"closures": [{"room": "A", "start": 600, "end": 600}]}, 422),
        ({"csv": "room,start,end\n=bad,10:00,11:00"}, 422),
    ]:
        assert (
            client.post(url + "/incidents", json=dict(values, revision=1)).status_code
            == code
        )
    assert (
        client.post(
            url + "/reset",
            json={"revision": 1},
            headers={"sec-fetch-site": "cross-site"},
        ).status_code
        == 403
    )
    assert client.post(url + "/reset", json={"data": "a" * 9000}).status_code == 413
    template = client.get("/api/v1/template.csv").text
    r = client.post(url + "/incidents", json=dict(revision=1, csv=template))
    assert r.status_code == 200 and len(r.json()["plans"]) == 3


def test_retry_lost_response(tmp_path):
    client = TestClient(create_app(tmp_path / "lost.db"))
    s = client.post("/api/v1/runs", json={}).json()
    base = "/api/v1/runs/" + s["id"]
    s = client.post(
        base + "/incidents",
        json={"revision": 1, "closures": [{"room": "A", "start": 600, "end": 840}]},
    ).json()
    plan = next(p for p in s["plans"] if p["id"] == "D11")
    approval = dict(
        revision=s["revision"],
        plan_id="D11",
        digest=plan["digest"],
        effects=["redirect", "reserve", "publish", "outbox"],
        key="ok",
    )
    assert (
        client.post(base + "/approve", json=dict(approval, digest="0" * 64)).status_code
        == 409
    )
    with pytest.raises(TimeoutError):
        assert client.post(base + "/approve", json=approval).is_success
        raise TimeoutError("simulated loss after commit")
    state = client.post(base + "/approve", json=approval).json()
    assert state["status"] == "verified"
    assert len(state["receipts"]) == 4
    # An old alternative cannot be switched in using a fresh revision after completion.
    other = next(p for p in s["plans"] if p["id"] == "B11")
    assert (
        client.post(
            base + "/approve",
            json=dict(
                approval,
                revision=state["revision"],
                key="other",
                plan_id=other["id"],
                digest=other["digest"],
            ),
        ).status_code
        == 409
    )


def test_corruption_reissue(tmp_path):
    api = create_app(tmp_path / "corrupt.db")
    client = TestClient(api)
    s = client.post("/api/v1/runs", json={}).json()
    url = "/api/v1/runs/" + s["id"]
    s = client.post(
        url + "/incidents",
        json=dict(revision=1, closures=[dict(room="A", start=600, end=840)]),
    ).json()
    p = s["plans"][0]
    body = dict(
        revision=s["revision"],
        plan_id=p["id"],
        digest=p["digest"],
        key="repair",
        effects=["redirect", "reserve", "publish", "outbox"],
    )
    done = client.post(url + "/approve", json=body).json()
    store = api.state.store
    store.db.execute(
        "UPDATE projections SET calendar=? WHERE run_id=?", (b"broken", s["id"])
    )
    failed = client.post(url + "/verify", json=dict(revision=done["revision"])).json()
    assert failed["status"] == "failed"
    result = client.post(
        url + "/repair-calendar",
        json=dict(revision=failed["revision"], digest=p["digest"]),
    )
    assert result.status_code == 200 and result.json()["status"] == "verified"
    assert result.json()["receipts"] == done["receipts"]
    assert (
        client.post(
            url + "/repair-calendar",
            json=dict(revision=failed["revision"], digest=p["digest"]),
        ).status_code
        == 409
    )


def test_no_impact(tmp_path):
    client = TestClient(create_app(tmp_path / "no.db"))
    s = client.post("/api/v1/runs", json={}).json()
    url = "/api/v1/runs/" + s["id"]
    response = client.post(
        url + "/incidents",
        json=dict(revision=1, closures=[dict(room="C", start=600, end=660)]),
    )
    assert response.status_code == 422
    assert client.get(url).json()["receipts"] == []


def test_unpaused_fault_is_rejected(tmp_path):
    client = TestClient(create_app(tmp_path / "unpaused.db"))
    state = client.post("/api/v1/runs", json={}).json()
    url = "/api/v1/runs/" + state["id"]
    result = client.post(
        url + "/faults",
        json={"revision": 1, "closures": [{"room": "D", "start": 660, "end": 720}]},
    )
    assert result.status_code == 409
    assert client.get(url).json() == state
