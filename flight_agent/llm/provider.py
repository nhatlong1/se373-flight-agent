"""Unified language model factory supporting UIT, OpenAI, Gemini, and Gemini Enterprise.

This module provides a unified factory interface driven by environment configuration.

Supported Modes (configured via LLM_API_MODE):
- 'UIT': Special OpenAI Chat Completions endpoint for campus vLLM (tool_choice='none',
  system-prompt tool schemas, parsed <tool_call> tags via UITChatModel).
- 'OpenAI Chat Completions': Standard OpenAI-compatible Chat Completions endpoint
  (tool_choice='auto', native tools payload via ChatOpenAI).
- 'Gemini': Google Gemini AI Studio (ignores SERVICE_ACCOUNT_JSON, PROJECT_ID, LOCATION).
- 'Gemini Enterprise': Google Vertex AI / Gemini Enterprise. Prioritizes
  GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON; falls back to Application Default Credentials (ADC).
  LOCATION is always used. Force api_version='v1' for router compatibility.
"""

from dataclasses import dataclass
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google.oauth2 import service_account
from langchain_core.language_models.chat_models import BaseChatModel

from flight_agent.llm.uit_chat_model import UITChatModel


@dataclass(frozen=True)
class ProviderConfig:
    """Parsed and validated configuration for the active LLM provider."""

    mode: str
    model: str
    base_url: str | None = None
    api_key: str | None = None
    path: str = "/v1/chat/completions"
    location: str = "global"
    service_account_json: str | None = None
    project_id: str | None = None


def resolve_openai_base_url(base_url: str, path: str = "/v1/chat/completions") -> str:
    """Resolve the client base URL for OpenAI-compatible endpoints.

    Args:
        base_url: The root or versioned base URL (e.g. 'http://ai' or 'https://api.openai.com/v1').
        path: The completions endpoint path (defaults to '/v1/chat/completions').

    Returns:
        The normalized base URL prefix expected by the OpenAI client SDK.
    """
    clean_base = (base_url or "").strip().rstrip("/")
    clean_path = ("/" + (path or "").strip().strip("/")).rstrip("/")

    if clean_path.endswith("/chat/completions"):
        prefix = clean_path[: -len("/chat/completions")].rstrip("/")
        if prefix and not clean_base.endswith(prefix):
            return f"{clean_base}{prefix}"
        return clean_base

    return f"{clean_base}{clean_path}"


def load_service_account(
    sa_config: str | None,
) -> tuple[service_account.Credentials | None, str | None]:
    """Load Google OAuth Service Account credentials from a file path or JSON string.

    Args:
        sa_config: File path or raw JSON string of the service account.

    Returns:
        Tuple of (service_account.Credentials, project_id) or (None, None) on failure.
    """
    if not sa_config or not sa_config.strip():
        return None, None

    sa_str = sa_config.strip()
    scopes = ["https://www.googleapis.com/auth/cloud-platform"]

    try:
        candidate_path = Path(sa_str)
        if candidate_path.is_file():
            creds = service_account.Credentials.from_service_account_file(
                str(candidate_path),
                scopes=scopes,
            )
            return creds, creds.project_id

        if sa_str.startswith("{") and sa_str.endswith("}"):
            info = json.loads(sa_str)
            creds = service_account.Credentials.from_service_account_info(
                info,
                scopes=scopes,
            )
            return creds, creds.project_id
    except Exception as exc:  # noqa: BLE001
        print(f"[Warning] Failed to load GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON: {exc}")
        return None, None

    return None, None


def get_provider_config(mode_override: str | None = None) -> ProviderConfig:
    """Read and validate the LLM configuration from environment variables.

    Args:
        mode_override: Optional provider mode override. If omitted, reads LLM_API_MODE.

    Returns:
        Validated ProviderConfig instance.

    Raises:
        ValueError: If required configuration keys are missing or invalid.
    """
    load_dotenv()

    raw_mode = (mode_override or os.getenv("LLM_API_MODE", "UIT")).strip()
    norm_mode = raw_mode.lower()

    model = os.getenv("LLM_API_MODEL")
    if not model:
        raise ValueError("LLM_API_MODEL must be configured in environment.")

    base_url = os.getenv("LLM_API_BASEURL")
    api_key = os.getenv("LLM_API_KEY")
    path = os.getenv("LLM_API_PATH", "/v1/chat/completions")

    if norm_mode == "uit":
        return ProviderConfig(
            mode="UIT",
            model=model,
            base_url=base_url or "https://llm.uit.edu.vn/gemma",
            api_key=api_key,
            path=path,
        )

    if norm_mode in (
        "openai",
        "openai chat completions",
        "openai_chat_completions",
        "oai",
        "openai cc",
    ):
        return ProviderConfig(
            mode="OpenAI Chat Completions",
            model=model,
            base_url=base_url,
            api_key=api_key or "none",
            path=path,
        )

    if norm_mode in ("gemini", "google"):
        return ProviderConfig(
            mode="Gemini",
            model=model,
            base_url=base_url or "https://generativelanguage.googleapis.com",
            api_key=api_key,
        )

    if norm_mode in (
        "gemini enterprise",
        "gemini_enterprise",
        "vertex",
        "vertexai",
        "gemini enterprise agent platform",
        "gemini_enterprise_agent_platform",
        "geap",
    ):
        service_account_json = os.getenv("GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON")
        project_id = os.getenv("GEMINI_ENTERPRISE_PROJECT_ID")

        return ProviderConfig(
            mode="Gemini Enterprise",
            model=model,
            base_url=base_url,
            location=os.getenv("GEMINI_ENTERPRISE_LOCATION", "global").strip(),
            service_account_json=service_account_json,
            project_id=project_id,
        )

    raise ValueError(f"Unsupported LLM_API_MODE: '{raw_mode}'.")


def get_active_provider_info() -> dict[str, str]:
    """Return metadata describing the currently active LLM provider from .env.

    Returns:
        Dictionary containing 'mode', 'model', and 'base_url'.
    """
    config = get_provider_config()
    return {
        "mode": config.mode,
        "model": config.model,
        "base_url": config.base_url or "",
    }


def get_llm(
    model_type: str | None = None,
    temperature: float = 0.0,
    max_tokens: int = 2048,
) -> BaseChatModel:
    """Instantiate a configured ChatModel driven by environment configuration.

    Args:
        model_type: Optional override ('UIT', 'OpenAI Chat Completions', 'Gemini',
            'Gemini Enterprise'). If None, driven by LLM_API_MODE.
        temperature: Sampling temperature for generations.
        max_tokens: Maximum output token budget.

    Returns:
        Configured BaseChatModel instance.
    """
    config = get_provider_config(model_type)

    if config.mode == "UIT":
        if not config.api_key:
            raise ValueError("LLM_API_KEY must be configured for UIT mode.")
        resolved_url = resolve_openai_base_url(config.base_url or "", config.path)
        return UITChatModel(
            base_url=resolved_url,
            api_key=config.api_key,
            model_name=config.model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    if config.mode == "OpenAI Chat Completions":
        from langchain_openai import ChatOpenAI

        if not config.base_url:
            raise ValueError(
                "LLM_API_BASEURL is required for OpenAI Chat Completions mode."
            )

        resolved_url = resolve_openai_base_url(config.base_url, config.path)
        return ChatOpenAI(
            base_url=resolved_url,
            api_key=config.api_key or "none",
            model=config.model,
            temperature=temperature,
            max_tokens=max_tokens,
        )

    if config.mode == "Gemini":
        from langchain_google_genai import ChatGoogleGenerativeAI

        if config.api_key is None:
            raise ValueError("API key is required for mode Gemini (AI Studio)")

        return ChatGoogleGenerativeAI(
            google_api_key=config.api_key,
            model=config.model,
            base_url=config.base_url,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    if config.mode == "Gemini Enterprise":
        from langchain_google_genai import ChatGoogleGenerativeAI

        creds, sa_project_id = load_service_account(config.service_account_json)
        project_id = sa_project_id or config.project_id
        if creds is None and not project_id:
            raise ValueError(
                "Gemini Enterprise requires GEMINI_ENTERPRISE_SERVICE_ACCOUNT_JSON "
                "or GEMINI_ENTERPRISE_PROJECT_ID."
            )

        effective_base_url = None
        if config.base_url and "aiplatform.googleapis.com" not in config.base_url:
            effective_base_url = config.base_url.rstrip("/")

        return ChatGoogleGenerativeAI(
            model=config.model,
            vertexai=True,
            project=project_id,
            location=config.location,
            credentials=creds,
            base_url=effective_base_url,
            api_version="v1",
            temperature=temperature,
            max_output_tokens=max_tokens,
        )

    raise ValueError(f"Unhandled provider mode: '{config.mode}'.")
