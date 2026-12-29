"""Hidden code in an AI answer must never reach the page. The AI is faked."""

from types import SimpleNamespace

import anthropic
import pytest

from ria_planner import webapp

ATTACK = """Fees are **$6,180**.

<script>alert('block')</script>

Inline <img src=x onerror="alert('img')"> and <svg onload="alert('svg')"></svg>

[click me](javascript:alert('link')) ![pixel](https://evil.example/?data=secret)

<iframe src="https://evil.example"></iframe>

<a href="https://ok.example" onclick="alert('click')">link</a>

| Fee | Amount |
|:---|---:|
| Advisory | $4,120 |
"""
FORBIDDEN = ["<script", "<img", "<svg", "<iframe", "onerror=", "onload=", "onclick=", "javascript:", "evil.example"]
FORM = {"data": {"annual_income": "100000", "current_savings": "50000"}}
ROUTES = {
    "/api/plan": FORM,
    "/api/meeting": FORM,
    "/api/portfolio/analyze": {"json": {"holdings": [{"name": "Fund", "value": 100, "asset_class": "equity"}]}},
    "/api/chat": {"json": {"inputs": {}, "history": [{"role": "user", "content": "hi"}]}},
    "/api/docqa": {"json": {"question": "Fees?", "text": "a document"}},
}


@pytest.mark.parametrize("route", ROUTES)
def test_ai_answers_are_cleaned_on_every_route(monkeypatch, route):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(webapp, "APP_PASSWORD", None)
    for name in ("draft_plan", "prep_meeting", "portfolio_commentary", "answer_question"):
        monkeypatch.setattr(webapp, name, lambda *a, **k: ATTACK)
    reply = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=ATTACK)])
    monkeypatch.setattr(anthropic, "Anthropic", lambda: SimpleNamespace(
        messages=SimpleNamespace(create=lambda **k: reply)))

    data = webapp.app.test_client().post(route, **ROUTES[route]).get_json()
    assert "error" not in data
    for field in ("html", "report_html"):
        if field not in data:
            continue
        found = [bad for bad in FORBIDDEN if bad in data[field].lower()]
        assert not found, f"{field} still contains {found}"
        # Normal formatting must survive the cleaning.
        assert "<strong>$6,180</strong>" in data[field]
        assert '<td style="text-align:right">$4,120</td>' in data[field]
        assert 'href="https://ok.example"' in data[field]
