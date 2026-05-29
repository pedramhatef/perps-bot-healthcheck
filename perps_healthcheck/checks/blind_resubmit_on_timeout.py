"""blind-resubmit-on-timeout: order placement re-submitted after a timeout
without first confirming the original order's state.

Pattern seen in production: a place_order call times out (TimeoutError,
exception, or a falsey/None response), and the handler immediately calls
place_order again — without querying the exchange/indexer to check whether
the first order actually landed. Result: duplicate fills, doubled size.

Heuristic: find except/timeout handler blocks (or `if not resp:` style
branches) whose body contains another order-placement call, with no
state-confirming read (get_order / fetch_order / query / status / poll)
between the failure and the resubmit.
"""
import ast
import re
from pathlib import Path
from typing import Iterable

from perps_healthcheck.checks.base import Finding, Severity

_PLACE_RE = re.compile(
    r"(place_?order|submit_?order|create_?order|send_?order|"
    r"open_?position|place_?market|place_?limit)",
    re.IGNORECASE,
)
_CONFIRM_RE = re.compile(
    r"(get_?order|fetch_?order|query_?order|order_?status|"
    r"poll|check_?fill|get_?fills|fetch_?position|reconcile)",
    re.IGNORECASE,
)
_TIMEOUT_RE = re.compile(r"(timeout|timed?_?out)", re.IGNORECASE)


def _calls_in(node: ast.AST) -> list[str]:
    names: list[str] = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Attribute):
                names.append(f.attr)
            elif isinstance(f, ast.Name):
                names.append(f.id)
    return names


def _handler_resubmits(body: list[ast.stmt]) -> bool:
    calls = []
    for stmt in body:
        calls.extend(_calls_in(stmt))
    has_resubmit = any(_PLACE_RE.search(c) for c in calls)
    has_confirm = any(_CONFIRM_RE.search(c) for c in calls)
    return has_resubmit and not has_confirm


class BlindResubmitOnTimeout:
    id = "blind-resubmit-on-timeout"
    severity: Severity = "high"
    description = (
        "An order is re-submitted inside a timeout/error handler without "
        "first confirming whether the original order landed — risking "
        "duplicate fills."
    )
    fix_url = "https://pedramhatef.dev/case-studies/trusting-the-indexer/"

    def run(self, file: Path, source: str) -> Iterable[Finding]:
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return

        for node in ast.walk(tree):
            # except TimeoutError: ... place_order() ...
            if isinstance(node, ast.ExceptHandler):
                exc_txt = ""
                if node.type is not None:
                    exc_txt = ast.dump(node.type)
                is_timeoutish = bool(_TIMEOUT_RE.search(exc_txt)) or "Exception" in exc_txt
                if is_timeoutish and _handler_resubmits(node.body):
                    yield Finding(
                        check_id=self.id,
                        severity=self.severity,
                        file=file,
                        line=node.lineno,
                        message=(
                            "Order placement re-submitted inside an "
                            "exception/timeout handler with no order-state "
                            "confirmation first — possible duplicate fill."
                        ),
                        fix_url=self.fix_url,
                    )
            # if not resp / if resp is None: ... place_order() ...
            elif isinstance(node, ast.If):
                test_txt = ast.dump(node.test)
                looks_like_failure = (
                    "UnaryOp" in test_txt and "Not" in test_txt
                ) or "Is" in test_txt and "Constant" in test_txt
                if looks_like_failure and _handler_resubmits(node.body):
                    yield Finding(
                        check_id=self.id,
                        severity=self.severity,
                        file=file,
                        line=node.lineno,
                        message=(
                            "Order re-submitted in a failure branch without "
                            "confirming the prior order's state — possible "
                            "duplicate fill."
                        ),
                        fix_url=self.fix_url,
                    )
