"""Line-delimited JSON bridge between the React Ink UI and the Python core.

The Ink UI (``refund_ui.js``) sends one JSON object per line on stdin and reads
one JSON object per line on stdout. All SOP rules stay in ``refunds.py`` and all
input parsing stays in ``refund.py``; this module is only a transport adapter.
"""

from __future__ import annotations

import json
import sys
from datetime import date
from typing import Any

import refund
from refunds import RefundRequest, evaluate_refund


def _as_text(value: Any) -> str:
    """Turn a JSON value into text suitable for the CLI parsers."""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if value is None:
        return ""
    return str(value)


def parse_field(field: str, raw_value: Any, context: dict[str, Any] | None = None) -> Any:
    """Validate one SOP question using the parsers in ``refund.py``.

    Returns a JSON-serialisable canonical value or raises ``ValueError`` with
    the friendly message defined in ``refund.py``.
    """
    text = _as_text(raw_value)
    context = context or {}

    if field == "purchase_date":
        return refund.parse_date(text).isoformat()
    if field == "request_date":
        if "purchase_date" not in context:
            raise ValueError("Purchase date is required before the request date.")
        purchase_date = date.fromisoformat(_as_text(context["purchase_date"]))
        return refund.parse_request_date(text, purchase_date).isoformat()
    if field == "amount":
        return refund.parse_amount(text)
    if field in {"bill_present", "opened"}:
        return refund.parse_yes_no(text)
    if field == "payment_method":
        return refund.parse_payment_method(text)
    raise ValueError(f"Unknown refund field: {field!r}")


def evaluate_request(payload: dict[str, Any]) -> dict[str, str]:
    """Call ``refunds.evaluate_refund`` and return a JSON-serialisable result."""
    request = RefundRequest(
        purchase_date=date.fromisoformat(_as_text(payload["purchase_date"])),
        request_date=date.fromisoformat(_as_text(payload["request_date"])),
        amount=float(payload["amount"]),
        bill_present=bool(payload["bill_present"]),
        opened=bool(payload["opened"]),
        payment_method=str(payload["payment_method"]),
    )
    result = evaluate_refund(request)
    return {
        "decision": result.decision.value,
        "reason": result.reason,
        "payment_method": result.payment_method,
    }


def handle_line(line: str) -> dict[str, Any]:
    """Handle a single JSON request line and return a JSON response object."""
    try:
        message = json.loads(line)
    except json.JSONDecodeError as exc:
        return {"ok": False, "error": f"Invalid JSON: {exc.msg}"}
    if not isinstance(message, dict):
        return {"ok": False, "error": "Expected a JSON object."}

    action = message.get("action")
    try:
        if action == "parse":
            value = parse_field(
                str(message.get("field", "")),
                message.get("value"),
                message.get("context"),
            )
            return {"ok": True, "value": value}
        if action == "evaluate":
            payload = message.get("request")
            if not isinstance(payload, dict):
                return {"ok": False, "error": "Missing request object."}
            return {"ok": True, "result": evaluate_request(payload)}
        return {"ok": False, "error": f"Unknown action: {action!r}"}
    except (ValueError, KeyError, TypeError) as exc:
        return {"ok": False, "error": str(exc)}


def _configure_console() -> None:
    """Allow rupee symbols in SOP messages on non-UTF-8 consoles."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    """Serve JSON requests until stdin closes."""
    _configure_console()
    for line in sys.stdin:
        try:
            response = handle_line(line)
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()
        except BrokenPipeError:
            break


if __name__ == "__main__":
    main()
