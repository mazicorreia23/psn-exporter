"""An invented PlayStation, answering the HTTP requests that PSNAWP makes."""

import json
import threading
import time

import requests

TOKEN = "a" * 64
WRONG_TOKEN = "b" * 64


class FakePSN:
    """`games` playable titles. Every 7th is missing from the trophies and every 11th ID is refused."""

    def __init__(self, games=60, delay=0.0):
        self.games = games
        self.delay = delay
        self.fail_matching = []  # status codes for the next matching requests
        self.offline = False
        self.active = self.most_active = 0
        self.matching_requests = 0
        self.trophy_requests = 0
        self.fail_trophies = []  # status codes for the next requests for a game's trophies
        self._lock = threading.Lock()

    def request(self, session, method, url, params=None, data=None, headers=None, timeout=None, **_):
        assert timeout
        if self.offline:
            raise requests.ConnectionError("offline")
        with self._lock:
            self.active += 1
            self.most_active = max(self.most_active, self.active)
        try:
            time.sleep(self.delay)
            with self._lock:
                status, body, extra = self._answer(url, params or {}, headers or {})
        finally:
            with self._lock:
                self.active -= 1
        response = requests.Response()
        response.status_code = status
        response._content = json.dumps(body).encode()
        response.headers.update(extra)
        return response

    def _answer(self, url, params, headers):
        if "oauth/authorize" in url:
            wrong = WRONG_TOKEN in headers["Cookie"]
            query = "error=login_required&error_code=4165" if wrong else "code=v3.x"
            return 302, {}, {"location": f"com.scee.psxandroid.scecompcall://redirect?{query}"}
        if "oauth/token" in url:
            return 200, {"access_token": "x", "refresh_token": "y", "expires_in": 3600,
                         "refresh_token_expires_in": 9999}, {}
        if "profile2" in url:
            if "Nobody" in url:
                return 404, {"error": {"message": "User not found"}}, {}
            return 200, {"profile": {"onlineId": "Some_User", "accountId": "1"}}, {}
        if url.endswith("/titles/trophyTitles"):
            return self._links(params["npTitleIds"].split(","))
        if "/npCommunicationIds/" in url:
            assert params == {"npServiceName": "trophy2" if int(url.split("NPWR")[1][:5]) % 2 else "trophy"}
            return self._game_trophies(url)
        if url.endswith("/trophyTitles"):
            return self._page("trophyTitles", [self._trophies(i) for i in range(self.games) if i % 7], params)
        if "gamelist" in url:
            return self._page("titles", [self._playtime(i) for i in range(self.games)], params)
        return 200, {"accountId": "1"}, {}  # the account that owns the token

    @staticmethod
    def _page(key, items, params):
        start, size = int(params.get("offset", 0)), int(params["limit"])
        page = {key: items[start:start + size], "totalItemCount": len(items)}
        if start + size < len(items):
            page["nextOffset"] = start + size
        return 200, page, {}

    def _links(self, ids):
        self.matching_requests += 1
        if self.fail_matching:
            return self.fail_matching.pop(0), {}, {}
        numbers = [int(i[4:9]) for i in ids]
        if any(n % 11 == 10 for n in numbers):
            return 404, {}, {}
        titles = [
            {"npTitleId": i, "trophyTitles": [self._trophies(n)] if n % 7 else []}
            for i, n in zip(ids, numbers)
        ]
        return 200, {"titles": titles}, {}

    def _game_trophies(self, url):
        """12 trophies. PSN's second answer comes in another order and without the last one (a new expansion)."""
        self.trophy_requests += 1
        if self.fail_trophies:
            return self.fail_trophies.pop(0), {}, {}
        if "/users/" in url:
            earned = [
                {"trophyId": n, "earned": n % 3 == 0, "trophyEarnedRate": str(90 - n * 7.5)}
                | ({"earnedDateTime": f"2025-05-{n + 1:02}T20:00:00Z"} if n % 3 == 0 else {})
                | ({"progress": "4", "progressRate": 40} if n == 4 else {})
                for n in reversed(range(11))
            ]
            return 200, {"trophies": earned}, {}
        kinds = ["platinum", "gold", "silver"] + ["bronze"] * 9
        return 200, {"trophies": [
            {"trophyId": n, "trophyName": f"Trophy {n}", "trophyDetail": f"Do the thing number {n}.",
             "trophyType": kinds[n], "trophyHidden": n in (3, 5)}
            for n in range(12)
        ]}, {}

    @staticmethod
    def _name(i):
        words = ("Crimson", "Silent", "Hollow", "Neon", "Last"), ("Harbor", "Orbit", "Kingdom", "Circuit", "Garden")
        return f"{words[0][i % 5]} {words[1][i // 5 % 5]} {i // 25 + 1}"

    def _trophies(self, i):
        earned = {"bronze": i % 20, "silver": i % 6, "gold": i % 3, "platinum": int(i % 9 == 0)}
        return {
            "npCommunicationId": f"NPWR{i:05}_00", "npServiceName": "trophy2" if i % 2 else "trophy",
            "trophyTitleName": self._name(i),
            "trophyTitlePlatform": "PS5" if i % 2 else "PS4", "progress": 100 if i % 9 == 0 else i * 7 % 100,
            "earnedTrophies": earned, "definedTrophies": {"bronze": 25, "silver": 8, "gold": 4, "platinum": 1},
            "lastUpdatedDateTime": "2026-01-01T00:00:00Z",
        }

    def _playtime(self, i):
        return {
            "titleId": f"CUSA{i:05}_00", "name": self._name(i) + (" Deluxe Edition" if i % 5 == 0 else ""),
            "category": "ps5_native_game" if i % 2 else "ps4_game", "playCount": i + 1,
            "firstPlayedDateTime": "2024-03-01T10:00:00Z", "lastPlayedDateTime": "2026-02-01T10:00:00Z",
            "playDuration": f"PT{i * 13 % 170}H{i % 60}M5S",
        }


def install(monkeypatch, tmp_path, psn):
    """Make PSNAWP talk to `psn`, without waiting between requests."""
    monkeypatch.setattr(requests.Session, "request", lambda self, method, url, **k: psn.request(self, method, url, **k))
    monkeypatch.setattr("pacing.MAX_REQUESTS", 10**6)
    monkeypatch.setattr("pacing.MIN_GAP", 0)
    monkeypatch.setattr("pacing.BACK_OFF_PAUSE", 0)
    monkeypatch.setattr("pacing.BACK_OFF_GAP", 0)
    monkeypatch.setattr("pacing._default_file", lambda: tmp_path / "requests.sqlite")
