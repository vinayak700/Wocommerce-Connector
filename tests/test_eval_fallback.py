"""Unit tests for the eval agent's Groq -> Gemini 3.5 Flash-Lite FallbackModel wiring."""
from __future__ import annotations

import pytest

pydantic_ai = pytest.importorskip("pydantic_ai")
from pydantic_ai.models.fallback import FallbackModel  # noqa: E402

from evals.agent import DEFAULT_FALLBACK_MODEL, DEFAULT_MODEL, build_model  # noqa: E402


def test_build_model_uses_gemini_fallback_when_gemini_key_set(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_dummy")
    monkeypatch.setenv("GEMINI_API_KEY", "AIza_test_dummy")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)

    model = build_model(DEFAULT_MODEL, DEFAULT_FALLBACK_MODEL)
    assert isinstance(model, FallbackModel)
    assert [m.model_name for m in model.models] == [
        "openai/gpt-oss-20b",
        "gemini-3.5-flash-lite",
    ]


def test_build_model_skips_fallback_when_google_keys_missing(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_dummy")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    model = build_model(DEFAULT_MODEL, DEFAULT_FALLBACK_MODEL)
    assert model == DEFAULT_MODEL


def test_build_model_respects_disabled_fallback(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "gsk_test_dummy")
    monkeypatch.setenv("GOOGLE_API_KEY", "AIza_test_dummy")

    model = build_model(DEFAULT_MODEL, fallback_model=None)
    assert model == DEFAULT_MODEL
