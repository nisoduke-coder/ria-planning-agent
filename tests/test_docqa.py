"""Tests that the document is kept separate from the question. The AI is faked."""

import re
from types import SimpleNamespace

import anthropic

from ria_planner.docqa import answer_question


def _sent_blocks(monkeypatch, **kwargs):
    sent = {}

    def create(**request):
        sent.update(request)
        return SimpleNamespace(content=[SimpleNamespace(type="text", text="ok")])

    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setattr(anthropic, "Anthropic",
                        lambda: SimpleNamespace(messages=SimpleNamespace(create=create)))
    assert answer_question("What are the fees?", **kwargs) == "ok"
    return sent["messages"][0]["content"]


def test_question_sits_outside_the_document_markers(monkeypatch):
    blocks = _sent_blocks(monkeypatch, doc_text="Fees: $10", pdf_b64="cGRm")
    start, pdf, text, end, question = blocks
    code = re.fullmatch(r"\[START CLIENT DOCUMENT (\w+)\]", start["text"]).group(1)
    assert pdf["type"] == "document"
    assert text["text"] == "Fees: $10"
    assert end["text"] == f"[END CLIENT DOCUMENT {code}]"
    assert question["text"] == "ADVISOR'S QUESTION: What are the fees?"


def test_marker_code_changes_every_request(monkeypatch):
    first = _sent_blocks(monkeypatch, doc_text="x")[0]["text"]
    second = _sent_blocks(monkeypatch, doc_text="x")[0]["text"]
    assert first != second
