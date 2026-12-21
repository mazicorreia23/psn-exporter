# 🎮 psn-exporter

![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)

Export the trophies and play time of a PlayStation Network account to a clean JSON file and a page you can browse. All you need is its Online ID.

- 🏆 **Trophies and hours together:** matches each game's trophies with its play time
- 🖼️ **Your collection in the browser:** a page with covers, search, filters and sorting
- 🔎 **Any visible account:** yours, or anyone whose privacy settings allow it
- 🔑 **Token check:** confirms that PlayStation accepts your token before starting
- 📊 **Progress bars:** shows how many games have been collected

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
3. Paste your [NPSSO token](#-getting-the-npsso-token) and type the Online ID of the account to export.

The files are saved in an `exports` folder next to the `.exe`. Double-click the `.html` one to see the games.

> [!NOTE]
> The `.exe` is not signed, so Windows may show "Windows protected your PC". Click **More info** and then **Run anyway**.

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
3. You will see something like `{"npsso":"abc123..."}`. Copy only the value (64 characters, without quotes).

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
.venv\Scripts\python.exe main.py                            # asks for the Online ID
.venv\Scripts\python.exe main.py Some_User                  # exports that account
.venv\Scripts\python.exe main.py Some_User -o my_file.json  # chooses the file
```

Files are saved as `exports/<online_id>.json` and `exports/<online_id>.html` by default. With `-o my_file.json`, the page is saved next to it as `my_file.html`. Exporting the same account again replaces its files.

To build the `.exe` and the ZIP yourself (Windows): `powershell -ExecutionPolicy Bypass -File build_exe.ps1`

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
      "cover_url": "https://example.com/cover.png"
    }
  ]
}
```

- Games are sorted by hours played. `trophy_breakdown` counts the trophies **earned**.
- PlayStation only records play time for PS4 and PS5, so PS3 and PS Vita games have `hours_played: null`.
- `first_played` and `cover_url` are `null` when PlayStation does not send them.
- Betas, demos and apps without trophies have most trophy fields set to `null`.
- Trophies and play time are matched by the IDs that PlayStation gives to each game. The game name is only used when there is no ID match, so an occasional game may still appear twice.
- Collections with several trophy lists have a single play time, so they may appear as an extra entry with the hours.
- Matching takes about 3 seconds for every 5 games, because of the request limit.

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

## 🖼️ The page

Open the `.html` file in any recent browser. It lists the games with their covers, hours and trophies, and lets you search, filter by platform or trophies, and sort. Click a game to see all its details. The text is in Portuguese if your browser is, and in English otherwise.

The data is inside the file. Only the covers are loaded from PlayStation's servers, so without Internet access a drawing appears in their place.

## 🌐 The website

`web.py` is a site where each visitor pastes their own token, chooses an Online ID, follows the progress and then browses the games or downloads the JSON.

To try it on your computer (Windows):

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-web.txt
.venv\Scripts\python.exe web.py
```

Then open <http://localhost:8000>.

To put it online, `render.yaml` has the settings for [Render](https://render.com/docs/free): create a new Blueprint there and choose this repository. The free plan goes to sleep after 15 minutes without visits and takes about a minute to wake up.

- The token is sent over HTTPS in the body of the request, is held in memory only during the search, and is never saved or logged. Always serve the site over HTTPS.
- Results stay in memory for up to 30 minutes, or until the visitor starts a new search. A restart loses them.
- Up to 3 searches run at the same time, because PlayStation sees them all coming from the same address. Run a single process.

> [!WARNING]
> The [PSN terms](https://www.playstation.com/en-au/legal/psn-terms-of-service) forbid sharing account details and using unauthorised software, and breaking them can lead to a suspension. A public site asks visitors to take that risk, so keep the notice shown next to the token field.

## 🙏 Credits

Built with [PSNAWP](https://github.com/isFakeAccount/psnawp) and [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz). This is an unofficial project, not affiliated with Sony Interactive Entertainment.
