"""Interactive refund process for Chai Corner Café.

Asks for the details of a refund request one question at a time and prints the
decision defined in ``Cafe refund SOP.pdf``. Business rules live in
``refunds.py``; this module only handles input, output, and the run loop.
"""

from __future__ import annotations

import sys
from datetime import date
from typing import Callable, TypeVar

from refunds import (
    VALID_PAYMENT_METHODS,
    Decision,
    RefundRequest,
    RefundResult,
    evaluate_refund,
)

T = TypeVar("T")

ANSI_RESET = "\033[0m"

# Bright neon 256-colour palette for the small café logo.
NEON_MAGENTA = "1;38;5;201"
NEON_CYAN = "1;38;5;51"
NEON_GREEN = "1;38;5;46"
NEON_YELLOW = "1;38;5;226"
NEON_ORANGE = "1;38;5;208"
NEON_LIME = "1;38;5;154"
NEON_BLUE = "1;38;5;45"


def _paint(text: str, colour: str) -> str:
    """Colour ``text`` with an ANSI escape when stdout is an interactive TTY."""
    if not sys.stdout.isatty():
        return text
    return f"\033[{colour}m{text}{ANSI_RESET}"


def coffee_logo() -> tuple[str, ...]:
    """Return a small multicolour chai-cup logo to display above the header."""
    return (
        " " * 10 + _paint("(  (  (", NEON_MAGENTA),
        " " * 11 + _paint(")  )  )", NEON_CYAN),
        " " * 8 + _paint(".-------------.", NEON_GREEN),
        " " * 8
        + _paint("|", NEON_YELLOW)
        + _paint("   ~ ~ ~     ", NEON_CYAN)
        + _paint("|]", NEON_ORANGE),
        " " * 8
        + _paint("|", NEON_CYAN)
        + _paint("    CHAI     ", NEON_MAGENTA)
        + _paint("| |", NEON_ORANGE),
        " " * 8 + _paint("'-------------'", NEON_LIME) + _paint("/", NEON_ORANGE),
        " " * 9 + _paint("\\___________/", NEON_BLUE),
        " " * 7 + _paint("~~~~~~~~~~~~~~~~~~~", NEON_CYAN),
    )


def _print_coffee_logo() -> None:
    """Print the café logo once at the start of the interactive process."""
    for line in coffee_logo():
        print(line)


def parse_date(text: str) -> date:
    """Parse an ISO date (YYYY-MM-DD)."""
    value = text.strip()
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Enter a valid date in YYYY-MM-DD format.") from exc


def parse_request_date(text: str, purchase_date: date) -> date:
    """Parse the refund request date, which cannot precede the purchase date."""
    request_date = parse_date(text)
    if request_date < purchase_date:
        raise ValueError("Request date cannot be before the purchase date.")
    return request_date


def parse_amount(text: str) -> float:
    """Parse a positive refund amount in rupees."""
    cleaned = text.strip().replace("₹", "").replace("Rs.", "").replace(",", "").strip()
    try:
        amount = float(cleaned)
    except ValueError as exc:
        raise ValueError("Enter a valid amount, e.g. 250 or 500.50.") from exc
    if amount <= 0 or amount != amount or amount == float("inf"):
        raise ValueError("Amount must be greater than zero.")
    return amount


def parse_yes_no(text: str) -> bool:
    """Parse a yes/no answer."""
    answer = text.strip().lower()
    if answer in {"y", "yes"}:
        return True
    if answer in {"n", "no"}:
        return False
    raise ValueError("Answer yes or no.")


def parse_payment_method(text: str) -> str:
    """Parse the original payment method and normalise its spelling."""
    answer = text.strip().lower()
    for method in VALID_PAYMENT_METHODS:
        if answer == method.lower():
            return method
    options = " or ".join(sorted(VALID_PAYMENT_METHODS))
    raise ValueError(f"Enter {options}.")


def prompt_until_valid(prompt: str, parser: Callable[[str], T]) -> T:
    """Ask ``prompt`` until ``parser`` accepts the answer."""
    while True:
        try:
            raw = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            raise SystemExit(0) from None
        try:
            return parser(raw)
        except ValueError as exc:
            print(f"  {exc}")


def collect_request() -> RefundRequest:
    """Ask the SOP questions one by one and build a RefundRequest."""
    print("\n--- New refund request ---")
    purchase_date = prompt_until_valid("Purchase date (YYYY-MM-DD): ", parse_date)
    request_date = prompt_until_valid(
        "Refund request date (YYYY-MM-DD): ",
        lambda text: parse_request_date(text, purchase_date),
    )
    amount = prompt_until_valid("Refund amount (INR): ", parse_amount)
    bill_present = prompt_until_valid("Was the bill shown? (yes/no): ", parse_yes_no)
    opened = prompt_until_valid(
        "Was the food or drink opened? (yes/no): ", parse_yes_no
    )
    payment_method = prompt_until_valid(
        "Original payment method (cash/UPI): ", parse_payment_method
    )
    return RefundRequest(
        purchase_date=purchase_date,
        request_date=request_date,
        amount=amount,
        bill_present=bill_present,
        opened=opened,
        payment_method=payment_method,
    )


def format_decision(result: RefundResult) -> str:
    """Render a decision for the café staff."""
    lines = [
        f"Decision: {result.decision.value}",
        f"Reason: {result.reason}",
        f"Refund payment method: {result.payment_method} (same as original payment)",
    ]
    if result.decision is Decision.ASK_MANAGER:
        lines.append("Status: Pending — do not issue the refund until a manager approves.")
    return "\n".join(lines)


def _enable_windows_ansi() -> None:
    """Enable ANSI colour processing in the Windows console via ctypes."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            # ENABLE_VIRTUAL_TERMINAL_PROCESSING
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except (AttributeError, OSError, ValueError):
        pass


def _configure_console() -> None:
    """Allow rupee symbols and ANSI colours on Windows consoles."""
    _enable_windows_ansi()
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


def main() -> None:
    """Run the interactive refund process, one request at a time."""
    _configure_console()
    _print_coffee_logo()
    print("Chai Corner Café — Customer Refund Process")
    print("Based on Cafe refund SOP.pdf")
    while True:
        request = collect_request()
        result = evaluate_refund(request)
        print(format_decision(result))
        if not prompt_until_valid("\nProcess another refund? (yes/no): ", parse_yes_no):
            print("Goodbye.")
            break


if __name__ == "__main__":
    main()
