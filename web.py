"""The website: each visitor pastes their own token and chooses an Online ID.

Run it on this computer with `python web.py`, or on a server with
`gunicorn --workers 1 --threads 8 web:app`. It must be a single process, because
the searches are kept in its memory.

The visitor's token gives access to their PSN account. It arrives in the body of
a POST request (never in an address), is held in memory only while the search
runs, and is never written to disk, logged or sent back.
"""

from __future__ import annotations

import logging
import secrets
import threading
import time

from flask import Flask, Response, jsonify, request

from exporter import build_document
from matcher import match_games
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

# Every search leaves from the same IP address, which PlayStation may block.
MAX_RUNNING = 3
MAX_FINISHED = 30
RESULT_LIFETIME = 30 * 60  # seconds a finished search stays in memory
# A search nobody is following is stopped. Browsers slow background tabs down to
# about one request a minute, so this has to be longer than that.
ABANDONED_AFTER = 3 * 60

ERROR_CODES = {
    InvalidTokenError: "token_refused",
    UserNotFoundError: "user_not_found",
    PrivateProfileError: "private_profile",
    RateLimitError: "rate_limit",
    NetworkError: "network",
}
SITE_CSP = (
    "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; "
    "frame-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)
PAGE_CSP = (
    "default-src 'none'; img-src https: http: data:; style-src 'unsafe-inline'; "
    "script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
)

# PSNAWP writes request headers, with the token, to its debug log.
logging.getLogger("psnawp").disabled = True

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 4096
app.json.ensure_ascii = False
app.json.sort_keys = False

_jobs: dict[str, Job] = {}
_lock = threading.Lock()


class Stopped(Exception):
    """The visitor cancelled the search or closed the page."""


class Job:
    """A search. It never holds the token: only the thread that runs it does."""

    def __init__(self, online_id: str) -> None:
        self.online_id = online_id
        self.state = "running"  # running, done or error
        self.step = "Token"
        self.done = 0
        self.total = 0
        self.error: str | None = None
        self.warnings: list[str] = []
        self.document: dict | None = None
        self.cancelled = False
        self.last_seen = time.monotonic()
        self.finished_at = 0.0

    def progress(self, label: str) -> JobProgress:
        return JobProgress(self, label)

    def check(self) -> None:
        if self.cancelled or time.monotonic() - self.last_seen > ABANDONED_AFTER:
            raise Stopped

    def finish(self, state: str, error: str | None = None) -> None:
        self.error = error
        self.finished_at = time.monotonic()
        self.state = state  # last, so that a finished job is always complete


class JobProgress:
    """Same interface as `ProgressBar`, but the browser draws the bar."""

    def __init__(self, job: Job, label: str) -> None:
        self._job = job
        self._label = label

    def __enter__(self) -> JobProgress:
        self._job.check()
        self._job.done = self._job.total = 0
        self._job.step = self._label
        return self

    def __exit__(self, *_) -> None:
        pass

    def update(self, done: int, total: int) -> None:
        self._job.check()
        self._job.done = done
        self._job.total = max(total, done)


def _run(job: Job, token: str) -> None:
    client = None
    try:
        client = PSNClient(token, job.progress)
        del token
        client.verify_token()
        job.check()
        trophies, playtimes, warnings = client.collect(job.online_id)
        job.document = build_document(job.online_id, match_games(trophies, playtimes))
        job.warnings = list(dict.fromkeys(w.code for w in warnings))
        job.finish("done")
    except Stopped:
        job.finish("error", "stopped")
    except PSNError as e:
        job.finish("error", ERROR_CODES.get(type(e), "psn"))
    except Exception as e:  # noqa: BLE001 — a traceback could contain request details
        app.logger.error("Search failed: %s", type(e).__name__)
        job.finish("error", "unexpected")
    finally:
        if client is not None:
            client.close()


def _clean_up() -> None:
    """Forget old results. Call with the lock held."""
    now = time.monotonic()
    finished = sorted(
        ((job.finished_at, key) for key, job in _jobs.items() if job.state != "running"), reverse=True
    )
    for position, (finished_at, key) in enumerate(finished):
        if position >= MAX_FINISHED or now - finished_at > RESULT_LIFETIME:
            del _jobs[key]


def _find(job_id: str) -> Job | None:
    with _lock:
        _clean_up()
        job = _jobs.get(job_id)
    if job:
        job.last_seen = time.monotonic()
    return job


def _error(code: str, status: int):
    return jsonify(error=code), status


@app.after_request
def _security_headers(response: Response) -> Response:
    headers = response.headers
    headers.setdefault("Content-Security-Policy", SITE_CSP)
    headers["X-Content-Type-Options"] = "nosniff"
    headers["Referrer-Policy"] = "no-referrer"
    headers["Strict-Transport-Security"] = "max-age=31536000"  # ignored by browsers on http://
    headers["Cache-Control"] = "no-cache" if request.endpoint in ("index", "static") else "no-store"
    return response


@app.get("/")
def index():
    return app.send_static_file("index.html")


@app.get("/healthz")
def health():
    return "ok"


@app.post("/api/searches")
def start():
    # Only JSON is accepted: other sites' pages cannot send it here.
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return _error("bad_request", 400)
    token, online_id = data.get("token"), data.get("online_id")
    if not isinstance(token, str) or not is_valid_npsso_format(token):
        return _error("token_format", 400)
    if not isinstance(online_id, str) or not is_valid_online_id_format(online_id):
        return _error("online_id_format", 400)

    job = Job(online_id)
    job_id = secrets.token_urlsafe(24)
    with _lock:
        _clean_up()
        if sum(j.state == "running" for j in _jobs.values()) >= MAX_RUNNING:
            return _error("busy", 503)
        _jobs[job_id] = job
    threading.Thread(target=_run, args=(job, token), daemon=True).start()
    return jsonify(id=job_id), 202


@app.get("/api/searches/<job_id>")
def status(job_id: str):
    job = _find(job_id)
    if job is None:
        return _error("lost", 404)
    return jsonify(
        state=job.state, step=job.step, done=job.done, total=job.total,
        error=job.error, warnings=job.warnings, online_id=job.online_id,
    )


@app.delete("/api/searches/<job_id>")
def forget(job_id: str):
    with _lock:
        job = _jobs.get(job_id)
        if job:
            job.cancelled = True
            # A running search still counts towards the limit until its thread stops.
            if job.state != "running":
                del _jobs[job_id]
    return "", 204


@app.get("/api/searches/<job_id>/json")
def result_json(job_id: str):
    job = _find(job_id)
    if job is None or job.state != "done":
        return _error("lost", 404)
    response = Response(app.json.dumps(job.document, indent=2) + "\n", mimetype="application/json")
    response.headers["Content-Disposition"] = f'attachment; filename="{job.online_id}.json"'
    return response


@app.get("/api/searches/<job_id>/page")
def result_page(job_id: str):
    job = _find(job_id)
    if job is None or job.state != "done":
        return _error("lost", 404)
    response = Response(build_page(job.document), mimetype="text/html")
    response.headers["Content-Security-Policy"] = PAGE_CSP
    return response


if __name__ == "__main__":
    print("Open http://localhost:8000 in your browser (Ctrl+C to stop).")
    logging.getLogger("werkzeug").setLevel(logging.ERROR)
    app.run(host="127.0.0.1", port=8000, threaded=True)
