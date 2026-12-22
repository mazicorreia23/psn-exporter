"""Building the JSON document and saving the exported files."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

from matcher import Game


def _iso_utc(date: datetime | None) -> str | None:
    if date is None:
        return None
    if date.tzinfo is None:
        date = date.replace(tzinfo=timezone.utc)
    return date.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")


def sort_games(games: list[Game]) -> list[Game]:
    """Most hours first; games without play time (`null`) at the end."""
    return sorted(
        games,
        key=lambda g: (g.hours_played is None, -(g.hours_played or 0), g.name.casefold()),
    )


def _game_to_dict(g: Game) -> dict:
    return {
        "name": g.name,
        "platforms": g.platforms,
        "hours_played": g.hours_played,
        "times_played": g.times_played,
        "last_played": _iso_utc(g.last_played),
        "trophies_earned": g.trophies_earned,
        "trophies_total": g.trophies_total,
        "trophy_progress_pct": g.trophy_progress_pct,
        "has_platinum": g.has_platinum,
        "trophy_breakdown": g.trophy_breakdown,
        "first_played": _iso_utc(g.first_played),
        "cover_url": g.cover_url,
        "trophy_list_id": g.np_communication_id,
    }


def build_document(psn_id: str, games: list[Game]) -> dict:
    ordered = sort_games(games)
    return {
        "psn_id": psn_id,
        "generated_at": _iso_utc(datetime.now(timezone.utc)),
        "summary": {
            "total_games": len(ordered),
            "total_hours_played": round(sum(g.hours_played or 0 for g in ordered), 1),
            "total_trophies_earned": sum(g.trophies_earned or 0 for g in ordered),
            "total_platinums": sum((g.trophy_breakdown or {}).get("platinum", 0) for g in ordered),
        },
        "games": [_game_to_dict(g) for g in ordered],
    }


def save_json(document: dict, path: Path) -> Path:
    return save_text(json.dumps(document, ensure_ascii=False, indent=2) + "\n", path)


def save_text(content: str, path: Path) -> Path:
    """Write via a temporary file, so a failure never damages an earlier export."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    try:
        temporary.write_text(content, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)
    return path
