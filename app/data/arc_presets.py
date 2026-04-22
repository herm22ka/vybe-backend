"""Arc-shape classification + curated presets.

Keeps all user-visible content (labels, colors, emoji, copy) in one place so
the frontend can be re-themed without hunting through router code.
"""
from __future__ import annotations

from typing import List, Optional, Tuple

from app.models.arc import ArcPoint

# ---------------------------------------------------------------------------
# Arc shapes
# ---------------------------------------------------------------------------

# Every shape ships with a gradient, an emoji, and a one-line vibe blurb.
# The frontend renders these as-is; no string-munging needed on the client.
SHAPE_THEMES: dict[str, dict[str, str]] = {
    "Ascent": {
        "emoji": "\U0001F305",  # 🌅
        "color_start": "#1a3a5c",
        "color_end": "#ff9b42",
        "vibe": "A steady climb from quiet to radiant.",
    },
    "Descent": {
        "emoji": "\U0001F327",  # 🌧️
        "color_start": "#7a1fa2",
        "color_end": "#1a1a2e",
        "vibe": "A slow fade toward stillness.",
    },
    "Catharsis": {
        "emoji": "⚡",  # ⚡
        "color_start": "#c51f5d",
        "color_end": "#ffd166",
        "vibe": "Big feelings all the way through.",
    },
    "Meditation": {
        "emoji": "\U0001F9D8",  # 🧘
        "color_start": "#7fb069",
        "color_end": "#2a9d8f",
        "vibe": "A calm, grounded loop.",
    },
    "Journey": {
        "emoji": "\U0001F9ED",  # 🧭
        "color_start": "#2b9eb3",
        "color_end": "#ee964b",
        "vibe": "Twists and turns with a sense of place.",
    },
}


def classify_arc_shape(arc_points: List[ArcPoint]) -> str:
    """Return one of Ascent / Descent / Catharsis / Meditation / Journey.

    Same thresholds as the mood endpoint so the two search surfaces agree.
    """
    if not arc_points:
        return "Journey"
    ys = [p.y for p in arc_points]
    third = max(1, len(ys) // 3)
    first_avg = sum(ys[:third]) / third
    last_avg = sum(ys[-third:]) / third
    diff = last_avg - first_avg

    if diff > 0.3:
        return "Ascent"
    if diff < -0.3:
        return "Descent"
    if first_avg > 0.6 and last_avg > 0.6:
        return "Catharsis"
    if first_avg < 0.35 and last_avg < 0.35:
        return "Meditation"
    return "Journey"


def theme_for_shape(shape: str) -> dict[str, str]:
    return SHAPE_THEMES.get(shape, SHAPE_THEMES["Journey"])


# ---------------------------------------------------------------------------
# Curated presets
# ---------------------------------------------------------------------------


def _ascent(n: int = 7) -> List[dict]:
    return [{"x": i / (n - 1), "y": 0.15 + (i / (n - 1)) * 0.75} for i in range(n)]


def _descent(n: int = 7) -> List[dict]:
    return [{"x": i / (n - 1), "y": 0.9 - (i / (n - 1)) * 0.75} for i in range(n)]


def _mountain(n: int = 9) -> List[dict]:
    pts = []
    for i in range(n):
        x = i / (n - 1)
        # peak at the middle
        y = 0.2 + (1 - abs(2 * x - 1)) * 0.7
        pts.append({"x": x, "y": round(y, 3)})
    return pts


def _valley(n: int = 9) -> List[dict]:
    pts = []
    for i in range(n):
        x = i / (n - 1)
        y = 0.9 - (1 - abs(2 * x - 1)) * 0.7
        pts.append({"x": x, "y": round(y, 3)})
    return pts


def _flat(level: float, n: int = 5) -> List[dict]:
    return [{"x": i / (n - 1), "y": level} for i in range(n)]


PRESETS: List[dict] = [
    {
        "slug": "sunrise",
        "name": "Sunrise",
        "emoji": "\U0001F305",
        "description": "A gentle rise from calm to radiant.",
        "color_start": "#1a3a5c",
        "color_end": "#ff9b42",
        "color_theme": "warm",
        "arc_points": _ascent(),
        "arc_label": "Ascent",
        "sort_order": 10,
    },
    {
        "slug": "heartbreak",
        "name": "Heartbreak",
        "emoji": "\U0001F494",  # 💔
        "description": "A slow slide from bright to blue.",
        "color_start": "#ff7aa2",
        "color_end": "#1a1a2e",
        "color_theme": "cool",
        "arc_points": _descent(),
        "arc_label": "Descent",
        "sort_order": 20,
    },
    {
        "slug": "storm",
        "name": "Storm",
        "emoji": "⛈️",  # ⛈️
        "description": "Quiet tension, then a downpour, then stillness.",
        "color_start": "#2c3e50",
        "color_end": "#e74c3c",
        "color_theme": "dramatic",
        "arc_points": _mountain(),
        "arc_label": "Catharsis",
        "sort_order": 30,
    },
    {
        "slug": "meditation",
        "name": "Meditation",
        "emoji": "\U0001F9D8",
        "description": "A steady low hum — breath, stillness, repeat.",
        "color_start": "#7fb069",
        "color_end": "#2a9d8f",
        "color_theme": "earthy",
        "arc_points": _flat(0.2),
        "arc_label": "Meditation",
        "sort_order": 40,
    },
    {
        "slug": "journey",
        "name": "Journey",
        "emoji": "\U0001F9ED",
        "description": "Ups, downs, and a place to land.",
        "color_start": "#2b9eb3",
        "color_end": "#ee964b",
        "color_theme": "adventurous",
        "arc_points": [
            {"x": 0.0, "y": 0.3},
            {"x": 0.2, "y": 0.55},
            {"x": 0.45, "y": 0.35},
            {"x": 0.7, "y": 0.8},
            {"x": 1.0, "y": 0.5},
        ],
        "arc_label": "Journey",
        "sort_order": 50,
    },
    {
        "slug": "catharsis",
        "name": "Catharsis",
        "emoji": "⚡",
        "description": "Held tension all the way to release.",
        "color_start": "#c51f5d",
        "color_end": "#ffd166",
        "color_theme": "electric",
        "arc_points": _flat(0.8, n=6),
        "arc_label": "Catharsis",
        "sort_order": 60,
    },
    {
        "slug": "nostalgia",
        "name": "Nostalgia",
        "emoji": "\U0001F320",  # 🌠
        "description": "Warm, wistful, soft-focus.",
        "color_start": "#f6d365",
        "color_end": "#fda085",
        "color_theme": "warm",
        "arc_points": _valley(),
        "arc_label": "Descent",
        "sort_order": 70,
    },
    {
        "slug": "hype",
        "name": "Hype",
        "emoji": "\U0001F525",  # 🔥
        "description": "Full-send energy from start to finish.",
        "color_start": "#ff5f6d",
        "color_end": "#ffc371",
        "color_theme": "hot",
        "arc_points": _flat(0.9, n=5),
        "arc_label": "Catharsis",
        "sort_order": 80,
    },
]


def get_preset(slug: str) -> Optional[dict]:
    for p in PRESETS:
        if p["slug"] == slug:
            return p
    return None


# ---------------------------------------------------------------------------
# Seed-genre defaults for Spotify /recommendations
# ---------------------------------------------------------------------------

# Map arc shape -> default seed genres when the caller doesn't specify any.
# Kept short (Spotify caps total seeds at 5) and safe (all are in the Spotify
# genres-seed list).
DEFAULT_SEED_GENRES: dict[str, List[str]] = {
    "Ascent": ["pop", "indie"],
    "Descent": ["acoustic", "sad"],
    "Catharsis": ["rock", "electronic"],
    "Meditation": ["ambient", "chill"],
    "Journey": ["indie", "alternative"],
}


def default_seed_genres(shape: str) -> List[str]:
    return DEFAULT_SEED_GENRES.get(shape, ["pop", "indie"])


# ---------------------------------------------------------------------------
# Arc -> Spotify audio targets
# ---------------------------------------------------------------------------


def arc_to_audio_targets(arc_points: List[ArcPoint]) -> Tuple[float, float]:
    """Return (target_energy, target_valence) clamped to [0, 1].

    Energy = mean Y of the arc (how intense).
    Valence = 0.5 + (last_third - first_third) * 0.5 (rising arcs feel happy).
    """
    ys = [p.y for p in arc_points] or [0.5]
    avg = sum(ys) / len(ys)
    third = max(1, len(ys) // 3)
    first_avg = sum(ys[:third]) / third
    last_avg = sum(ys[-third:]) / third
    trend = last_avg - first_avg

    energy = min(1.0, max(0.0, avg))
    valence = min(1.0, max(0.0, 0.5 + trend * 0.5))
    return energy, valence
