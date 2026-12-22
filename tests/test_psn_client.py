"""The real PSNAWP iterator is used, over fake HTTP responses in PSN's documented format."""

from types import SimpleNamespace

import pytest
from psnawp_api.core.psnawp_exceptions import (
    PSNAWPForbiddenError,
    PSNAWPNotFoundError,
    PSNAWPTooManyRequestsError,
)
from psnawp_api.models.listing import PaginationArguments
from psnawp_api.models.trophies.trophy_titles import TrophyTitleIterator

from matcher import PlaytimeEntry, TrophyEntry, match_games
from pacing import Pacer
from psn_client import PSNClient


class FakeUser:
    """`titles` maps a title ID to its trophy list IDs; None leaves out "trophyTitles"."""

    account_id = "1"

    def __init__(self, titles, error=None):
        self.titles = titles
        self.error = error
        self.requests = []

    def get(self, url, params):
        assert url.endswith("/users/1/titles/trophyTitles")
        ids = params["npTitleIds"].split(",")
        self.requests.append(ids)
        if self.error:
            raise self.error
        if any(i not in self.titles for i in ids):
            raise PSNAWPNotFoundError("Resource not found")
        titles = []
        for i in ids:
            title = {"npTitleId": i}
            if self.titles[i] is not None:
                title["trophyTitles"] = [
                    {"npCommunicationId": c, "trophyTitlePlatform": "PS4"} for c in self.titles[i]
                ]
            titles.append(title)
        return SimpleNamespace(json=lambda: {"titles": titles})

    def trophy_titles_for_title(self, title_ids):
        return TrophyTitleIterator.from_endpoint(
            authenticator=self,
            pagination_args=PaginationArguments(total_limit=None, offset=0, page_size=0),
            account_id=self.account_id,
            title_ids=title_ids,
        )


def link(user, title_ids):
    playtimes = [PlaytimeEntry(name=str(i), platform="PS4", title_id=i) for i in title_ids]
    warnings = []
    PSNClient._link_trophies(user, playtimes, warnings)
    return [s.np_communication_ids for s in playtimes], warnings


def test_asks_for_at_most_five_titles_at_a_time():
    titles = {f"CUSA{n}": [f"NPWR{n}"] for n in range(12)}
    user = FakeUser(titles)
    links, warnings = link(user, titles)
    assert sorted(len(r) for r in user.requests) == [2, 5, 5]  # sent at the same time, in any order
    assert links == [(f"NPWR{n}",) for n in range(12)]
    assert warnings == []


def test_one_bad_title_does_not_affect_the_others():
    user = FakeUser({"A": ["NPWR_A"], "NO_LIST": None, "EMPTY": [], "B": ["NPWR_1", "NPWR_2"]})
    links, warnings = link(user, ["A", "NO_LIST", "UNKNOWN", "EMPTY", "B"])
    assert links == [("NPWR_A",), (), None, (), ("NPWR_1", "NPWR_2")]
    assert warnings == []


def test_titles_without_id_are_not_requested():
    user = FakeUser({"A": ["NPWR_A"]})
    links, _ = link(user, [None, "A", "A"])
    assert user.requests == [["A"]]
    assert links == [None, ("NPWR_A",), ("NPWR_A",)]


@pytest.mark.parametrize("error", [PSNAWPForbiddenError("x"), PSNAWPTooManyRequestsError("x")])
def test_a_refused_lookup_only_adds_a_warning(error):
    links, warnings = link(FakeUser({"A": ["NPWR_A"]}, error), ["A"])
    assert links == [None]
    assert len(warnings) == 1


def test_collect_links_editions_through_the_title_id(monkeypatch):
    user = FakeUser({"CUSA_PREMIUM": ["NPWR_GTA"]})
    data = {
        "Trophies": [TrophyEntry("Grand Theft Auto V", ["PS4"], "NPWR_GTA")],
        "Play time": [PlaytimeEntry("Grand Theft Auto V: Premium Edition", "PS4", "CUSA_PREMIUM", times_played=3)],
    }
    user.trophy_titles = user.title_stats = None
    client = PSNClient.__new__(PSNClient)
    client._pacer = Pacer(":memory:")
    monkeypatch.setattr(client, "get_user", lambda online_id: user)
    monkeypatch.setattr(client, "_fetch", lambda label, *_: data[label])
    trophies, playtimes, warnings = client.collect("Some_User")
    assert [(g.name, g.times_played) for g in match_games(trophies, playtimes)] == [("Grand Theft Auto V", 3)]
    assert warnings == []
