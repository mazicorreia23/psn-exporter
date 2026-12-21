import logging
import threading
import time

import pytest

pytest.importorskip("flask")

import web
from matcher import PlaytimeEntry, TrophyEntry
from psn_client import InvalidTokenError, Notice, UserNotFoundError

TOKEN = "Ab1" * 21 + "z"


class FakeClient:
    """Replaces PSNClient; `behaviour` runs inside `collect`."""

    behaviour = None
    tokens = []
    closed = 0

    def __init__(self, token, progress):
        FakeClient.tokens.append(token)
        self.progress = progress

    def verify_token(self):
        pass

    def close(self):
        FakeClient.closed += 1

    def collect(self, online_id):
        if self.behaviour:
            type(self).behaviour(self)
        with self.progress("Trophies") as bar:
            bar.update(1, 1)
        return (
            [TrophyEntry("Jogo <b>é</b>", ["PS5"], "N1", 50, {"gold": 1}, {"gold": 2})],
            [PlaytimeEntry("Jogo <b>é</b>", "PS5", "P1", times_played=2)],
            [Notice("skipped", "a"), Notice("skipped", "b")],
        )


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(web, "PSNClient", FakeClient)
    monkeypatch.setattr(web, "_jobs", {})
    FakeClient.behaviour = None
    FakeClient.tokens = []
    FakeClient.closed = 0
    return web.app.test_client()


def start(client, token=TOKEN, online_id="Some_User"):
    return client.post("/api/searches", json={"token": token, "online_id": online_id})


def wait(client, job_id):
    for _ in range(200):
        data = client.get(f"/api/searches/{job_id}").json
        if data.get("state") != "running":
            return data
        time.sleep(0.01)
    raise AssertionError("the search did not end")


def raises(error):
    def behaviour(self):
        raise error
    return behaviour


def test_a_search_gives_the_json_and_the_page(client):
    job_id = start(client).json["id"]
    data = wait(client, job_id)
    assert (data["state"], data["warnings"]) == ("done", ["skipped"])
    result = client.get(f"/api/searches/{job_id}/json")
    assert result.headers["Content-Disposition"] == 'attachment; filename="Some_User.json"'
    assert result.json["games"][0]["name"] == "Jogo <b>é</b>"
    assert list(result.json) == ["psn_id", "generated_at", "summary", "games"]
    page = client.get(f"/api/searches/{job_id}/page")
    assert b"Some_User" in page.data and b"<b>" not in page.data
    assert FakeClient.closed == 1


@pytest.mark.parametrize("token, online_id, error", [
    ("short", "Some_User", "token_format"),
    (None, "Some_User", "token_format"),
    (TOKEN, "../etc", "online_id_format"),
    (TOKEN, 5, "online_id_format"),
])
def test_bad_input_is_refused_before_contacting_psn(client, token, online_id, error):
    response = start(client, token, online_id)
    assert (response.status_code, response.json["error"]) == (400, error)
    assert FakeClient.tokens == []


def test_only_json_is_accepted(client):
    response = client.post("/api/searches", data={"token": TOKEN, "online_id": "Some_User"})
    assert response.status_code == 400


@pytest.mark.parametrize("error, code", [
    (InvalidTokenError("x"), "token_refused"),
    (UserNotFoundError("x"), "user_not_found"),
    (RuntimeError(f"Cookie: npsso={TOKEN}"), "unexpected"),
])
def test_errors_never_show_or_log_the_token(client, caplog, error, code):
    caplog.set_level(logging.DEBUG)
    FakeClient.behaviour = raises(error)
    job_id = start(client).json["id"]
    data = wait(client, job_id)
    assert data["error"] == code
    assert TOKEN not in str(data) and TOKEN not in caplog.text
    assert TOKEN not in str(vars(web._jobs[job_id]))
    assert client.get(f"/api/searches/{job_id}/json").status_code == 404
    assert FakeClient.closed == 1


def test_there_is_a_limit_of_searches_at_the_same_time(client):
    release = threading.Event()
    FakeClient.behaviour = lambda self: release.wait(5)
    ids = [start(client).json["id"] for _ in range(web.MAX_RUNNING)]
    refused = start(client)
    assert (refused.status_code, refused.json["error"]) == (503, "busy")
    release.set()
    for job_id in ids:
        wait(client, job_id)
    assert start(client).status_code == 202


def test_cancelling_stops_the_search(client):
    release = threading.Event()
    FakeClient.behaviour = lambda self: release.wait(5)
    job_id = start(client).json["id"]
    assert client.delete(f"/api/searches/{job_id}").status_code == 204
    release.set()
    assert wait(client, job_id)["error"] == "stopped"


def test_a_search_nobody_follows_is_stopped(client, monkeypatch):
    monkeypatch.setattr(web, "ABANDONED_AFTER", -1)
    job_id = start(client).json["id"]
    assert wait(client, job_id)["error"] == "stopped"


def test_old_results_are_forgotten(client, monkeypatch):
    job_id = start(client).json["id"]
    wait(client, job_id)
    monkeypatch.setattr(web, "RESULT_LIFETIME", -1)
    assert client.get(f"/api/searches/{job_id}/json").status_code == 404


def test_the_real_client_has_a_timeout_and_can_be_closed():
    from psn_client import REQUEST_TIMEOUT, PSNClient
    client = PSNClient(TOKEN, web.Job("Some_User").progress)
    session = client._psnawp.authenticator.request_builder.session
    assert session.request.keywords == {"timeout": REQUEST_TIMEOUT}
    client.close()
