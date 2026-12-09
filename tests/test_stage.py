"""Plan step 17: Omnidamus takes its stage from the suite's switch, AXXESS_SUITE_STAGE, and its
model from the suite kit. Only an explicit staging stage changes anything, so a production
stack deployed from an older template (no stage) keeps sending and keeps its bus."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
import yaml
from axxess_suite.registry import ProductionIdentifierError

from omnidamus import agent, stage
from omnidamus.channels import capture, sms_rcs

PROD_BUS = "arn:aws:events:ap-southeast-2:227214487086:event-bus/still"
STAGING_BUS = "arn:aws:events:ap-southeast-2:227214487086:event-bus/still-staging"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in ("OMNIDAMUS_OUTBOUND_MODE", "STILL_EVENT_BUS_ARN", "BEDROCK_REGION",
                 "BEDROCK_MODEL_ID", "OMNIDAMUS_BEDROCK_MODEL_ID", "AWS_PROFILE"):
        monkeypatch.delenv(name, raising=False)


def test_no_stage_sends_for_real(monkeypatch):
    assert not stage.is_staging()
    assert not capture.enabled()


def test_the_suite_stage_turns_capture_on(monkeypatch):
    monkeypatch.setenv("AXXESS_SUITE_STAGE", "staging")
    assert capture.enabled()
    with patch("boto3.client") as mock_client:
        assert sms_rcs.send_text_message("+15550001111", "hello").startswith("captured-")
    mock_client.assert_not_called()


def test_production_does_not_capture(monkeypatch):
    monkeypatch.setenv("AXXESS_SUITE_STAGE", "production")
    assert not capture.enabled()


def test_the_old_switch_still_captures(monkeypatch):
    monkeypatch.setenv("OMNIDAMUS_OUTBOUND_MODE", "capture")
    assert capture.enabled()


def test_staging_refuses_the_production_bus(monkeypatch):
    monkeypatch.setenv("AXXESS_SUITE_STAGE", "staging")
    monkeypatch.setenv("STILL_EVENT_BUS_ARN", PROD_BUS)
    with pytest.raises(ProductionIdentifierError, match="STILL_EVENT_BUS_ARN"):
        stage.check_staging_config()
    monkeypatch.setenv("STILL_EVENT_BUS_ARN", STAGING_BUS)
    stage.check_staging_config()


def test_a_function_with_no_stage_is_not_stopped(monkeypatch):
    monkeypatch.setenv("STILL_EVENT_BUS_ARN", PROD_BUS)
    stage.check_staging_config()


def _function_env() -> dict:
    class Loader(yaml.SafeLoader):
        pass

    def tag(loader, suffix, node):
        if isinstance(node, yaml.ScalarNode):
            value = loader.construct_scalar(node)
        elif isinstance(node, yaml.SequenceNode):
            value = loader.construct_sequence(node, deep=True)
        else:
            value = loader.construct_mapping(node, deep=True)
        return {"Ref" if suffix == "Ref" else f"Fn::{suffix}": value}

    Loader.add_multi_constructor("!", tag)
    template = yaml.load((Path(__file__).resolve().parents[1] / "template.yaml").read_text(encoding="utf-8"),
                         Loader=Loader)
    return template["Resources"]["OmnidamusFunction"]["Properties"]["Environment"]["Variables"]


def test_the_template_sets_the_stage_from_the_stage_parameter():
    env = _function_env()
    assert env["AXXESS_SUITE_STAGE"] == {"Fn::If": ["IsProd", "production", "staging"]}
    assert env["OMNIDAMUS_OUTBOUND_MODE"] == {"Fn::If": ["IsProd", {"Ref": "AWS::NoValue"}, "capture"]}


@pytest.fixture
def offline_aws(aws_env, monkeypatch, tmp_path):
    """Fake keys and an empty AWS config: building the model never reads real credentials."""
    monkeypatch.setenv("AWS_CONFIG_FILE", str(tmp_path / "config"))
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", str(tmp_path / "credentials"))


def test_the_model_is_bedrock_as_before(offline_aws):
    model = agent.get_model()
    config = model.get_config()
    assert config["model_id"] == "global.anthropic.claude-sonnet-4-6"
    assert config["temperature"] == 0.2
    assert model.client.meta.region_name == "us-east-1"


def test_the_model_settings_are_read_as_before(offline_aws, monkeypatch):
    monkeypatch.setenv("BEDROCK_REGION", "ap-southeast-2")
    monkeypatch.setenv("OMNIDAMUS_BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")
    model = agent.get_model()
    assert model.get_config()["model_id"] == "us.amazon.nova-lite-v1:0"
    assert model.client.meta.region_name == "ap-southeast-2"


def test_the_omnidamus_model_id_still_wins_over_the_suite_name(offline_aws, monkeypatch):
    monkeypatch.setenv("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")
    assert agent.get_model().get_config()["model_id"] == "us.amazon.nova-lite-v1:0"
    monkeypatch.setenv("OMNIDAMUS_BEDROCK_MODEL_ID", "apac.amazon.nova-pro-v1:0")
    assert agent.get_model().get_config()["model_id"] == "apac.amazon.nova-pro-v1:0"
