"""Tests for the high-return warning in the chat. The AI is faked: no key or credit used."""

from types import SimpleNamespace

import anthropic
import pytest

from ria_planner.webapp import app


def _chat_with_return(monkeypatch, pct):
    """Run one chat turn where the fake model re-runs the plan at `pct` percent."""
    replies = iter([
        SimpleNamespace(stop_reason="tool_use", content=[SimpleNamespace(
            type="tool_use", id="t1", input={"expected_return_pct": pct})]),
        SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(
            type="text", text="Here are the new numbers.")]),
    ])
    sent = []

    def create(**kwargs):
        sent.append(list(kwargs["messages"]))
        return next(replies)

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr("ria_planner.webapp.APP_PASSWORD", None)
    monkeypatch.setattr(anthropic, "Anthropic",
                        lambda: SimpleNamespace(messages=SimpleNamespace(create=create)))
    body = {"inputs": {"annual_income": 100000, "current_savings": 50000},
            "history": [{"role": "user", "content": "what if?"}]}
    html = app.test_client().post("/api/chat", json=body).get_json()["html"]
    return html, sent[-1][-1]["content"][0]["content"]


@pytest.mark.parametrize("pct, warns", [(6, False), (10, False), (10.5, True), (40, True)])
def test_warns_only_above_ten_percent(monkeypatch, pct, warns):
    html, tool_result = _chat_with_return(monkeypatch, pct)
    assert "Here are the new numbers." in html
    assert ("Warning:" in html) is warns
    assert ("Warning:" in tool_result) is warns
