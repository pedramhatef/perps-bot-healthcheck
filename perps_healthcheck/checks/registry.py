"""Central registry of all available checks."""
from perps_healthcheck.checks.base import Check
from perps_healthcheck.checks.sticky_safety_block import StickySafetyBlock
from perps_healthcheck.checks.blind_resubmit_on_timeout import (
    BlindResubmitOnTimeout,
)

ALL_CHECKS: list[Check] = [
    StickySafetyBlock(),
    BlindResubmitOnTimeout(),
]
