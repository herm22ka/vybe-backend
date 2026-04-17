"""Unit tests for app.services.claude_service.translate_text_to_arc."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import pytest
from pydantic import ValidationError

from app.models.arc import ArcTranslation
from app.services.claude_service import SYSTEM_PROMPT, translate_text_to_arc


def _mock_anthropic_response(text: str):
    """Build an object that looks like an Anthropic SDK response."""
    return SimpleNamespace(content=[SimpleNamespace(type="text", text=text)])


class TestTranslateTextToArc:
    async def test_happy_path_parses_arc_translation(self, claude_fixtures):
        payload = claude_fixtures["sunrise_arc"]
        with patch("app.services.claude_service.anthropic.AsyncAnthropic") as cls:
            instance = cls.return_value
            instance.messages = SimpleNamespace(create=AsyncMock(
                return_value=_mock_anthropic_response(json.dumps(payload))
            ))
            result = await translate_text_to_arc("gentle sunrise")

        assert isinstance(result, ArcTranslation)
        assert result.arc_label == "sunrise"
        assert result.confidence == pytest.approx(0.92)
        assert len(result.arc_points) == 5
        assert result.arc_points[0].x == 0.0

    async def test_passes_correct_model_and_system_prompt(self, claude_fixtures):
        payload = claude_fixtures["heartbreak_arc"]
        with patch("app.services.claude_service.anthropic.AsyncAnthropic") as cls:
            create = AsyncMock(return_value=_mock_anthropic_response(json.dumps(payload)))
            cls.return_value.messages = SimpleNamespace(create=create)
            await translate_text_to_arc("heartbreak song")

        kwargs = create.call_args.kwargs
        assert kwargs["model"] == "claude-sonnet-4-20250514"
        assert kwargs["max_tokens"] == 500
        assert kwargs["system"] == SYSTEM_PROMPT
        assert kwargs["messages"] == [{"role": "user", "content": "heartbreak song"}]

    async def test_malformed_json_raises(self):
        with patch("app.services.claude_service.anthropic.AsyncAnthropic") as cls:
            cls.return_value.messages = SimpleNamespace(create=AsyncMock(
                return_value=_mock_anthropic_response("not json at all")
            ))
            with pytest.raises(json.JSONDecodeError):
                await translate_text_to_arc("bad response")

    async def test_missing_required_field_raises_validation_error(self):
        incomplete = {"arc_points": [{"x": 0.0, "y": 0.1}], "arc_label": "x"}
        with patch("app.services.claude_service.anthropic.AsyncAnthropic") as cls:
            cls.return_value.messages = SimpleNamespace(create=AsyncMock(
                return_value=_mock_anthropic_response(json.dumps(incomplete))
            ))
            with pytest.raises(ValidationError):
                await translate_text_to_arc("incomplete")

    async def test_uses_api_key_from_settings(self, claude_fixtures):
        payload = claude_fixtures["sunrise_arc"]
        with patch("app.services.claude_service.anthropic.AsyncAnthropic") as cls:
            cls.return_value.messages = SimpleNamespace(create=AsyncMock(
                return_value=_mock_anthropic_response(json.dumps(payload))
            ))
            await translate_text_to_arc("anything")
            cls.assert_called_once_with(api_key="test-anthropic-key")
