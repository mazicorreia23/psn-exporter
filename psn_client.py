"""Access to the PlayStation API through PSNAWP.

The NPSSO token is only passed to PSNAWP in memory. Library exceptions are
always replaced by our own, with fixed messages (`raise ... from None`), so
that no request details ever reach the terminal.
"""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from functools import partial

import requests
from psnawp_api import PSNAWP
from psnawp_api.core.psnawp_exceptions import (
    PSNAWPAuthenticationError,
    PSNAWPBadRequestError,
    PSNAWPError,
    PSNAWPForbiddenError,
    PSNAWPInvalidTokenError,
    PSNAWPNotFoundError,
    PSNAWPTooManyRequestsError,
    PSNAWPUnauthorizedError,
)
from psnawp_api.utils import API_PATH, BASE_PATH

from matcher import PlaytimeEntry, TrophyEntry
from pacing import Pacer
from progress import ProgressBar

# PSNAWP writes request headers, with the token, to its debug log.
logging.getLogger("psnawp").disabled = True

NPSSO_LENGTH = 64
REQUEST_TIMEOUT = 30  # seconds; without it, a stalled connection would wait forever
# PSN rejects requests for the trophy lists of more than 5 titles.
TITLES_PER_REQUEST = 5
# Requests in flight at the same time while matching. `Pacer` limits how often they start.
MATCHING_WORKERS = 4
_NPSSO_FORMAT = re.compile(r"[A-Za-z0-9]{64}")
_ONLINE_ID_FORMAT = re.compile(r"[A-Za-z][A-Za-z0-9_-]{2,15}")

_TROPHY_PLATFORMS = {"PS3": "PS3", "PSVITA": "PS Vita", "PS4": "PS4", "PS5": "PS5", "PSPC": "PC"}
_PLAYTIME_PLATFORMS = {"ps4_game": "PS4", "ps5_native_game": "PS5"}


# --- Exceptions ---------------------------------------------------------------

class PSNError(Exception):
    """Error with a message ready to be shown to the user."""

    exit_code = 1


class InvalidTokenError(PSNError):
    exit_code = 2


class UserNotFoundError(PSNError):
    exit_code = 3


class PrivateProfileError(PSNError):
    exit_code = 4


class RateLimitError(PSNError):
    exit_code = 5


class NetworkError(PSNError):
    exit_code = 6


MSG_TOKEN = (
    "The NPSSO token is invalid or has expired. Sign in at playstation.com and "
    "get a new token (see the README)."
)
MSG_RATE_LIMIT = (
    "PlayStation refused the requests because there were too many (rate limit). "
    "Wait a few minutes and try again."
)
MSG_NETWORK = "Could not reach the PlayStation servers. Check your Internet connection."


class Notice(str):
    """A warning ready to be shown, with a code for interfaces that translate it."""

    code: str

    def __new__(cls, code: str, text: str) -> Notice:
        notice = super().__new__(cls, text)
        notice.code = code
        return notice


@contextmanager
def _translate_errors(action: str) -> Iterator[None]:
    """Turn library errors into our own. "Forbidden"/"not found" are left to the caller."""
    try:
        yield
    except (PSNAWPForbiddenError, PSNAWPNotFoundError):
        raise
    except (PSNAWPAuthenticationError, PSNAWPInvalidTokenError, PSNAWPUnauthorizedError):
        raise InvalidTokenError(MSG_TOKEN) from None
    except PSNAWPTooManyRequestsError:
        raise RateLimitError(MSG_RATE_LIMIT) from None
    except requests.RequestException:
        raise NetworkError(MSG_NETWORK) from None
    except PSNAWPError:
        raise PSNError(f"The PlayStation API returned an error while {action}.") from None


# --- Validation ---------------------------------------------------------------

def is_valid_npsso_format(token: str) -> bool:
    """The NPSSO has 64 alphanumeric characters."""
    return bool(_NPSSO_FORMAT.fullmatch(token or ""))


def is_valid_online_id_format(online_id: str) -> bool:
    """Online ID: 3 to 16 characters, starts with a letter; letters, digits, '-' and '_'."""
    return bool(_ONLINE_ID_FORMAT.fullmatch(online_id or ""))


# --- Client -------------------------------------------------------------------

class PSNClient:
    # Called with a label; returns a context manager with `update(done, total)`.
    _progress: Callable = ProgressBar

    def __init__(self, npsso: str, progress: Callable = ProgressBar, pacer: Pacer | None = None) -> None:
        # PSNAWP only authenticates on the first request: see verify_token().
        self._psnawp = PSNAWP(npsso)
        self._progress = progress
        self._pacer = pacer or Pacer()
        self._account_id = ""  # of the last account collected

        authenticator = self._psnawp.authenticator
        builder = authenticator.request_builder
        builder.session.request = partial(builder.session.request, timeout=REQUEST_TIMEOUT)
        builder.limiter.close()
        builder.limiter = self._pacer

        # Only one thread may renew the access token; the others wait and use the new one.
        refresh, lock = authenticator.fetch_access_token_from_refresh, threading.Lock()

        def refresh_once() -> None:
            with lock:
                refresh()

        authenticator.fetch_access_token_from_refresh = refresh_once

    def cancel(self) -> None:
        """Stop sending requests; can be called from another thread."""
        self._pacer.cancel()

    def seconds_waiting(self) -> int:
        """How long until the next request, when the request limit is holding it back."""
        return self._pacer.seconds_waiting()

    def close(self) -> None:
        """Release the connections; for programs that keep running after an export."""
        self._psnawp.authenticator.request_builder.session.close()
        self._pacer.close()

    def verify_token(self) -> None:
        """Make a small request to confirm that PlayStation accepts the token."""
        try:
            with _translate_errors("checking the token"):
                _ = self._psnawp.me().account_id
        except (PSNAWPForbiddenError, PSNAWPNotFoundError):
            raise PSNError("The PlayStation API returned an error while checking the token.") from None
        # From here on, PSNAWP uses the access it was given: the token is no longer needed.
        self._psnawp.authenticator.npsso_cookie = ""

    def get_user(self, online_id: str):
        try:
            with _translate_errors("looking up the user"):
                return self._psnawp.user(online_id=online_id)
        except PSNAWPNotFoundError:
            raise UserNotFoundError(f"There is no PSN account with the Online ID '{online_id}'.") from None
        except PSNAWPForbiddenError:
            raise PSNError("PlayStation denied access to this user.") from None

    def collect(self, online_id: str) -> tuple[list[TrophyEntry], list[PlaytimeEntry], list[Notice]]:
        """Return (trophies, play times, warnings)."""
        user = self.get_user(online_id)
        self._account_id = user.account_id
        warnings: list[Notice] = []

        trophies = self._fetch("Trophies", user.trophy_titles, _convert_trophies, warnings, self._progress)
        if trophies is None:
            warnings.append(Notice("trophies_private", "This profile's trophy list is private."))

        playtimes = self._fetch("Play time", user.title_stats, _convert_playtime, warnings, self._progress)
        if playtimes is None:
            warnings.append(Notice("hours_private", "This profile's game history (play time) is private."))

        if trophies is None and playtimes is None:
            raise PrivateProfileError(
                f"The profile of '{online_id}' is private: neither the trophies nor the game history "
                "are visible. The account owner has to change the privacy settings."
            )
        if trophies and playtimes:
            try:
                self._link_trophies(user, playtimes, warnings, self._progress, self._pacer.back_off)
            except BaseException:  # e.g. Ctrl+C: the other threads must stop too
                self.cancel()
                raise
        return trophies or [], playtimes or [], warnings

    def game_trophies(self, np_communication_id: str, service_name: str | None) -> list[dict]:
        """Every trophy of a game (expansions too), saying which ones the account has. Makes 2 requests."""
        ids = {"np_communication_id": np_communication_id, "trophy_group_id": "all"}
        paths = (
            API_PATH["trophies_for_title"].format(**ids),
            API_PATH["trophies_earned_for_title"].format(account_id=self._account_id, **ids),
        )
        try:
            with _translate_errors("collecting the trophies"):
                # Without a limit, PSN sends all of them in one answer.
                defined, earned = (
                    self._psnawp.authenticator.get(
                        url=BASE_PATH["trophies"] + path, params={"npServiceName": service_name or "trophy"}
                    ).json().get("trophies") or []
                    for path in paths
                )
        except PSNAWPForbiddenError:
            raise PrivateProfileError("The trophies of this game are private.") from None
        except PSNAWPNotFoundError:
            raise PSNError("PlayStation did not find the trophies of this game.") from None
        except RateLimitError:
            self._pacer.back_off()
            raise
        # Matched by ID: PSN may leave out of the second answer the trophies added after the account last played.
        by_id = {t.get("trophyId"): t for t in earned}
        return [_trophy_to_dict(t, by_id.get(t.get("trophyId"), {})) for t in defined]

    @classmethod
    def _link_trophies(
        cls,
        user,
        playtimes: list[PlaytimeEntry],
        warnings: list[Notice],
        progress: Callable = ProgressBar,
        back_off: Callable[[], None] | None = None,
    ) -> None:
        """Fill in `np_communication_ids`, asking PSN for the trophy list of each title ID.

        The time goes into waiting for PSN, so several requests are made at once.
        If PSN says there were too many, `back_off` is called and the ones left
        are made one by one.

        This only improves the matching: if it fails, the titles left are matched
        by name instead of losing the whole export.
        """
        title_ids = list(dict.fromkeys(s.title_id for s in playtimes if s.title_id))
        batches = [title_ids[i:i + TITLES_PER_REQUEST] for i in range(0, len(title_ids), TITLES_PER_REQUEST)]
        links: dict[str, tuple[str, ...]] = {}
        done: set[int] = set()  # indexes of the batches already answered

        def fetch(workers: int) -> None:
            """Fetch the batches left. On an error, let the requests in flight finish and raise it."""
            error: Exception | None = None
            stop = threading.Event()

            def ask(batch: list[str]) -> dict[str, tuple[str, ...]] | None:
                return None if stop.is_set() else cls._fetch_links(user, batch)

            pool = ThreadPoolExecutor(workers, thread_name_prefix="matching")
            try:
                futures = {
                    pool.submit(ask, batch): i
                    for i, batch in enumerate(batches) if i not in done
                }
                for future in as_completed(futures):
                    try:
                        answer = future.result()
                    except Exception as e:  # noqa: BLE001 — raised again below
                        error = error or e
                        stop.set()
                        continue
                    if answer is None:
                        continue
                    links.update(answer)
                    done.add(futures[future])
                    bar.update(sum(len(batches[i]) for i in done), len(title_ids))
            finally:
                stop.set()
                pool.shutdown(wait=False, cancel_futures=True)
            if error:
                raise error

        try:
            with _translate_errors("matching the games"), progress("Matching") as bar:
                try:
                    fetch(MATCHING_WORKERS)
                except PSNAWPTooManyRequestsError:
                    if back_off is None:
                        raise
                    back_off()
                    fetch(1)
        except (PSNError, PSNAWPForbiddenError):
            warnings.append(Notice(
                "matched_by_name",
                "PlayStation did not say which trophies belong to some games, so those were matched "
                "by name: a few may appear twice.",
            ))
        for s in playtimes:
            s.np_communication_ids = links.get(s.title_id)

    @classmethod
    def _fetch_links(cls, user, title_ids: list[str]) -> dict[str, tuple[str, ...]]:
        """Return the trophy list IDs of each title; titles unknown to PSN are left out."""
        links: dict[str, tuple[str, ...]] = {title_id: () for title_id in title_ids}
        try:
            for t in user.trophy_titles_for_title(title_ids=title_ids):
                if t.np_title_id in links and t.np_communication_id:
                    links[t.np_title_id] += (t.np_communication_id,)
        except (PSNAWPNotFoundError, PSNAWPBadRequestError, TypeError) as e:
            # One title can spoil the whole request: PSN rejects unknown IDs, and
            # PSNAWP raises TypeError if a title comes without its "trophyTitles".
            if len(title_ids) > 1:
                return {k: v for title_id in title_ids for k, v in cls._fetch_links(user, [title_id]).items()}
            return links if isinstance(e, TypeError) else {}
        return links

    @staticmethod
    def _fetch(
        label: str, get_items: Callable, convert: Callable, warnings: list[Notice], progress: Callable = ProgressBar
    ) -> list | None:
        """Fetch every item, showing progress. Return None if the data is private.

        An item with unexpected data is skipped (with a warning) instead of
        losing the whole export.
        """
        results = []
        skipped = 0
        try:
            with _translate_errors("collecting the data"), progress(label) as bar:
                items = get_items()
                for done, item in enumerate(items, start=1):
                    try:
                        results.append(convert(item))
                    except (AttributeError, TypeError, ValueError):
                        skipped += 1
                    bar.update(done, len(items))
        except PSNAWPForbiddenError:
            return None
        except PSNAWPNotFoundError:
            raise PSNError("The PlayStation API returned an error while collecting the data.") from None
        if skipped:
            warnings.append(Notice(
                "skipped", f"{label}: {skipped} item(s) skipped because PSN returned unexpected data."
            ))
        return results


# --- Conversion of PSNAWP objects ---------------------------------------------

def _enum_value(value) -> str:
    return str(getattr(value, "value", value))


def _trophy_set_to_dict(trophy_set) -> dict[str, int]:
    return {k: int(getattr(trophy_set, k, 0) or 0) for k in ("bronze", "silver", "gold", "platinum")}


def _trophy_to_dict(defined: dict, earned: dict) -> dict:
    """`defined` describes the trophy; `earned` is the account's situation."""
    rate = earned.get("trophyEarnedRate")
    return {
        "name": defined.get("trophyName") or "",
        "detail": defined.get("trophyDetail") or "",
        "type": defined.get("trophyType"),
        "hidden": bool(defined.get("trophyHidden")),
        "icon_url": defined.get("trophyIconUrl"),
        "earned": bool(earned.get("earned")),
        "earned_at": earned.get("earnedDateTime"),
        "earned_by_pct": float(rate) if rate is not None else None,
        "progress_pct": earned.get("progressRate"),
    }


def _convert_trophies(t) -> TrophyEntry:
    platforms = [
        _TROPHY_PLATFORMS.get(_enum_value(p), _enum_value(p))
        for p in (t.title_platform or [])
        if _enum_value(p) != "UNKNOWN"
    ]
    return TrophyEntry(
        name=t.title_name or "",
        platforms=platforms,
        np_communication_id=t.np_communication_id,
        progress=t.progress,
        earned=_trophy_set_to_dict(t.earned_trophies),
        defined=_trophy_set_to_dict(t.defined_trophies),
        icon_url=t.title_icon_url,
        service_name=t.np_service_name,
    )


def _convert_playtime(s) -> PlaytimeEntry:
    category = _enum_value(s.category) if s.category is not None else None
    return PlaytimeEntry(
        name=s.name or "",
        platform=_PLAYTIME_PLATFORMS.get(category),
        title_id=s.title_id,
        duration=s.play_duration,
        times_played=s.play_count,
        last_played=s.last_played_date_time,
        first_played=s.first_played_date_time,
        image_url=s.image_url,
    )
