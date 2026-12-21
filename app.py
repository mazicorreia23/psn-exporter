"""The window: the user enters the token and the account, follows the progress and sees the report.

The page in `ui.py` calls the public methods of `Api`; pywebview runs each call
in its own thread. The search has a thread too, so the window never blocks.

The token is held in memory only until PlayStation accepts it. It is never written
to disk, logged or sent back to the page.
"""

from __future__ import annotations

import logging
import re
import sys
import threading
import webbrowser
from collections.abc import Callable
from pathlib import Path

from exporter import build_document, save_json, save_text
from matcher import match_games
from pacing import Cancelled
from page import build_page
from psn_client import (
    InvalidTokenError,
    NetworkError,
    PrivateProfileError,
    PSNClient,
    PSNError,
    RateLimitError,
    UserNotFoundError,
    is_valid_npsso_format,
    is_valid_online_id_format,
)
from ui import PAGE

TITLE = "psn-exporter"
WEBVIEW2_URL = "https://developer.microsoft.com/microsoft-edge/webview2/"
LINKS = {
    "sign_in": "https://www.playstation.com",
    "token": "https://ca.account.sony.com/api/v1/ssocookie",
}
ERROR_CODES = {
    InvalidTokenError: "token_refused",
    UserNotFoundError: "user_not_found",
    PrivateProfileError: "private_profile",
    RateLimitError: "rate_limit",
    NetworkError: "network",
}
# The page where the token is copied shows {"npsso":"..."}: all of it can be pasted.
_NPSSO_JSON = re.compile(r'"npsso"\s*:\s*"([^"]*)"')


def _clean_token(text: str) -> str:
    found = _NPSSO_JSON.search(text)
    return (found[1] if found else text).strip().strip("\"'")


class Job:
    """A search. It never holds the token: only the thread that runs it does."""

    def __init__(self, online_id: str, exports_dir: Path) -> None:
        self.online_id = online_id
        self.exports_dir = exports_dir
        self.state = "running"  # running, done or error
        self.step = "Token"
        self.done = 0
        self.total = 0
        self.error: str | None = None
        self.warnings: list[str] = []
        self.document: dict | None = None
        self.page = ""
        self.saved_to: str | None = None
        self.cancelled = False
        self.client: PSNClient | None = None
        self._services: dict[str, str | None] = {}  # trophy list ID -> service name
        self._lock = threading.Lock()

    def progress(self, label: str) -> JobProgress:
        return JobProgress(self, label)

    def check(self) -> None:
        if self.cancelled:
            raise Cancelled

    def cancel(self) -> None:
        self.cancelled = True
        if self.client is not None:
            self.client.cancel()
            if self.state != "running":  # otherwise, `run` closes it
                self.client.close()

    def start_step(self, label: str) -> None:
        self.check()
        self.done = self.total = 0
        self.step = label

    def run(self, token: str) -> None:
        try:
            self.client = PSNClient(token, self.progress)
            del token
            self.check()  # in case it was cancelled before there was a client
            self.client.verify_token()
            self.start_step("Account")
            trophies, playtimes, warnings = self.client.collect(self.online_id)
            self.start_step("Report")
            self._services = {t.np_communication_id: t.service_name for t in trophies if t.np_communication_id}
            self.document = build_document(self.online_id, match_games(trophies, playtimes))
            self.page = build_page(self.document)
            self.warnings = list(dict.fromkeys(w.code for w in warnings))
            self._save()
            self.state = "done"  # last, so that a finished search is always complete
        except Cancelled:
            self._fail("cancelled")
        except PSNError as e:
            self._fail(ERROR_CODES.get(type(e), "psn"))
        except Exception:  # noqa: BLE001 — a traceback could contain request details
            self._fail("unexpected")
        if self.state != "done" and self.client is not None:  # once done, it is needed by `trophies`
            self.client.close()

    def trophies(self, list_id: str) -> dict:
        """The trophies of a game, asked for only once. They are added to the report and the saved files."""
        if self.state != "done" or list_id not in self._services:
            return {"error": "unexpected"}
        game = next(g for g in self.document["games"] if g["trophy_list_id"] == list_id)
        if "trophies" not in game:
            try:
                found = self.client.game_trophies(list_id, self._services[list_id])
            except PSNError as e:
                return {"error": ERROR_CODES.get(type(e), "psn")}
            except Exception:  # noqa: BLE001 — includes having been cancelled
                return {"error": "unexpected"}
            with self._lock:
                game["trophies"] = found
                self.page = build_page(self.document)
                self._save()
        return {"trophies": game["trophies"]}

    def _save(self) -> None:
        """Same files as in the terminal. If it fails, the report can still be seen and exported."""
        try:
            save_json(self.document, self.exports_dir / f"{self.online_id}.json")
            save_text(self.page, self.exports_dir / f"{self.online_id}.html")
            self.saved_to = str(self.exports_dir)
        except OSError:
            if "not_saved" not in self.warnings:
                self.warnings.append("not_saved")

    def _fail(self, error: str) -> None:
        self.error = error
        self.state = "error"


class JobProgress:
    """Same interface as `ProgressBar`, but the window draws the bar."""

    def __init__(self, job: Job, label: str) -> None:
        self._job = job
        self._label = label

    def __enter__(self) -> JobProgress:
        self._job.start_step(self._label)
        return self

    def __exit__(self, *_) -> None:
        pass

    def update(self, done: int, total: int) -> None:
        self._job.check()
        self._job.done = done
        self._job.total = max(total, done)


class Api:
    """What the page can call. Attributes start with "_" so that pywebview does not expose them."""

    def __init__(self, exports_dir: Path, saved_token: Callable[[], str]) -> None:
        self._exports_dir = exports_dir
        self._saved_token = saved_token
        self._job: Job | None = None
        self._window = None

    def info(self) -> dict:
        """What the page needs to know when it opens."""
        return {"has_saved_token": bool(self._saved_token())}

    def start(self, token: str, online_id: str) -> dict:
        """Check the data and start the search. Return the errors by field; empty if it started."""
        token = _clean_token(str(token)) or self._saved_token()
        online_id = str(online_id).strip()
        errors = {}
        if not online_id:
            errors["online_id"] = "online_id_missing"
        elif not is_valid_online_id_format(online_id):
            errors["online_id"] = "online_id_format"
        if not token:
            errors["token"] = "token_missing"
        elif not is_valid_npsso_format(token):
            errors["token"] = "token_format"
        if errors:
            return errors

        self.cancel()
        self._job = Job(online_id, self._exports_dir)
        threading.Thread(target=self._job.run, args=(token,), daemon=True).start()
        return {}

    def status(self) -> dict:
        job = self._job
        if job is None:
            return {"state": "idle"}
        client = job.client
        return {
            "state": job.state,
            "step": job.step,
            "done": job.done,
            "total": job.total,
            "waiting": client.seconds_waiting() if client is not None else 0,
            "error": job.error,
            "warnings": job.warnings,
            "online_id": job.online_id,
            "saved_to": job.saved_to,
        }

    def cancel(self) -> None:
        if self._job is not None:
            self._job.cancel()

    def report(self) -> str:
        """The HTML page of the last search."""
        return self._job.page if self._job else ""

    def trophies(self, list_id: str) -> dict:
        """The trophies of one game of the report, earned or not."""
        return self._job.trophies(str(list_id)) if self._job else {"error": "unexpected"}

    def export(self, kind: str) -> dict:
        """Ask where to save a copy of the report ("html") or of the data ("json")."""
        import webview

        job = self._job
        if job is None or job.state != "done" or kind not in ("html", "json"):
            return {}
        file_type = "HTML (*.html)" if kind == "html" else "JSON (*.json)"
        chosen = self._window.create_file_dialog(
            webview.FileDialog.SAVE, save_filename=f"{job.online_id}.{kind}", file_types=(file_type,)
        )
        if not chosen:
            return {}
        path = Path(chosen if isinstance(chosen, str) else chosen[0])
        if not path.suffix:
            path = path.with_suffix(f".{kind}")
        try:
            if kind == "html":
                save_text(job.page, path)
            else:
                save_json(job.document, path)
        except OSError:
            return {"error": "export_failed"}
        return {"path": str(path)}

    def open_link(self, name: str) -> None:
        if name in LINKS:
            webbrowser.open(LINKS[name])


def _show_problem(message: str) -> None:
    """The .exe has no terminal, so a problem before the window opens needs its own message."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, message, TITLE, 0x10)
    elif sys.stderr is not None:
        print(f"✖ {message}", file=sys.stderr)


def _has_browser_engine() -> bool:
    """On Windows, without WebView2 pywebview would use Internet Explorer, which cannot show the page."""
    if sys.platform != "win32":
        return True
    from webview.platforms import winforms

    return winforms.renderer == "edgechromium"


def run_window(exports_dir: Path, saved_token: Callable[[], str]) -> int:
    """Open the window and return when it is closed."""
    try:
        import webview
    except ModuleNotFoundError:
        _show_problem("The Python module 'webview' is missing: pip install -r requirements.txt")
        return 1

    logging.getLogger("pywebview").setLevel(logging.CRITICAL)  # its errors include call details
    api = Api(exports_dir, saved_token)
    try:
        if not _has_browser_engine():
            _show_problem(f"Microsoft Edge WebView2 is missing. Install it and try again:\n{WEBVIEW2_URL}")
            return 1
        api._window = webview.create_window(
            TITLE, html=PAGE, js_api=api, width=1180, height=800, min_size=(720, 600), text_select=True
        )
        webview.start()
    except Exception as e:  # noqa: BLE001 — never show a traceback
        _show_problem(f"The window could not be opened ({type(e).__name__}).")
        return 1
    finally:
        api.cancel()
    return 0
