"""Omnidamus's model on Azure OpenAI, signed in with Microsoft Entra ID (no API key).

Used only by the Azure Container Apps build (azure/). The AWS Lambda never imports this module and
does not install azure-identity, which is in azure/requirements.txt only.
"""

from __future__ import annotations

import asyncio
import os

from strands.models.openai import OpenAIModel

# Scope and base URL form: learn.microsoft.com/azure/foundry/openai/api-version-lifecycle (v1 API).
TOKEN_SCOPE = "https://ai.azure.com/.default"
DEFAULT_MAX_COMPLETION_TOKENS = 4000


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"{name} is unset")
    return value


def base_url(endpoint: str) -> str:
    return endpoint.rstrip("/") + "/openai/v1/"


def _token_provider():
    """An async callable for AsyncOpenAI's api_key, which refreshes the token when needed.

    The sync credential runs in a thread on purpose: Strands may use a new event loop per call,
    and an async credential's HTTP session would be tied to the first one."""
    from azure.identity import DefaultAzureCredential, get_bearer_token_provider

    provider = get_bearer_token_provider(DefaultAzureCredential(), TOKEN_SCOPE)

    async def token() -> str:
        return await asyncio.to_thread(provider)

    return token


def build_azure_model(token_provider=None) -> OpenAIModel:
    """AZURE_OPENAI_ENDPOINT and AZURE_OPENAI_DEPLOYMENT (the deployment's name) are required.

    No temperature: the GPT-5 models take only the default."""
    return OpenAIModel(
        client_args={
            "base_url": base_url(_required("AZURE_OPENAI_ENDPOINT")),
            "api_key": token_provider or _token_provider(),
        },
        model_id=_required("AZURE_OPENAI_DEPLOYMENT"),
        params={"max_completion_tokens": int(
            os.environ.get("AZURE_OPENAI_MAX_COMPLETION_TOKENS", DEFAULT_MAX_COMPLETION_TOKENS))},
    )
