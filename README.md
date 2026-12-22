# 🎮 psn-exporter

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)

See the trophies and play time of a PlayStation Network account in one window, and export them to an HTML report and a clean JSON file. All you need is its Online ID.

- 🏆 **Trophies and hours together:** matches each game's trophies with its play time
- 🖼️ **Your collection in a report:** covers, search, filters and sorting
- ✅ **What is missing:** open a game to see which trophies you have and which you do not
- 🔎 **Any visible account:** yours, or anyone whose privacy settings allow it
- 🔑 **Token check:** confirms that PlayStation accepts your token before starting
- 🪟 **A single window:** enter the data, follow the progress, see the report and export it
- 📊 **Progress:** shows the current step and how much is left, and can be cancelled at any time

It also works in the terminal:

```text
✔ Token received (64 characters). Checking it with PlayStation...
✔ Token accepted.
Online ID of the account to look up: Some_User
Collecting data for 'Some_User'...
Trophies   [██████████████████████████████] 100%  120/120
Play time  [██████████████████████████████] 100%  95/95
Matching   [██████████████████████████████] 100%  95/95
✔ 131 games · 1520.4 h · 2310 trophies · 14 platinums
✔ File saved to: exports/Some_User.json
✔ Page saved to: exports/Some_User.html (open it in your browser)
```

## ⬇️ Download (Windows, no installation)

1. Download **`psn-exporter-windows.zip`** from the [latest release](https://github.com/mazicorreia23/psn-exporter/releases/latest) and unzip it.
2. Double-click **`psn-exporter.exe`**.
3. In the window, type the Online ID of the account to look up and paste your [NPSSO token](#-getting-the-npsso-token).

The report opens in the same window. The files are also saved in an `exports` folder next to the `.exe`, and **Export report** saves a copy wherever you want.

> [!NOTE]
> The `.exe` is not signed, so Windows may show "Windows protected your PC". Click **More info** and then **Run anyway**.
>
> The window uses [Microsoft Edge WebView2](https://developer.microsoft.com/microsoft-edge/webview2/), which comes with Windows 11 and most Windows 10 computers. If it is missing, the program tells you.

## 🚀 Running from source

You need Python 3.10 or later. Download or clone this repository, open a terminal in its folder and run:

**Windows (PowerShell)**

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS / Linux**

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

## 🔑 Getting the NPSSO token

1. Sign in at <https://www.playstation.com> with your PSN account.
2. In the same browser, open <https://ca.account.sony.com/api/v1/ssocookie>.
3. You will see something like `{"npsso":"abc123..."}`. In the window, you can paste all of it. In the terminal, paste only the value (64 characters, without quotes).

The token is only used to sign in. The account that gets exported is the one whose Online ID you enter.

The program asks for the token on every run and never saves it. To avoid pasting it each time, copy `.env.example` to `.env` and fill it in:

```ini
NPSSO_TOKEN=your_token_here
```

> [!WARNING]
> The NPSSO token gives access to your account. Never share it. `.env` stores it as plain text and is ignored by Git.

## ▶️ Usage

On macOS / Linux, use `.venv/bin/python` instead of `.venv\Scripts\python.exe`.

```powershell
.venv\Scripts\python.exe main.py                            # opens the window
.venv\Scripts\python.exe main.py Some_User                  # exports that account in the terminal
.venv\Scripts\python.exe main.py Some_User -o my_file.json  # chooses the file
```

Files are saved as `exports/<online_id>.json` and `exports/<online_id>.html` by default. With `-o my_file.json`, the page is saved next to it as `my_file.html`. Exporting the same account again replaces its files.

On Linux, the window also needs a browser engine: `python -m pip install "pywebview[qt]"`.

To build the `.exe` and the ZIP yourself (Windows): `powershell -ExecutionPolicy Bypass -File build_exe.ps1`

GitHub also builds it for every pull request. Pushing a tag such as `v2.0.0` creates a draft release with the ZIP, to be published by hand.

To run the tests (no PSN account needed): `python -m pip install pytest` and then `python -m pytest`, with the Python in `.venv`.

## 📄 Output

```json
{
  "psn_id": "Some_User",
  "generated_at": "2026-01-01T12:00:00Z",
  "summary": {
    "total_games": 1,
    "total_hours_played": 42.5,
    "total_trophies_earned": 30,
    "total_platinums": 0
  },
  "games": [
    {
      "name": "Example Game",
      "platforms": ["PS5"],
      "hours_played": 42.5,
      "times_played": 18,
      "last_played": "2025-12-30T21:15:00Z",
      "trophies_earned": 30,
      "trophies_total": 45,
      "trophy_progress_pct": 58,
      "has_platinum": false,
      "trophy_breakdown": { "bronze": 24, "silver": 5, "gold": 1, "platinum": 0 },
      "first_played": "2025-10-02T18:40:00Z",
      "cover_url": "https://example.com/cover.png",
      "trophy_list_id": "NPWR00000_00"
    }
  ]
}
```

- Games are sorted by hours played. `trophy_breakdown` counts the trophies **earned**.
- PlayStation only records play time for PS4 and PS5, so PS3 and PS Vita games have `hours_played: null`.
- In the window, games you have opened also have `trophies`: every trophy of the game, with its name, description, type and whether it was earned (`earned`, `earned_at`).
- `first_played` and `cover_url` are `null` when PlayStation does not send them.
- Betas, demos and apps without trophies have most trophy fields set to `null`.
- Trophies and play time are matched by the IDs that PlayStation gives to each game. The game name is only used when there is no ID match, so an occasional game may still appear twice.
- Collections with several trophy lists have a single play time, so they may appear as an extra entry with the hours.
- Matching makes one request for every 5 games, up to 4 at the same time. The program sends at most 300 requests every 15 minutes, counting earlier runs, and waits when it reaches that limit. If PlayStation still refuses one, it pauses for a minute and goes on at one request every 3 seconds.

<details>
<summary>Exit codes</summary>

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Generic error |
| 2 | Invalid command, Online ID format or token (including expired tokens) |
| 3 | Online ID does not exist |
| 4 | Private profile |
| 5 | Too many requests (rate limit) |
| 6 | No Internet connection |
| 130 | Cancelled by the user |

</details>

## 🖼️ The report

It opens in the program's window, and the saved `.html` file opens in any recent browser. It lists the games with their covers, hours and trophies, and lets you search, filter by platform or trophies, and sort. Click a game to see all its details. In the program's window, that also loads its trophies and shows which ones are missing and which ones were earned; it takes 2 requests, so it is done one game at a time. A saved or exported report only has the trophies of the games you opened before. The text is in Portuguese if your browser is, and in English otherwise.

The data is inside the file. Only the covers are loaded from PlayStation's servers, so without Internet access a drawing appears in their place.

## 🙏 Credits

Built with [PSNAWP](https://github.com/isFakeAccount/psnawp), [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) and [pywebview](https://github.com/r0x0r/pywebview). This is an unofficial project, not affiliated with Sony Interactive Entertainment.
