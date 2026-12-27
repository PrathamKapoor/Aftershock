"""Serving identity regressions for the pinned NVIDIA endpoint."""

import httpx
import pytest

from qa.diagnose_nvidia import metadata
from service import intake


@pytest.mark.parametrize(
    "enabled,returned,expected",
    [
        ("0", intake._MODEL, "exact"),
        ("0", intake._OBSERVED_ALIAS, "mismatch"),
        ("1", intake._OBSERVED_ALIAS, "accepted_observed_alias"),
        ("1", None, "missing"),
        ("1", "private/" + intake._MODEL, "mismatch"),
        ("1", intake._OBSERVED_ALIAS + "-other", "mismatch"),
    ],
)
def test_identity_in_diagnostic_and_adapter(monkeypatch, enabled, returned, expected):
    monkeypatch.setenv(intake._ALIAS_ENV, enabled)
    monkeypatch.setenv("AFTERSHOCK_API_KEY", "synthetic")
    monkeypatch.setattr(intake, "_calls", 0)
    payload = {"model": intake._MODEL}
    data = {
        "model": returned,
        "choices": [{"message": {"content": "READY"}, "finish_reason": "stop"}],
    }

    def fake_post(self, url, **kwargs):
        assert url == intake._BASE + "/chat/completions"
        assert kwargs["json"]["model"] == intake._MODEL
        return httpx.Response(200, json=data, request=httpx.Request("POST", url))

    monkeypatch.setattr(httpx.Client, "post", fake_post)
    assert metadata(data, 200, payload, "synthetic")["model_identity"] == expected
    if expected in ("exact", "accepted_observed_alias"):
        assert intake._post(payload, 4) == data
    else:
        with pytest.raises(RuntimeError, match="Unexpected model identity"):
            intake._post(payload, 4)
    assert intake.model_identity("unrelated", returned) not in (
        "exact",
        "accepted_observed_alias",
    )
