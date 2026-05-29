"""Command-line interface for perps-bot-healthcheck."""
import json
import sys
from pathlib import Path
from typing import Iterable

import click

from perps_healthcheck import __version__
from perps_healthcheck.checks.base import Finding
from perps_healthcheck.checks.registry import ALL_CHECKS

_SEV_ORDER = {"high": 0, "medium": 1, "low": 2}
_SEV_LABEL = {"high": "HIGH", "medium": "MED ", "low": "LOW "}


def _iter_py_files(path: Path) -> Iterable[Path]:
    if path.is_file():
        if path.suffix == ".py":
            yield path
        return
    for p in sorted(path.rglob("*.py")):
        if "__pycache__" in p.parts:
            continue
        yield p


def _scan(path: Path) -> list[Finding]:
    findings: list[Finding] = []
    for f in _iter_py_files(path):
        try:
            source = f.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for check in ALL_CHECKS:
            findings.extend(check.run(f, source))
    findings.sort(key=lambda x: (_SEV_ORDER.get(x.severity, 9), str(x.file), x.line))
    return findings


def _render_text(findings: list[Finding], root: Path) -> str:
    if not findings:
        return "No issues found. (That is rare. Re-check your scan path.)"
    lines = []
    for fnd in findings:
        try:
            rel = fnd.file.relative_to(root)
        except ValueError:
            rel = fnd.file
        lines.append(
            f"[{_SEV_LABEL[fnd.severity]}] {rel}:{fnd.line}  {fnd.check_id}"
        )
        lines.append(f"        {fnd.message}")
        lines.append(f"        -> {fnd.fix_url}")
    high = sum(1 for f in findings if f.severity == "high")
    med = sum(1 for f in findings if f.severity == "medium")
    low = sum(1 for f in findings if f.severity == "low")
    lines.append("")
    lines.append(f"{len(findings)} finding(s): {high} high, {med} medium, {low} low")
    return "\n".join(lines)


def _render_json(findings: list[Finding]) -> str:
    return json.dumps(
        [
            {
                "check_id": f.check_id,
                "severity": f.severity,
                "file": str(f.file),
                "line": f.line,
                "message": f.message,
                "fix_url": f.fix_url,
            }
            for f in findings
        ],
        indent=2,
    )


@click.command()
@click.version_option(version=__version__, prog_name="perps-healthcheck")
@click.argument(
    "path",
    type=click.Path(exists=True, file_okay=True, dir_okay=True, path_type=Path),
)
@click.option(
    "-o", "--output",
    type=click.Path(dir_okay=False, writable=True, path_type=Path),
    default=None,
    help="Write report to this file instead of stdout.",
)
@click.option(
    "--json", "as_json", is_flag=True,
    help="Emit findings as JSON instead of the text report.",
)
def main(path: Path, output: Path | None, as_json: bool) -> None:
    """Scan a perp-futures trading bot for known bug classes.

    PATH is a file or directory to scan. Exit code is non-zero if any
    high-severity finding is present.
    """
    root = path if path.is_dir() else path.parent
    findings = _scan(path)
    report = _render_json(findings) if as_json else _render_text(findings, root)

    if not as_json:
        header = f"perps-healthcheck v{__version__}  scan: {path.resolve()}\n"
        report = header + report

    if output is not None:
        output.write_text(report + "\n", encoding="utf-8")
        click.echo(f"Wrote report to {output}")
    else:
        click.echo(report)

    if any(f.severity == "high" for f in findings):
        sys.exit(1)


if __name__ == "__main__":
    main()
