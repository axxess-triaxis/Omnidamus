"""HTTP app for the Azure Container Apps build: one routing decision per request.

It decides and returns; it sends no message and stores nothing. The AWS Lambda
(lambda_handler.py) is still the only deployed path that talks to customers.

Sign-in is checked in front of the app by Container Apps authentication (azure/main.bicep), which
also adds X-MS-CLIENT-PRINCIPAL-ID. The app refuses a decision without that header, so a
deployment with sign-in switched off by mistake answers nobody. Container Apps strips the header
from outside requests only while its authentication is on, so the header is a second check, not the
first.
"""

from __future__ import annotations

import json
import logging

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

from .agent import route_message
from .redact import error_outline
from .schema import Channel, InboundMessage, RoutingDecision

log = logging.getLogger("omnidamus.azure")
logging.getLogger("strands").setLevel(logging.CRITICAL)  # it logs raw model text on a parse error

app = FastAPI(title="Omnidamus on Azure", docs_url=None, redoc_url=None, openapi_url=None)


class DecideRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    channel: Channel
    from_address: str = Field(min_length=3, max_length=320)
    body: str = Field(min_length=1, max_length=4000)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/decide")
def decide(
    request: DecideRequest,
    principal: str | None = Header(default=None, alias="X-MS-CLIENT-PRINCIPAL-ID"),
) -> RoutingDecision:
    if not principal:
        raise HTTPException(status_code=401, detail="sign_in_required")
    try:
        decision = route_message(InboundMessage(**request.model_dump()))
    except Exception as exc:  # noqa: BLE001 -- outlined without customer text
        log.error(json.dumps({"decide": "failed", **error_outline(exc)}))
        decision = None
    if decision is None:
        raise HTTPException(status_code=502, detail="model_unavailable")
    return decision
