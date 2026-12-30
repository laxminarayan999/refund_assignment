"""Unit tests for the Chai Corner Café refund SOP rules."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from refunds import Decision, RefundRequest, evaluate_refund

PURCHASE_DATE = date(2026, 1, 1)


def make_request(**overrides: object) -> RefundRequest:
    """Build an eligible base request, with optional field overrides."""
    fields: dict = {
        "purchase_date": PURCHASE_DATE,
        "request_date": PURCHASE_DATE + timedelta(days=1),
        "amount": 200.0,
        "bill_present": True,
        "opened": False,
        "payment_method": "cash",
    }
    fields.update(overrides)
    return RefundRequest(**fields)


class RefundDecisionTests(unittest.TestCase):
    def test_eligible_request_is_approved(self) -> None:
        result = evaluate_refund(make_request())
        self.assertEqual(result.decision, Decision.APPROVE)
        self.assertEqual(result.payment_method, "cash")

    def test_rule_1_rejects_after_seven_days_and_accepts_day_seven(self) -> None:
        day_7 = evaluate_refund(
            make_request(request_date=PURCHASE_DATE + timedelta(days=7))
        )
        self.assertEqual(day_7.decision, Decision.APPROVE)

        day_8 = evaluate_refund(
            make_request(request_date=PURCHASE_DATE + timedelta(days=8))
        )
        self.assertEqual(day_8.decision, Decision.REJECT)
        self.assertIn("rule 1", day_8.reason)

    def test_rule_1_rejects_request_dated_before_purchase(self) -> None:
        result = evaluate_refund(
            make_request(request_date=PURCHASE_DATE - timedelta(days=1))
        )
        self.assertEqual(result.decision, Decision.REJECT)

    def test_rule_2_rejects_when_bill_not_shown(self) -> None:
        result = evaluate_refund(make_request(bill_present=False))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertIn("rule 2", result.reason)

    def test_rule_3_rejects_opened_food_or_drink(self) -> None:
        result = evaluate_refund(make_request(opened=True))
        self.assertEqual(result.decision, Decision.REJECT)
        self.assertIn("rule 3", result.reason)

    def test_rule_4_threshold_is_strictly_above_500(self) -> None:
        at_threshold = evaluate_refund(make_request(amount=500))
        self.assertEqual(at_threshold.decision, Decision.APPROVE)

        above_threshold = evaluate_refund(make_request(amount=500.01))
        self.assertEqual(above_threshold.decision, Decision.ASK_MANAGER)
        self.assertIn("rule 4", above_threshold.reason)

    def test_eligibility_gates_take_precedence_over_manager_threshold(self) -> None:
        for overrides in (
            {"request_date": PURCHASE_DATE + timedelta(days=8)},
            {"bill_present": False},
            {"opened": True},
        ):
            with self.subTest(overrides=overrides):
                result = evaluate_refund(make_request(amount=1000, **overrides))
                self.assertEqual(result.decision, Decision.REJECT)

    def test_rule_5_refund_uses_original_payment_method(self) -> None:
        for method in ("cash", "UPI"):
            with self.subTest(method=method):
                for amount in (100, 1000):
                    result = evaluate_refund(
                        make_request(amount=amount, payment_method=method)
                    )
                    self.assertEqual(result.payment_method, method)

    def test_invalid_inputs_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            evaluate_refund(make_request(payment_method="card"))
        with self.assertRaises(ValueError):
            evaluate_refund(make_request(amount=0))


if __name__ == "__main__":
    unittest.main()
