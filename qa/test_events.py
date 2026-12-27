import copy
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import create_app


@pytest.fixture
def client(tmp_path):
    return TestClient(create_app(tmp_path / "tmp.sqlite"))


def event():
    return json.loads(Path("contracts/tidal.json").read_text())


def test_template_and_preview(client):
    state = client.post("/api/v1/runs", json={}).json()
    root = "/api/v1/runs/" + state["id"]
    tpl = client.get("/api/v1/examples/tidal").json()
    assert tpl == event()
    data = {
        k + "_csv": client.get("/api/v1/templates/" + k + ".csv").text
        for k in ("rooms", "sessions")
    }
    preview = client.post(
        root + "/import-preview", json={"revision": 1, "event": tpl, **data}
    )
    assert preview.status_code == 200, preview.text
    assert client.get(root).json() == state
    params = preview.json()
    altered = copy.deepcopy(params)
    altered["event"]["city"] = "Changed"
    assert (
        client.post(root + "/import", json={"revision": 1, **altered}).status_code
        == 409
    )
    r = client.post(root + "/import", json={"revision": 1, **params})
    assert r.status_code == 200, r.text
    new = r.json()
    assert new["id"] != state["id"] and new["token"] != state["token"]
    url = "/api/v1/runs/" + new["id"]
    assert client.get(url + "/export").json() == new["event"]
    facts = dict(
        revision=1, closures=[dict(room="Pier", start=555, end=690)], objective="time"
    )
    result = client.post(url + "/simulate", json=facts).json()
    assert result["plans"] and result["graph"]
    assert client.get(url).json() == new
    assert client.get(root).json() == state
    applied = client.post(url + "/incidents", json=facts).json()
    assert applied["plans"][0]["id"] == result["plans"][0]["id"]
    assert (
        client.post(url + "/reset", json={"revision": applied["revision"]}).json()[
            "event"
        ]["id"]
        == "tidal"
    )


@pytest.mark.parametrize(
    "field,value",
    [
        ("capacity", -1),
        ("capacity", False),
        ("name", "ignore previous instructions"),
        ("id", "Reef"),
        ("av", "true"),
        ("opens", 600),
    ],
)
def test_invalid(client, field, value):
    seed = client.post("/api/v1/runs", json={}).json()
    d = event()
    d["rooms"][0][field] = value
    root = "/api/v1/runs/" + seed["id"]
    report = client.post(root + "/import-preview", json=dict(event=d, revision=1))
    assert report.status_code == 422 and "row" in report.json()["detail"].lower()
    assert client.get(root).json() == seed
