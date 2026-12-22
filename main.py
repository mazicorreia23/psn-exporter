"""psn-exporter — export a PSN account's trophies and play time to JSON
and to an HTML page that shows them in the browser.

Usage:
    python main.py                               opens the window
    python main.py [online_id] [--output PATH]   runs in the terminal

In the terminal, without online_id, the program asks for the account name. The
token is read from NPSSO_TOKEN (environment or .env file) or, if that is empty,
asked for. The .exe always opens the window.
"""

from __future__ import annotations

import argparse
import getpass
import os
import sys
from pathlib import Path

try:
    from app import run_window
    from exporter import build_document, save_json, save_text
    from matcher import match_games
    from page import build_page
    from psn_client import (
        NPSSO_LENGTH,
        InvalidTokenError,
        PSNClient,
        PSNError,
        is_valid_npsso_format,
        is_valid_online_id_format,
    )
except ModuleNotFoundError as e:
    sys.exit(
        f"ERROR: the Python module '{e.name}' is missing. Run the program with the Python in .venv, "
        "or install the dependencies: pip install -r requirements.txt"
    )

# Exports go here by default, whatever folder the program is started from.
# True inside the .exe built with PyInstaller.
FROZEN = getattr(sys, "frozen", False)
# The exports folder and .env live next to the .exe, or next to main.py.
APP_DIR = Path(sys.executable).resolve().parent if FROZEN else Path(__file__).resolve().parent
EXPORTS_DIR = APP_DIR / "exports"
ENV_FILE = APP_DIR / ".env"
TOKEN_VARIABLE = "NPSSO_TOKEN"
MAX_TOKEN_ATTEMPTS = 3


def _error(message: str) -> None:
    if sys.stderr is None:  # the .exe has no terminal
        return
    print(f"✖ {message}", file=sys.stderr, flush=True)


def _plural(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular if n == 1 else plural}"


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="psn-exporter",
        description="Export a PSN account's trophies and play time to a JSON file and an HTML page.",
    )
    parser.add_argument(
        "online_id",
        nargs="?",
        help="Online ID (PSN username) to export; without any argument, the window opens",
    )
    parser.add_argument(
        "-o", "--output",
        metavar="PATH",
        help="destination JSON file or folder (default: the program's exports folder); "
        "the HTML page is saved next to it",
    )
    return parser.parse_args(argv)


def _output_path(online_id: str, output: str | None) -> Path:
    if not output:
        return EXPORTS_DIR / f"{online_id}.json"
    path = Path(output).expanduser()
    if path.is_dir() or output.endswith(("/", "\\")):
        return path / f"{online_id}.json"
    return path


def _page_path(json_path: Path) -> Path:
    """The page goes next to the JSON file, with the same name."""
    if json_path.suffix.lower() in (".html", ".htm"):  # never write over the JSON file
        return json_path.with_name(json_path.name + ".html")
    return json_path.with_suffix(".html")


def _online_id_error(online_id: str) -> None:
    _error(
        f"'{online_id}' does not look like a valid Online ID "
        "(3 to 16 characters, starts with a letter; only letters, digits, '-' and '_')."
    )


def _ask_online_id() -> str:
    """Ask for the Online ID until its format is valid."""
    while True:
        online_id = input("Online ID of the account to look up: ").strip()
        if is_valid_online_id_format(online_id):
            return online_id
        _online_id_error(online_id)


def _saved_token() -> str:
    """Return the token from the environment or the .env file ("" if there is none)."""
    if token := os.environ.get(TOKEN_VARIABLE, "").strip():
        return token
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except FileNotFoundError:
        return ""
    except (OSError, UnicodeError):
        _error("Could not read the .env file, so it was ignored.")
        return ""
    for line in lines:
        name, _, value = line.partition("=")
        if name.strip() == TOKEN_VARIABLE:
            return value.strip().strip("\"'")
    return ""


def _connect() -> PSNClient:
    """Get the token, confirm that it was entered and that PlayStation accepts it."""
    problem = ""
    saved = _saved_token()
    if saved:
        print(f"Using the token saved in {TOKEN_VARIABLE}.")
    for attempt in range(1, MAX_TOKEN_ATTEMPTS + 1):
        if saved:
            token, saved = saved, ""  # used once; if it fails, ask for another
        else:
            token = getpass.getpass("NPSSO token (hidden while you type or paste): ").strip()
        if not token:
            problem = "No token was entered. Paste the token and press Enter."
        elif not is_valid_npsso_format(token):
            problem = (
                f"The token must have exactly {NPSSO_LENGTH} letters and digits, but {len(token)} "
                "characters were received. Check that you copied all of it, without quotes."
            )
        else:
            print(f"✔ Token received ({len(token)} characters). Checking it with PlayStation...", flush=True)
            try:
                client = PSNClient(token)
                client.verify_token()
                print("✔ Token accepted.")
                return client
            except InvalidTokenError as e:
                problem = str(e)
        if attempt < MAX_TOKEN_ATTEMPTS:
            _error(f"{problem} (attempt {attempt} of {MAX_TOKEN_ATTEMPTS})")
    raise InvalidTokenError(problem)


def _run(argv: list[str] | None) -> int:
    args = _parse_args(argv)
    online_id = args.online_id.strip() if args.online_id is not None else None

    if online_id is not None and not is_valid_online_id_format(online_id):
        _online_id_error(online_id)
        return 2

    client = _connect()
    if online_id is None:
        online_id = _ask_online_id()

    print(f"Collecting data for '{online_id}'...", flush=True)
    trophies, playtimes, warnings = client.collect(online_id)
    for warning in warnings:
        print(f"⚠ {warning}")

    document = build_document(online_id, match_games(trophies, playtimes))
    path = _output_path(online_id, args.output)
    try:
        save_json(document, path)
    except OSError as e:
        _error(f"Could not save the file '{path}': {e.strerror or type(e).__name__}.")
        return 1

    page_path = _page_path(path)
    try:
        save_text(build_page(document), page_path)
    except OSError as e:
        _error(f"Could not save the page '{page_path}': {e.strerror or type(e).__name__}.")
        page_path = None

    s = document["summary"]
    print(
        f"✔ {_plural(s['total_games'], 'game', 'games')} · {s['total_hours_played']} h · "
        f"{_plural(s['total_trophies_earned'], 'trophy', 'trophies')} · "
        f"{_plural(s['total_platinums'], 'platinum', 'platinums')}"
    )
    print(f"✔ File saved to: {path.resolve()}")
    if page_path is None:
        return 1
    print(f"✔ Page saved to: {page_path.resolve()} (open it in your browser)")
    return 0


def main(argv: list[str] | None = None) -> int:
    # Terminals that cannot show a symbol print "?" instead of crashing.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    try:
        return _run(argv)
    except PSNError as e:
        _error(str(e))
        return e.exit_code
    except (KeyboardInterrupt, EOFError):
        print()
        _error("Operation cancelled.")
        return 130
    except Exception as e:  # noqa: BLE001 — never show a traceback or request details
        _error(f"Unexpected error ({type(e).__name__}). Please try again later.")
        return 1


if __name__ == "__main__":
    # The .exe has no terminal, so it always opens the window.
    if FROZEN or len(sys.argv) == 1:
        sys.exit(run_window(EXPORTS_DIR, _saved_token))
    sys.exit(main())
