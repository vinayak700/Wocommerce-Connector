"""Lightweight Pydantic AI agent wired to the WooCommerce MCP server."""
from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

import dotenv
import logfire
from fastmcp.client.transports import StdioTransport
from pydantic_ai import Agent
from pydantic_ai.mcp import MCPToolset
from pydantic_ai.models import Model, infer_model
from pydantic_ai.models.fallback import FallbackModel

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parent.parent

DEFAULT_MODEL = "groq:openai/gpt-oss-20b"
DEFAULT_FALLBACK_MODEL = "google:gemini-3.5-flash-lite"

MERCHANT_OPS_SYSTEM_PROMPT = """You are a helpful WooCommerce store assistant.
Use the connected MCP tools to answer the merchant's questions accurately.
Only state facts directly observed in tool outputs; never invent records or outcomes."""


def _has_provider_credentials(model_name: str) -> bool:
    """Return True if credentials required for a model provider string are present."""
    if model_name.startswith(("google:", "google-gla:")):
        return bool(os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY"))
    if model_name.startswith("groq:"):
        return bool(os.getenv("GROQ_API_KEY"))
    return True


def build_model(
    model: str = DEFAULT_MODEL,
    fallback_model: str | None = DEFAULT_FALLBACK_MODEL,
) -> Model | str:
    """Build a primary model wrapped with a FallbackModel when fallback credentials exist.

    Defaults to Groq (`openai/gpt-oss-20b`) with Google Gemini 3.5 Flash-Lite
    (`google:gemini-3.5-flash-lite`) as a fast, low-cost fallback on `ModelAPIError`
    (e.g., HTTP 429 rate limits or transient 5xx failures).
    """
    if not fallback_model or fallback_model == model:
        return model
    if not _has_provider_credentials(fallback_model):
        logger.warning(
            "Fallback model %s skipped: set GOOGLE_API_KEY or GEMINI_API_KEY to enable fallback.",
            fallback_model,
        )
        return model
    primary = infer_model(model)
    secondary = infer_model(fallback_model)
    return FallbackModel(primary, secondary)


def configure_local_observability() -> None:
    """Configure local OpenTelemetry spans without requiring a Logfire cloud token."""
    os.environ.setdefault("PYDANTIC_AI_NO_BANNER", "1")
    logfire.configure(send_to_logfire=False, console=False)
    logfire.instrument_pydantic_ai()


def build_mcp_toolset(mode: str = "mock") -> MCPToolset:
    """Create an MCPToolset connecting to the WooCommerce MCP server over stdio.

    Args:
        mode: 'mock' launches `evals.mcp_mock_server` (no external store/Redis needed);
              'live' launches `src.mcp.server` using `.env` store credentials.
    """
    dotenv.load_dotenv(REPO_ROOT / ".env")
    module = "evals.mcp_mock_server" if mode == "mock" else "src.mcp.server"
    env = dict(os.environ)
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", module],
        cwd=str(REPO_ROOT),
        env=env,
        keep_alive=True,
    )
    return MCPToolset(transport)


def create_merchant_agent(
    model: str = DEFAULT_MODEL,
    mode: str = "mock",
    toolset: MCPToolset | None = None,
    fallback_model: str | None = DEFAULT_FALLBACK_MODEL,
) -> Agent[None, str]:
    """Instantiate a Pydantic AI agent wired to the WooCommerce MCP toolset."""
    dotenv.load_dotenv(REPO_ROOT / ".env")
    effective_fallback = os.getenv("EVAL_FALLBACK_MODEL", fallback_model) if fallback_model is not None else None
    active_model = build_model(model=model, fallback_model=effective_fallback or None)
    active_toolset = toolset or build_mcp_toolset(mode=mode)
    return Agent(
        model=active_model,
        name="woocommerce-merchant-ops",
        system_prompt=MERCHANT_OPS_SYSTEM_PROMPT,
        toolsets=[active_toolset],
    )
