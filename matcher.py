"""Game name normalisation and matching between trophies and play time.

This module does not depend on the network or on PSNAWP: it only works with the
`TrophyEntry` and `PlaytimeEntry` structures, which keeps it easy to test.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from rapidfuzz import fuzz

# Platforms that record play time (title_stats).
PLAYTIME_PLATFORMS = ("PS4", "PS5")

# Order in which platforms are listed in the JSON.
PLATFORM_ORDER = ("PS5", "PS4", "PS3", "PS Vita", "PC")

# Minimum score (0-100) for an approximate match. Conservative on purpose.
FUZZY_THRESHOLD = 92

_PS = r"(?:ps ?[345]|ps ?vita|playstation ?[345]|playstation ?vita)"
_PS45 = r"(?:ps ?[45]|playstation ?[45])"

# Platform suffixes removed from the end of a name (applied after punctuation is stripped).
# Longer ones come first, so that "edition ps5" does not lose only the "ps5".
# The non-English words are intentional: PSN returns localised game names.
PLATFORM_SUFFIXES = [
    re.compile(rf"\s+(?:edicao|edition|version|versao)(?:\s+(?:para|for|de))?\s+{_PS45}$"),
    re.compile(rf"\s+{_PS45}\s+(?:edition|version|edicao|versao)$"),
    re.compile(rf"\s+(?:remastered|remasterizado|remasterizada)\s+(?:for|para)\s+{_PS45}$"),
    re.compile(rf"\s+(?:for|para)\s+{_PS45}$"),
    re.compile(rf"\s+{_PS}(?:\s+(?:e|and|y|et|und|or|ou))?(?:\s+{_PS45})?$"),
]

_SYMBOLS = re.compile(r"[™®©℠]")
_PUNCTUATION = re.compile(r"[^\w\s]|_")
_SPACES = re.compile(r"\s+")
_NUMBERS = re.compile(r"\d+")


@dataclass
class TrophyEntry:
    """A trophy list (trophy_titles)."""

    name: str
    platforms: list[str]
    np_communication_id: str | None = None
    progress: int | None = None
    earned: dict[str, int] = field(default_factory=dict)  # bronze/silver/gold/platinum
    defined: dict[str, int] = field(default_factory=dict)
    icon_url: str | None = None


@dataclass
class PlaytimeEntry:
    """A play time record (title_stats)."""

    name: str
    platform: str | None  # "PS4", "PS5" or None if unknown
    title_id: str | None = None
    first_played: datetime | None = None
    image_url: str | None = None
    duration: timedelta | None = None
    times_played: int | None = None
    last_played: datetime | None = None


@dataclass
class Game:
    """Result of the matching, ready to export."""

    name: str
    platforms: list[str]
    hours_played: float | None
    times_played: int | None
    last_played: datetime | None
    trophies_earned: int | None
    trophies_total: int | None
    trophy_progress_pct: int | None
    has_platinum: bool
    trophy_breakdown: dict[str, int] | None
    first_played: datetime | None = None
    cover_url: str | None = None


def normalize_name(name: str | None) -> str:
    """Return a canonical form of a game name for comparison.

    Removes ™/®/©, accents, punctuation, duplicate spaces, case differences
    and platform suffixes ("PS4", "PS5 Edition"...).
    """
    if not name:
        return ""
    # Symbols are removed before NFKC, which would turn "™" into "TM".
    text = _SYMBOLS.sub("", name)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = unicodedata.normalize("NFKC", text).casefold()
    text = _PUNCTUATION.sub(" ", text)
    text = _SPACES.sub(" ", text).strip()

    changed = True
    while changed:
        changed = False
        for pattern in PLATFORM_SUFFIXES:
            new = pattern.sub("", text).strip()
            if new and new != text:
                text = new
                changed = True
    return text


def duration_to_hours(duration: timedelta | None) -> float | None:
    """Convert a `timedelta` to hours (float with 1 decimal place)."""
    if duration is None:
        return None
    return round(duration.total_seconds() / 3600, 1)


def _numbers_compatible(a: str, b: str) -> bool:
    """Avoid matching sequels: "spider man" ≠ "spider man 2"."""
    return _NUMBERS.findall(a) == _NUMBERS.findall(b)


def match_games(trophies: list[TrophyEntry], playtimes: list[PlaytimeEntry]) -> list[Game]:
    """Match trophy lists with play time records.

    1. Exact match by normalised name + platform.
    2. Only for what is left: approximate match (rapidfuzz), with a high
       threshold, the same platform and the same numbers in the name.

    Each trophy list can receive at most one play time record per platform
    (e.g. a list shared by PS4+PS5 receives both the PS4 and the PS5 version).
    Anything without a pair is listed on its own, with missing fields as `null`.
    """
    trophy_names = [normalize_name(t.name) for t in trophies]
    playtime_names = [normalize_name(s.name) for s in playtimes]

    # (normalised name, platform) -> trophy list indexes
    index: dict[tuple[str, str], list[int]] = {}
    for i, t in enumerate(trophies):
        for p in t.platforms:
            if p in PLAYTIME_PLATFORMS:
                index.setdefault((trophy_names[i], p), []).append(i)

    taken: set[tuple[int, str]] = set()  # (trophy index, platform)
    pairs: dict[int, list[int]] = {}  # trophy index -> play time indexes
    unmatched: list[int] = []

    # 1) Exact match
    for j, s in enumerate(playtimes):
        platforms = [s.platform] if s.platform else list(PLAYTIME_PLATFORMS)
        chosen = None
        for p in platforms:
            for i in index.get((playtime_names[j], p), []):
                if (i, p) not in taken:
                    chosen = (i, p)
                    break
            if chosen:
                break
        if chosen:
            taken.add(chosen)
            pairs.setdefault(chosen[0], []).append(j)
        else:
            unmatched.append(j)

    # 2) Approximate match (only when the platform is known)
    candidates: list[tuple[float, int, int, str]] = []
    for j in unmatched:
        p = playtimes[j].platform
        if not p or not playtime_names[j]:
            continue
        for i, t in enumerate(trophies):
            if p not in t.platforms or (i, p) in taken or not trophy_names[i]:
                continue
            if not _numbers_compatible(playtime_names[j], trophy_names[i]):
                continue
            score = fuzz.token_sort_ratio(playtime_names[j], trophy_names[i])
            if score >= FUZZY_THRESHOLD:
                candidates.append((score, j, i, p))

    candidates.sort(key=lambda c: -c[0])
    matched: set[int] = set()
    for _, j, i, p in candidates:
        if j in matched or (i, p) in taken:
            continue
        taken.add((i, p))
        matched.add(j)
        pairs.setdefault(i, []).append(j)

    games = [_build_game(t, [playtimes[j] for j in pairs.get(i, [])]) for i, t in enumerate(trophies)]
    for j in unmatched:
        if j not in matched:
            games.append(_build_game(None, [playtimes[j]]))
    return games


def _sort_platforms(platforms: set[str]) -> list[str]:
    return sorted(platforms, key=lambda p: (PLATFORM_ORDER.index(p) if p in PLATFORM_ORDER else 99, p))


def _build_game(trophy: TrophyEntry | None, playtimes: list[PlaytimeEntry]) -> Game:
    platforms = set(trophy.platforms) if trophy else set()
    platforms.update(s.platform for s in playtimes if s.platform)

    durations = [s.duration for s in playtimes if s.duration is not None]
    counts = [s.times_played for s in playtimes if s.times_played is not None]
    dates = [s.last_played for s in playtimes if s.last_played is not None]
    first_dates = [s.first_played for s in playtimes if s.first_played is not None]

    # The game's own cover (the PS5 one first); the trophy list icon only if there is none.
    covers = [s.image_url for s in sorted(playtimes, key=lambda s: s.platform != "PS5") if s.image_url]
    if trophy is not None and trophy.icon_url:
        covers.append(trophy.icon_url)

    if trophy is not None:
        breakdown = {k: trophy.earned.get(k, 0) for k in ("bronze", "silver", "gold", "platinum")}
        earned = sum(breakdown.values())
        total = sum(trophy.defined.get(k, 0) for k in ("bronze", "silver", "gold", "platinum"))
        progress = trophy.progress
        name = trophy.name
    else:
        breakdown = earned = total = progress = None
        name = playtimes[0].name if playtimes else ""

    return Game(
        name=(name or "").strip(),
        platforms=_sort_platforms(platforms),
        hours_played=duration_to_hours(sum(durations, timedelta())) if durations else None,
        times_played=sum(counts) if counts else None,
        last_played=max(dates) if dates else None,
        trophies_earned=earned,
        trophies_total=total,
        trophy_progress_pct=progress,
        has_platinum=bool(breakdown and breakdown["platinum"] > 0),
        trophy_breakdown=breakdown,
        first_played=min(first_dates) if first_dates else None,
        cover_url=covers[0] if covers else None,
    )
