from pathlib import Path

from perps_healthcheck.checks.sticky_safety_block import StickySafetyBlock
from perps_healthcheck.checks.blind_resubmit_on_timeout import (
    BlindResubmitOnTimeout,
)

FIX = Path(__file__).parent / "fixtures"


def _run(check, name):
    p = FIX / name
    return list(check.run(p, p.read_text()))


def test_sticky_flags_unbalanced_guard():
    findings = _run(StickySafetyBlock(), "sticky_bad.py")
    assert len(findings) == 1
    assert findings[0].check_id == "sticky-safety-block"
    assert "in_flight" in findings[0].message
    assert findings[0].severity == "medium"


def test_sticky_clean_when_guard_reset():
    findings = _run(StickySafetyBlock(), "sticky_good.py")
    assert findings == []


def test_resubmit_flags_blind_retry():
    findings = _run(BlindResubmitOnTimeout(), "resubmit_bad.py")
    assert len(findings) == 1
    assert findings[0].check_id == "blind-resubmit-on-timeout"
    assert findings[0].severity == "high"


def test_resubmit_clean_when_confirmed():
    findings = _run(BlindResubmitOnTimeout(), "resubmit_good.py")
    assert findings == []
