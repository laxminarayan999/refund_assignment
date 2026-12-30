"""Unit tests for the JSON bridge used by the React Ink UI."""

from __future__ import annotations

import json
import subprocess
import sys
import unittest
from datetime import date

import refund_bridge


class ParseFieldTests(unittest.TestCase):
    def test_dates_and_amount_are_canonicalised(self) -> None:
        self.assertEqual(
            refund_bridge.parse_field("purchase_date", "2026-01-01"), "2026-01-01"
        )
        self.assertEqual(
            refund_bridge.parse_field(
                "request_date", "2026-01-08", {"purchase_date": "2026-01-01"}
            ),
            "2026-01-08",
        )
        self.assertEqual(refund_bridge.parse_field("amount", " ₹1,250.50 "), 1250.50)

    def test_yes_no_and_payment_method_follow_cli_parsers(self) -> None:
        self.assertTrue(refund_bridge.parse_field("bill_present", "Y"))
        self.assertFalse(refund_bridge.parse_field("opened", False))
        self.assertEqual(refund_bridge.parse_field("payment_method", "upi"), "UPI")
        self.assertEqual(refund_bridge.parse_field("payment_method", " CASH "), "cash")

    def test_invalid_values_return_cli_error_messages(self) -> None:
        for field, value, context in [
            ("purchase_date", "08-01-2026", None),
            (
                "request_date",
                "2025-12-31",
                {"purchase_date": "2026-01-01"},
            ),
            ("amount", "0", None),
            ("bill_present", "maybe", None),
            ("payment_method", "card", None),
        ]:
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                refund_bridge.parse_field(field, value, context)


class EvaluateRequestTests(unittest.TestCase):
    def _payload(self, **overrides: object) -> dict[str, object]:
        payload: dict[str, object] = {
            "purchase_date": "2026-01-01",
            "request_date": "2026-01-02",
            "amount": 250.0,
            "bill_present": True,
            "opened": False,
            "payment_method": "UPI",
        }
        payload.update(overrides)
        return payload

    def test_day_7_approves_and_day_8_rejects(self) -> None:
        day7 = refund_bridge.evaluate_request(self._payload(request_date="2026-01-08"))
        self.assertEqual(day7["decision"], "Approve")
        day8 = refund_bridge.evaluate_request(self._payload(request_date="2026-01-09"))
        self.assertEqual(day8["decision"], "Reject")
        self.assertIn("rule 1", day8["reason"])

    def test_amount_threshold_is_strictly_above_500(self) -> None:
        at500 = refund_bridge.evaluate_request(self._payload(amount=500))
        self.assertEqual(at500["decision"], "Approve")
        above500 = refund_bridge.evaluate_request(self._payload(amount=500.01))
        self.assertEqual(above500["decision"], "Ask manager")
        self.assertIn("rule 4", above500["reason"])

    def test_eligibility_gates_take_precedence_over_manager_threshold(self) -> None:
        for overrides, rule in [
            ({"bill_present": False}, "rule 2"),
            ({"opened": True}, "rule 3"),
        ]:
            with self.subTest(rule=rule):
                result = refund_bridge.evaluate_request(
                    self._payload(amount=900, **overrides)
                )
                self.assertEqual(result["decision"], "Reject")
                self.assertIn(rule, result["reason"])

    def test_payment_method_is_always_the_original_one(self) -> None:
        for method in ("cash", "UPI"):
            with self.subTest(method=method):
                for amount in (100, 900):
                    result = refund_bridge.evaluate_request(
                        self._payload(amount=amount, payment_method=method)
                    )
                    self.assertEqual(result["payment_method"], method)


class HandleLineTests(unittest.TestCase):
    def test_parse_and_evaluate_actions(self) -> None:
        parsed = refund_bridge.handle_line(
            json.dumps({"action": "parse", "field": "amount", "value": "₹500"})
        )
        self.assertEqual(parsed, {"ok": True, "value": 500.0})
        evaluated = refund_bridge.handle_line(
            json.dumps({"action": "evaluate", "request": {
                "purchase_date": "2026-01-01",
                "request_date": "2026-01-02",
                "amount": 750,
                "bill_present": True,
                "opened": False,
                "payment_method": "cash",
            }})
        )
        self.assertTrue(evaluated["ok"])
        self.assertEqual(evaluated["result"]["decision"], "Ask manager")
        self.assertEqual(evaluated["result"]["payment_method"], "cash")

    def test_malformed_and_unknown_requests_report_errors(self) -> None:
        for line in [
            "not json",
            "[]",
            json.dumps({"action": "nope"}),
            json.dumps({"action": "parse", "field": "unknown", "value": "x"}),
            json.dumps({"action": "evaluate", "request": {}}),
        ]:
            with self.subTest(line=line):
                response = refund_bridge.handle_line(line)
                self.assertFalse(response["ok"])
                self.assertTrue(response["error"])


class SubprocessBridgeTests(unittest.TestCase):
    def test_line_delimited_json_round_trip(self) -> None:
        messages = [
            {"action": "parse", "field": "purchase_date", "value": "2026-01-01"},
            {"action": "parse", "field": "amount", "value": "abc"},
            {
                "action": "evaluate",
                "request": {
                    "purchase_date": "2026-01-01",
                    "request_date": "2026-01-08",
                    "amount": 500,
                    "bill_present": True,
                    "opened": False,
                    "payment_method": "UPI",
                },
            },
        ]
        payload = "".join(json.dumps(message) + "\n" for message in messages)
        completed = subprocess.run(
            [sys.executable, "refund_bridge.py"],
            input=payload,
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        responses = [json.loads(line) for line in completed.stdout.splitlines()]
        self.assertEqual(len(responses), 3)
        self.assertEqual(responses[0], {"ok": True, "value": "2026-01-01"})
        self.assertFalse(responses[1]["ok"])
        self.assertEqual(responses[2]["result"]["decision"], "Approve")


if __name__ == "__main__":
    unittest.main()
