"""Base classes and types for perps-bot-healthcheck checks."""
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Literal, Protocol

Severity = Literal["high", "medium", "low"]


@dataclass
class Finding:
    """A single finding from a check run on one file."""

    check_id: str
    severity: Severity
    file: Path
    line: int
    message: str
    fix_url: str


class Check(Protocol):
    """Contract every check implements."""

    id: str
    severity: Severity
    description: str
    fix_url: str

    def run(self, file: Path, source: str) -> Iterable[Finding]:
        ...
