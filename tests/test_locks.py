"""The Lambda image installs requirements.txt (Dockerfile); CI tests against requirements-dev.txt.
Every runtime pin, with its hashes, must be the same in both, so the image runs what CI tested."""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _pins(name: str) -> dict[str, str]:
    """Requirement line (name==version or name @ url) -> its sorted hashes."""
    text = (ROOT / name).read_text(encoding="utf-8")
    pins: dict[str, str] = {}
    for block in re.split(r"\n(?=\S)", text):
        head = block.split("\\")[0].strip()
        if not head or head.startswith("#"):
            continue
        pins[head] = " ".join(sorted(re.findall(r"--hash=sha256:([0-9a-f]{64})", block)))
    return pins


def test_every_runtime_pin_matches_the_dev_lock():
    runtime, dev = _pins("requirements.txt"), _pins("requirements-dev.txt")
    assert len(runtime) > 20, "requirements.txt has too few pins"
    assert all(runtime.values()), "every runtime pin carries hashes"
    mismatched = sorted(req for req in runtime if dev.get(req) != runtime[req])
    assert not mismatched, f"pinned differently from requirements-dev.txt: {mismatched}"


def test_the_image_installs_the_lock_and_builds_nothing():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    assert "--require-hashes --only-binary :all:" in dockerfile
    assert "requirements.txt" in dockerfile
    assert 'pip install --no-cache-dir "${LAMBDA_TASK_ROOT}"' not in dockerfile
