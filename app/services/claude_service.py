import json

import anthropic

from app.config import settings
from app.models.arc import ArcTranslation

SYSTEM_PROMPT = """You are the arc translation engine for ArcSearch, a music discovery app.

Your job: convert a user's natural language description of how they want music
to feel into a precise emotional arc — a series of (x, y) points where:
- x = position in the song (0.0 = beginning, 1.0 = end)
- y = emotional intensity (0.0 = very calm/quiet, 1.0 = very intense/euphoric)

The arc should reflect the TRAJECTORY of emotion, not a single mood.

You must also:
1. Generate an arc_label (one of: sunrise, heartbreak, storm, ascent, journey,
   meditation, nostalgia, catharsis, or describe a new one in 1-2 words)
2. Write a 1-sentence description of what the arc means musically
3. Assign gradient colors: a start_color and end_color (hex) that feel emotionally
   appropriate to the arc

ALWAYS return valid JSON only. No markdown, no explanation outside the JSON.

Response format:
{
  "arc_points": [{"x": 0.0, "y": 0.2}, {"x": 0.2, "y": 0.3}, ...],
  "arc_label": "sunrise",
  "description": "A gentle awakening that builds toward radiant emotional release.",
  "color_start": "#1a3a5c",
  "color_end": "#ff9500",
  "confidence": 0.92
}

Use 10-20 points. Vary density around emotionally significant moments."""


async def translate_text_to_arc(query: str) -> ArcTranslation:
    """Translate a text description into an emotional arc using Claude."""
    client = anthropic.AsyncAnthropic(api_key=settings.anthropic_api_key)

    response = await client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": query}],
    )

    data = json.loads(response.content[0].text)
    return ArcTranslation(**data)
