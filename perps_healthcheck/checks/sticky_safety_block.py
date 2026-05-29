"""sticky-safety-block: a blocking flag is set True but never cleared.

Pattern seen in production: a bot sets an in-memory guard like
`self.in_flight = True` (or `BTC_LOCK = True`, `trading_halted = True`)
to prevent concurrent entries, but no code path ever sets it back to
False after the work completes. A single incomplete trade lifecycle then
wedges the bot permanently ("script already in flight").

Heuristic: for each guard-like target assigned the literal True, flag it
unless the same target is reset to a falsey value (False / 0 / None) in a
location that is NOT merely a constructor/initialization default. An
`__init__`-only default does not count as a release: the flag is still
never cleared on the operational path.
"""
import ast
import re
from pathlib import Path
from typing import Iterable

from perps_healthcheck.checks.base import Finding, Severity

_GUARD_RE = re.compile(
    r"(lock|in_?flight|inflight|halt|blocked?|guard|busy|pending|"
    r"frozen|paused|active_trade|trade_open|position_open)",
    re.IGNORECASE,
)


def _target_name(node: ast.AST) -> str | None:
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return None


def _is_falsey(value: ast.AST) -> bool:
    return isinstance(value, ast.Constant) and value.value in (False, 0, None)


def _is_true(value: ast.AST) -> bool:
    return isinstance(value, ast.Constant) and value.value is True


def _enclosing_func_names(tree: ast.AST) -> dict[int, str]:
    """Map each statement's lineno to the name of its enclosing function."""
    line_to_func: dict[int, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for child in ast.walk(node):
                if hasattr(child, "lineno"):
                    # outermost-wins is fine; nested funcs are rare for guards
                    line_to_func.setdefault(child.lineno, node.name)
    return line_to_func


class StickySafetyBlock:
    id = "sticky-safety-block"
    severity: Severity = "medium"
    description = (
        "A blocking/guard flag is set True but is never cleared to a "
        "falsey value outside of initialization, risking a permanent wedge."
    )
    fix_url = "https://pedramhatef.dev/case-studies/trusting-the-indexer/"

    def run(self, file: Path, source: str) -> Iterable[Finding]:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return

        line_to_func = _enclosing_func_names(tree)
        set_true: dict[str, int] = {}
        # a "real" clear is a falsey assignment NOT in __init__
        real_clear: set[str] = set()

        def consider(name, value, lineno):
            if name is None or not _GUARD_RE.search(name):
                return
            if _is_true(value):
                set_true.setdefault(name, lineno)
            elif _is_falsey(value):
                func = line_to_func.get(lineno, "")
                if func != "__init__":
                    real_clear.add(name)

        for node in ast.walk(tree):
            if isinstance(node, ast.Assign):
                for tgt in node.targets:
                    consider(_target_name(tgt), node.value, node.lineno)
            elif isinstance(node, ast.AnnAssign) and node.value is not None:
                consider(_target_name(node.target), node.value, node.lineno)

        for name, line in sorted(set_true.items(), key=lambda kv: kv[1]):
            if name not in real_clear:
                yield Finding(
                    check_id=self.id,
                    severity=self.severity,
                    file=file,
                    line=line,
                    message=(
                        f"Guard flag '{name}' is set True but never reset to "
                        f"False/None outside of init — an incomplete trade "
                        f"lifecycle can wedge the bot permanently."
                    ),
                    fix_url=self.fix_url,
                )
