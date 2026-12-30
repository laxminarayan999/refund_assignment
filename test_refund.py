"""Unit tests for the interactive refund CLI in refund.py."""

from __future__ import annotations

import unittest
from datetime import date
from unittest.mock import patch

import refund
from refunds import Decision, RefundResult


class ParserTests(unittest.TestCase):
    def test_parse_date_accepts_iso_and_rejects_bad_values(self) -> None:
        self.assertEqual(refund.parse_date("2026-01-08"), date(2026, 1, 8))
        for text in ("08-01-2026", "not a date", ""):
            with self.subTest(text=text), self.assertRaises(ValueError):
                refund.parse_date(text)

    def test_parse_request_date_rejects_dates_before_purchase(self) -> None:
        purchase = date(2026, 1, 1)
        self.assertEqual(refund.parse_request_date("2026-01-08", purchase), date(2026, 1, 8))
        with self.assertRaises(ValueError):
            refund.parse_request_date("2025-12-31", purchase)

    def test_parse_amount_accepts_rupee_formatting_and_rejects_non_positive(self) -> None:
        self.assertEqual(refund.parse_amount("500"), 500.0)
        self.assertEqual(refund.parse_amount(" ₹1,250.50 "), 1250.50)
        self.assertEqual(refund.parse_amount("Rs.75"), 75.0)
        for text in ("0", "-10", "abc", ""):
            with self.subTest(text=text), self.assertRaises(ValueError):
                refund.parse_amount(text)

    def test_parse_yes_no_is_case_insensitive(self) -> None:
        self.assertTrue(refund.parse_yes_no("Y"))
        self.assertTrue(refund.parse_yes_no(" yes "))
        self.assertFalse(refund.parse_yes_no("No"))
        self.assertFalse(refund.parse_yes_no("n"))
        with self.assertRaises(ValueError):
            refund.parse_yes_no("maybe")

    def test_parse_payment_method_normalises_and_validates(self) -> None:
        self.assertEqual(refund.parse_payment_method("cash"), "cash")
        self.assertEqual(refund.parse_payment_method(" CASH "), "cash")
        self.assertEqual(refund.parse_payment_method("upi"), "UPI")
        self.assertEqual(refund.parse_payment_method("UPI"), "UPI")
        with self.assertRaises(ValueError):
            refund.parse_payment_method("card")


class PromptTests(unittest.TestCase):
    def test_prompt_until_valid_reprompts_on_invalid_input(self) -> None:
        answers = iter(["maybe", "ok", "yes"])
        with patch("builtins.input", side_effect=lambda _prompt: next(answers)), patch(
            "builtins.print"
        ) as mock_print:
            result = refund.prompt_until_valid("Continue? ", refund.parse_yes_no)
        self.assertTrue(result)
        self.assertGreaterEqual(mock_print.call_count, 2)

    def test_prompt_until_valid_exits_cleanly_on_eof(self) -> None:
        with patch("builtins.input", side_effect=EOFError), patch("builtins.print"):
            with self.assertRaises(SystemExit) as ctx:
                refund.prompt_until_valid("Continue? ", refund.parse_yes_no)
        self.assertEqual(ctx.exception.code, 0)

    def test_collect_request_asks_questions_one_by_one(self) -> None:
        answers = iter(
            ["2026-01-01", "2026-01-08", "₹750", "yes", "no", "UPI"]
        )
        prompts: list[str] = []

        def fake_input(prompt: str) -> str:
            prompts.append(prompt)
            return next(answers)

        with patch("builtins.input", side_effect=fake_input), patch("builtins.print"):
            request = refund.collect_request()

        self.assertEqual(
            prompts,
            [
                "Purchase date (YYYY-MM-DD): ",
                "Refund request date (YYYY-MM-DD): ",
                "Refund amount (INR): ",
                "Was the bill shown? (yes/no): ",
                "Was the food or drink opened? (yes/no): ",
                "Original payment method (cash/UPI): ",
            ],
        )
        self.assertEqual(request.purchase_date, date(2026, 1, 1))
        self.assertEqual(request.request_date, date(2026, 1, 8))
        self.assertEqual(request.amount, 750.0)
        self.assertTrue(request.bill_present)
        self.assertFalse(request.opened)
        self.assertEqual(request.payment_method, "UPI")


class LogoTests(unittest.TestCase):
    def test_coffee_logo_is_plain_when_stdout_is_not_a_tty(self) -> None:
        with patch.object(refund.sys.stdout, "isatty", return_value=False):
            lines = refund.coffee_logo()
        self.assertEqual(len(lines), 8)
        self.assertTrue(any("CHAI" in line for line in lines))
        self.assertFalse(any("\033[" in line for line in lines))

    def test_coffee_logo_uses_ansi_colours_on_a_tty(self) -> None:
        with patch.object(refund.sys.stdout, "isatty", return_value=True):
            lines = refund.coffee_logo()
        self.assertTrue(all("\033[" in line for line in lines))
        self.assertTrue(any("\033[1;38;5;201m" in line for line in lines))

    def test_main_prints_logo_before_the_heading(self) -> None:
        requests = iter(
            [
                refund.RefundRequest(date(2026, 1, 1), date(2026, 1, 2), 100, True, False, "cash"),
            ]
        )
        with patch.object(refund, "collect_request", side_effect=lambda: next(requests)), patch(
            "builtins.input", return_value="no"
        ), patch("builtins.print") as mock_print:
            refund.main()
        printed = [str(call.args[0]) for call in mock_print.call_args_list if call.args]
        self.assertIn("(  (  (", printed[0])
        self.assertEqual(printed[8], "Chai Corner Café — Customer Refund Process")


class OutputTests(unittest.TestCase):
    def test_format_decision_shows_approve_and_payment_method(self) -> None:
        output = refund.format_decision(
            RefundResult(Decision.APPROVE, "Eligible for refund", "cash")
        )
        self.assertIn("Approve", output)
        self.assertIn("cash", output)
        self.assertNotIn("Pending", output)

    def test_format_decision_marks_manager_case_as_pending(self) -> None:
        output = refund.format_decision(
            RefundResult(Decision.ASK_MANAGER, "Above ₹500", "UPI")
        )
        self.assertIn("Ask manager", output)
        self.assertIn("Pending", output)
        self.assertIn("UPI", output)

    def test_main_processes_multiple_requests_until_no(self) -> None:
        requests = iter(
            [
                refund.RefundRequest(date(2026, 1, 1), date(2026, 1, 2), 100, True, False, "cash"),
                refund.RefundRequest(date(2026, 1, 1), date(2026, 1, 2), 900, True, False, "UPI"),
            ]
        )
        answers = iter(["yes", "no"])
        with patch.object(refund, "collect_request", side_effect=lambda: next(requests)), patch(
            "builtins.input", side_effect=lambda _prompt: next(answers)
        ), patch("builtins.print") as mock_print:
            refund.main()
        printed = "\n".join(str(call.args[0]) for call in mock_print.call_args_list if call.args)
        self.assertIn("Decision: Approve", printed)
        self.assertIn("Decision: Ask manager", printed)
        self.assertIn("Goodbye.", printed)


if __name__ == "__main__":
    unittest.main()
