from __future__ import annotations

import asyncio
import logging
import re
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from omnidamus import agent, azure_app, azure_model
from omnidamus.schema import Channel, RoutingDecision

ROOT = Path(__file__).resolve().parents[1]
BODY = {"conversation_id": "c-1", "channel": "whatsapp", "from_address": "+15550001111",
        "body": "Can we move it to 3pm on Friday?"}
SIGNED_IN = {"X-MS-CLIENT-PRINCIPAL-ID": "user-1"}


@pytest.fixture
def azure_env(monkeypatch):
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com/")
    monkeypatch.setenv("AZURE_OPENAI_DEPLOYMENT", "gpt-test")


@pytest.fixture
def client():
    return TestClient(azure_app.app)


def test_the_model_uses_the_v1_endpoint_and_a_fresh_token_each_call(azure_env):
    async def token() -> str:
        return "entra-token"

    model = azure_model.build_azure_model(token_provider=token)
    assert model.client_args["base_url"] == "https://example.openai.azure.com/openai/v1/"
    assert asyncio.run(model.client_args["api_key"]()) == "entra-token"
    assert model.get_config()["model_id"] == "gpt-test"
    assert "temperature" not in model.get_config()["params"]


@pytest.mark.parametrize("missing", ["AZURE_OPENAI_ENDPOINT", "AZURE_OPENAI_DEPLOYMENT"])
def test_missing_settings_are_named(azure_env, monkeypatch, missing):
    monkeypatch.delenv(missing)
    with pytest.raises(RuntimeError, match=missing):
        azure_model.build_azure_model(token_provider=lambda: None)


def test_bedrock_stays_the_default(monkeypatch):
    monkeypatch.delenv("OMNIDAMUS_MODEL_PROVIDER", raising=False)
    monkeypatch.setattr(agent, "build_model", lambda **kwargs: "bedrock")
    monkeypatch.delenv("OMNIDAMUS_BEDROCK_MODEL_ID", raising=False)
    assert agent.get_model() == "bedrock"


def test_azure_is_chosen_only_when_asked(monkeypatch):
    monkeypatch.setenv("OMNIDAMUS_MODEL_PROVIDER", "azure")
    monkeypatch.setattr(azure_model, "build_azure_model", lambda: "azure")
    assert agent.get_model() == "azure"


def test_the_lambda_path_never_loads_the_azure_code():
    code = ("import sys, omnidamus.agent, omnidamus.service; "
            "sys.exit(any(m.startswith('azure') or m == 'omnidamus.azure_model' for m in sys.modules))")
    assert subprocess.run([sys.executable, "-c", code], cwd=ROOT / "src").returncode == 0


def test_health_needs_no_sign_in(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_a_decision_needs_sign_in(client, monkeypatch):
    monkeypatch.setattr(azure_app, "route_message", lambda m: pytest.fail("the model was called"))
    assert client.post("/decide", json=BODY).status_code == 401


def test_a_signed_in_caller_gets_the_decision(client, monkeypatch):
    seen = []

    def route(message):
        seen.append(message)
        return RoutingDecision(summary="Wants 3pm", reply_channel=Channel.WHATSAPP, reply_text="Done.")

    monkeypatch.setattr(azure_app, "route_message", route)
    reply = client.post("/decide", json=BODY, headers=SIGNED_IN)
    assert reply.status_code == 200 and reply.json()["reply_channel"] == "whatsapp"
    assert seen[0].body == BODY["body"]


@pytest.mark.parametrize("change", [{"channel": "fax"}, {"body": ""}, {"body": "x" * 4001}])
def test_bad_requests_never_reach_the_model(client, monkeypatch, change):
    monkeypatch.setattr(azure_app, "route_message", lambda m: pytest.fail("the model was called"))
    assert client.post("/decide", json={**BODY, **change}, headers=SIGNED_IN).status_code == 422


def test_a_failure_tells_neither_caller_nor_log_what_the_customer_wrote(client, monkeypatch, caplog):
    def fail(message):
        raise ValueError(f"bad input: {message.body} from {message.from_address}")

    monkeypatch.setattr(azure_app, "route_message", fail)
    with caplog.at_level(logging.INFO):
        reply = client.post("/decide", json=BODY, headers=SIGNED_IN)
    assert reply.status_code == 502 and reply.json() == {"detail": "model_unavailable"}
    for text in (reply.text, caplog.text):
        assert "3pm" not in text and "5550001111" not in text


def test_the_azure_image_runs_the_versions_the_lambda_runs():
    def pins(name: str) -> dict[str, str]:
        text = (ROOT / name).read_text(encoding="utf-8")
        return dict(re.findall(r"^([A-Za-z0-9_.-]+)==(\S+)", text, flags=re.M))

    shared, azure = pins("requirements.txt"), pins("azure/requirements.txt")
    assert "azure-identity" in azure and "azure-identity" not in shared
    assert {k: azure.get(k) for k in shared} == shared


def test_the_model_account_accepts_only_the_apps_subnet_and_no_keys():
    template = (ROOT / "azure" / "main.bicep").read_text(encoding="utf-8")
    account = template.split("resource openAi ")[1].split("\nresource ")[0]
    assert "defaultAction: 'Deny'" in account and "ipRules: []" in account and "bypass: 'None'" in account
    assert "virtualNetworkRules: [ { id: network::apps.id } ]" in account
    assert "disableLocalAuth: true" in account
    assert "infrastructureSubnetId: network::apps.id" in template
    assert "{ service: 'Microsoft.CognitiveServices' }" in template
