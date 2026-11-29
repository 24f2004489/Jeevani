import asyncio

import pytest

from app import dialogue


@pytest.mark.parametrize("key", [key for key in dialogue.LINES if key not in {"greeting", "open", "emergency", "readback"}])
def test_malayalam_templates_cover_fixed_prompts_without_translation(monkeypatch, key):
    async def no_translation(*_args):
        return None

    monkeypatch.setattr(dialogue.providers, "translate", no_translation)
    result = asyncio.run(dialogue.localize(dialogue.LINES[key], "ml-IN"))
    assert result == dialogue.TEMPLATES["ml-IN"][key]
    assert any("\u0d00" <= char <= "\u0d7f" for char in result)


def test_malayalam_templates_render_dynamic_greeting_followup_and_readback(monkeypatch):
    async def no_translation(*_args):
        return None

    monkeypatch.setattr(dialogue.providers, "translate", no_translation)
    prompts = [
        ("Hello, this is Jeevani, calling from your clinic about Arjun. Is this a good time to talk for two minutes?", "Arjun"),
        ("How has Arjun been this week? Please tell me anything new or different.", "Arjun"),
        ("Has Arjun had fatigue?", "ക്ഷീണം"),
        ("Let me check that I understood. This week there was fever. Is that right?", "പനി"),
        ("This sounds urgent. Please take Arjun to the nearest hospital right now, or call 108 or 112.", "അടുത്തുള്ള ആശുപത്രി"),
    ]
    for english, expected in prompts:
        localized = asyncio.run(dialogue.localize(english, "ml-IN"))
        assert expected in localized
        assert localized != english
