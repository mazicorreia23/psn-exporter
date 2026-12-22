import json
import logging
import time

import pytest
from fake_psn import TOKEN, WRONG_TOKEN, FakePSN, install

import psn_client
from app import Api
from exporter import build_document
from matcher import match_games
from psn_client import PSNClient


@pytest.fixture
def psn(monkeypatch, tmp_path):
    fake = FakePSN()
    install(monkeypatch, tmp_path, fake)
    return fake


@pytest.fixture
def api(tmp_path):
    return Api(tmp_path / "exports", lambda: "")


def wait(api):
    deadline = time.monotonic() + 20
    while (status := api.status())["state"] == "running":
        assert time.monotonic() < deadline
        time.sleep(0.01)
    return status


def export(workers, monkeypatch):
    monkeypatch.setattr(psn_client, "MATCHING_WORKERS", workers)
    client = PSNClient(TOKEN, Quiet)
    trophies, playtimes, warnings = client.collect("Some_User")
    client.close()
    return build_document("Some_User", match_games(trophies, playtimes))["games"], [w.code for w in warnings]


class Quiet:
    def __init__(self, label): ...
    def __enter__(self): return self
    def __exit__(self, *_): ...
    def update(self, done, total): ...


def test_matching_in_parallel_gives_the_same_result(psn, monkeypatch):
    psn.games = 230
    one = export(1, monkeypatch)
    requests_one, psn.matching_requests = psn.matching_requests, 0
    assert psn.most_active == 1
    psn.delay = 0.03  # enough for the requests to overlap
    several = export(4, monkeypatch)
    assert several == one
    assert psn.matching_requests == requests_one
    assert 1 < psn.most_active <= 4


def test_a_rate_limit_while_matching_does_not_change_the_result(psn, monkeypatch):
    expected = export(4, monkeypatch)
    psn.fail_matching = [429]
    assert export(4, monkeypatch) == expected
    psn.fail_matching = [429] * 50
    assert export(4, monkeypatch)[1] == ["matched_by_name"]


def test_full_search(psn, api, tmp_path):
    assert api.start('{"npsso":"' + TOKEN + '"}', " Some_User ") == {}
    status = wait(api)
    assert (status["state"], status["error"], status["warnings"]) == ("done", None, [])
    assert "Crimson Harbor" in api.report()
    saved = json.loads((tmp_path / "exports" / "Some_User.json").read_text("utf-8"))
    assert saved["summary"]["total_games"] == len(saved["games"]) > 0
    assert (tmp_path / "exports" / "Some_User.html").read_text("utf-8") == api.report()


def test_the_token_is_not_kept_anywhere(psn, api, tmp_path, caplog, capfd):
    caplog.set_level(logging.DEBUG)
    api.start(TOKEN, "Some_User")
    status = wait(api)
    seen = [json.dumps(status), api.report(), caplog.text, *capfd.readouterr()]
    files = [f.read_bytes() for f in tmp_path.rglob("*") if f.is_file()]
    assert len(files) >= 3
    assert not any(TOKEN in s for s in seen) and not any(TOKEN.encode() in f for f in files)
    assert TOKEN not in repr(vars(api)) + repr(vars(api._job))


@pytest.mark.parametrize(("token", "online_id", "errors"), [
    ("", "", {"token": "token_missing", "online_id": "online_id_missing"}),
    ("short", "1abc", {"token": "token_format", "online_id": "online_id_format"}),
    (TOKEN, "a b", {"online_id": "online_id_format"}),
])
def test_wrong_data_does_not_start_a_search(psn, api, token, online_id, errors):
    assert api.start(token, online_id) == errors
    assert api.status() == {"state": "idle"}


@pytest.mark.parametrize(("token", "online_id", "error"), [
    (WRONG_TOKEN, "Some_User", "token_refused"),
    (TOKEN, "Nobody", "user_not_found"),
])
def test_errors_from_playstation_allow_a_new_search(psn, api, token, online_id, error):
    api.start(token, online_id)
    assert wait(api)["error"] == error
    api.start(TOKEN, "Some_User")
    assert wait(api)["state"] == "done"


def test_no_connection(psn, api):
    psn.offline = True
    api.start(TOKEN, "Some_User")
    assert wait(api)["error"] == "network"


def test_cancelling_stops_the_requests(psn, api, tmp_path):
    psn.games, psn.delay = 400, 0.02
    api.start(TOKEN, "Some_User")
    while api.status()["step"] != "Matching" or not api.status()["done"]:
        time.sleep(0.01)
    api.cancel()
    assert wait(api)["error"] == "cancelled"
    time.sleep(0.1)
    sent = psn.matching_requests
    time.sleep(0.2)
    assert psn.matching_requests == sent < 80
    assert not (tmp_path / "exports").exists()


def test_the_report_is_shown_even_if_it_cannot_be_saved(psn, tmp_path):
    (tmp_path / "exports").write_text("a file, not a folder")
    api = Api(tmp_path / "exports", lambda: TOKEN)
    assert api.info() == {"has_saved_token": True}
    api.start("", "Some_User")
    status = wait(api)
    assert (status["state"], status["warnings"]) == ("done", ["not_saved"])
    assert api.report()


def test_trophies_of_a_game(psn, api, tmp_path):
    api.start(TOKEN, "Some_User")
    wait(api)
    trophies = api.trophies("NPWR00001_00")["trophies"]
    assert [t["name"] for t in trophies if t["earned"]] == ["Trophy 0", "Trophy 3", "Trophy 6", "Trophy 9"]
    assert len(trophies) == 12 and not trophies[11]["earned"]  # not in PSN's second answer
    assert (trophies[4]["progress_pct"], trophies[4]["earned_by_pct"]) == (40, 60.0)
    assert api.trophies("NPWR00001_00")["trophies"] == trophies
    assert psn.trophy_requests == 2  # asked for only once
    api.trophies("NPWR00002_00")

    games = json.loads((tmp_path / "exports" / "Some_User.json").read_text("utf-8"))["games"]
    assert {g["trophy_list_id"] for g in games if "trophies" in g} == {"NPWR00001_00", "NPWR00002_00"}
    assert "Do the thing number 11" in api.report()


def test_trophies_errors_can_be_tried_again(psn, api):
    api.start(TOKEN, "Some_User")
    wait(api)
    assert api.trophies("../me") == {"error": "unexpected"}
    assert psn.trophy_requests == 0
    psn.fail_trophies = [403, 429]
    assert api.trophies("NPWR00001_00") == {"error": "private_profile"}
    assert api.trophies("NPWR00001_00") == {"error": "rate_limit"}
    assert api.trophies("NPWR00001_00")["trophies"]
    api.cancel()  # "New search"
    assert api.trophies("NPWR00002_00") == {"error": "unexpected"}


def test_the_token_is_forgotten_once_accepted(psn):
    client = PSNClient(TOKEN, Quiet)
    client.verify_token()
    client.collect("Some_User")
    assert client._psnawp.authenticator.npsso_cookie == ""
    client.close()


class Window:
    def __init__(self, answer): self.answer = answer
    def create_file_dialog(self, *_, **__): return self.answer


def test_export_a_copy(psn, api, tmp_path):
    api.start(TOKEN, "Some_User")
    wait(api)
    api._window = Window((str(tmp_path / "copy"),))
    assert api.export("html") == {"path": str(tmp_path / "copy.html")}
    assert (tmp_path / "copy.html").read_text("utf-8") == api.report()
    api._window = Window(str(tmp_path / "copy.json"))
    api.export("json")
    assert json.loads((tmp_path / "copy.json").read_text("utf-8"))["psn_id"] == "Some_User"
    api._window = Window(None)
    assert api.export("html") == {}
    api._window = Window(str(tmp_path / "copy.json" / "x.html"))
    assert api.export("html") == {"error": "export_failed"}
