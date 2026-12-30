"""Refund decision logic for Chai Corner Café.

Source of truth: ``Cafe refund SOP.pdf`` (Standard Operating Procedure:
Customer Refunds). Amounts are in Indian rupees (INR / ₹).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum

REFUND_WINDOW_DAYS = 7
MANAGER_APPROVAL_THRESHOLD = 500  # Strictly above this amount requires approval (SOP rule 4).
VALID_PAYMENT_METHODS = frozenset({"cash", "UPI"})


class Decision(str, Enum):
    """Possible outcomes of evaluating a refund request."""

    APPROVE = "Approve"
    ASK_MANAGER = "Ask manager"
    REJECT = "Reject"


@dataclass(frozen=True)
class RefundRequest:
    """Facts about a customer's refund request."""

    purchase_date: date
    request_date: date
    amount: float
    bill_present: bool
    opened: bool
    payment_method: str


@dataclass(frozen=True)
class RefundResult:
    """Decision for a refund request, including the original payment method."""

    decision: Decision
    reason: str
    payment_method: str


def _within_refund_window(purchase_date: date, request_date: date) -> bool:
    """SOP rule 1: within 7 days of purchase (inclusive, not before purchase)."""
    elapsed = request_date - purchase_date
    return timedelta(0) <= elapsed <= timedelta(days=REFUND_WINDOW_DAYS)


def evaluate_refund(request: RefundRequest) -> RefundResult:
    """Apply the SOP decision rules to ``request``.

    Precedence:
      1. Any of rules 1-3 fails -> Reject.
      2. Rules 1-3 pass and amount > ₹500 (rule 4) -> Ask manager.
      3. Otherwise -> Approve.

    The returned ``payment_method`` is always the original one (SOP rule 5).
    ``Ask manager`` is a pending state, not an approval.
    """
    if request.payment_method not in VALID_PAYMENT_METHODS:
        raise ValueError(
            f"Unsupported payment method {request.payment_method!r}; "
            f"expected one of {sorted(VALID_PAYMENT_METHODS)}"
        )
    if request.amount <= 0:
        raise ValueError("Refund amount must be greater than zero")

    if not _within_refund_window(request.purchase_date, request.request_date):
        return RefundResult(
            Decision.REJECT,
            f"Outside the {REFUND_WINDOW_DAYS}-day refund window (SOP rule 1)",
            request.payment_method,
        )
    if not request.bill_present:
        return RefundResult(
            Decision.REJECT,
            "Bill not shown (SOP rule 2)",
            request.payment_method,
        )
    if request.opened:
        return RefundResult(
            Decision.REJECT,
            "Food or drink has been opened (SOP rule 3)",
            request.payment_method,
        )
    if request.amount > MANAGER_APPROVAL_THRESHOLD:
        return RefundResult(
            Decision.ASK_MANAGER,
            f"Amount above ₹{MANAGER_APPROVAL_THRESHOLD} requires manager approval (SOP rule 4)",
            request.payment_method,
        )
    return RefundResult(
        Decision.APPROVE,
        "Eligible for refund",
        request.payment_method,
    )
