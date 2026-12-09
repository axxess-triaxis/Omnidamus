"""Omnidamus's stage, from the suite's one switch (plan step 17).

The stage comes from AXXESS_SUITE_STAGE (axxess_suite.stage). template.yaml sets it to
``staging`` or ``production`` from the stack's Stage parameter. The old switch,
OMNIDAMUS_OUTBOUND_MODE=capture, still turns capture on for one release, so a stack deployed
from an older template keeps capturing.

Only an explicit staging stage changes behaviour. A function with no stage set is treated as it
was before: it sends for real and is not checked. A production stack deployed from an older
template has no stage, and it must keep working.
"""

from __future__ import annotations

import os

from axxess_suite.registry import require_not_production
from axxess_suite.stage import current_stage

LEGACY_CAPTURE_ENV = "OMNIDAMUS_OUTBOUND_MODE"
BUS_ENV = "STILL_EVENT_BUS_ARN"


def is_staging() -> bool:
    return current_stage() == "staging"


def capture_outbound() -> bool:
    """Record outbound messages instead of sending them: on staging, or with the old switch."""
    return is_staging() or os.environ.get(LEGACY_CAPTURE_ENV) == "capture"


def check_staging_config() -> None:
    """At cold start: a staging function refuses the production STILL bus."""
    if is_staging():
        require_not_production("staging", **{BUS_ENV: os.environ.get(BUS_ENV)})
