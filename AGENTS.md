# AGENTS.md — Chai Corner Café Refunds

Instructions for agents working in this Python project.

## Project overview

This project implements the customer refund decision rules for **Chai Corner Café**.

- **Source of truth:** `Cafe refund SOP.pdf` (Standard Operating Procedure: Customer Refunds).
- **Purpose (from the SOP):** tell staff when a customer gets a refund.
- **Language:** Python 3.10+, standard library only (no third-party runtime dependencies).

If code and the SOP ever disagree, the SOP wins. Update the code and tests, not the SOP, unless the business explicitly changes the procedure.

## Business rules (from `Cafe refund SOP.pdf`)

Eligibility gates — rules 1 to 3:

1. A refund is allowed only **within 7 days of purchase**.
2. The customer **must show the bill**.
3. **Food or drink that has been opened** gets **no refund**.

Additional rules:

4. Refunds **above ₹500** need **manager approval**.
5. Refunds are paid back **the same way the customer paid** (`cash` or `UPI`).

Decision precedence (exact order matters):

| Condition | Decision |
| --- | --- |
| Any of rules 1–3 fails | `Reject` |
| Rules 1–3 pass and amount > ₹500 | `Ask manager` |
| Otherwise (rules 1–3 pass and amount ≤ ₹500) | `Approve` |

Interpretation of boundaries used in this project:

- "Within 7 days" is inclusive: `0 <= (request_date - purchase_date) <= 7 days`. A request 8 days after purchase is rejected; a request dated before the purchase is invalid/rejected.
- "Above ₹500" is strictly greater than 500. A refund of exactly ₹500 is `Approve`; ₹500.01 is `Ask manager`.
- `Ask manager` is a pending state, **not** an approval. A manager must explicitly approve or reject it before any money is returned.
- Amounts are in Indian rupees (INR / ₹).
- The refund payment method must always equal the original payment method; never invent or substitute a different one.

## Project layout

```text
AGENTS.md             # This file
Cafe refund SOP.pdf   # Source of truth for business rules
pyproject.toml        # Python project metadata
refunds.py            # Pure refund decision logic (no I/O)
refund.py             # Plain-Python interactive CLI (fallback), asks questions one by one
refund_bridge.py      # Line-delimited JSON adapter: Ink UI -> refund.py parsers + refunds.py core
refund_ui.js          # React Ink interactive terminal UI (coffee logo, step wizard, result card)
package.json          # Node/Ink UI metadata and dependencies (Node >= 18)
package-lock.json     # npm dependency lock file
node_modules/         # Installed npm packages (created by npm install)
test_refunds.py       # unittest suite covering the SOP rules and boundaries
test_refund.py        # unittest suite covering CLI prompts, parsing, and output
test_refund_bridge.py # unittest suite covering the JSON bridge and SOP boundaries
```

Keep the decision core in `refunds.py` as pure, deterministic functions using typed data structures (`dataclass`, `Enum`, `date`). The Python core and `refund.py`/`refund_bridge.py` use only the standard library. `refund.py` and `refund_ui.js` handle user interaction only: they ask the SOP questions one at a time, validate input with re-prompts, call the core functions (directly in `refund.py`, through `refund_bridge.py` in the Ink UI), show the decision and original payment method, and offer to process another refund. Do not put SOP rules in UI, CLI, or persistence layers — call the core functions instead.

## Commands

Run the React Ink interactive terminal UI (primary experience, requires Node.js >= 18; run once before first use):

```powershell
npm install
npm start
```

Run the plain-Python interactive CLI (fallback, no Node required):

```powershell
python refund.py
```

Run all tests from the project root:

```powershell
python -m unittest discover -v
```

Run a single test module:

```powershell
python -m unittest test_refunds -v
python -m unittest test_refund -v
python -m unittest test_refund_bridge -v
```

No packaging, linting, or external services are required for the Python core logic. The Ink UI needs Node/npm packages listed in `package.json`, but all SOP rules and validation remain in the standard-library Python modules.

## Rules for agents

1. Read `Cafe refund SOP.pdf` before changing any refund behavior. The extracted rules above are a summary; the PDF is authoritative.
2. Preserve decision precedence: eligibility gates (rules 1–3) are evaluated before the manager-approval threshold (rule 4). Never approve or reject a >₹500 case by skipping the manager step.
3. Add or update unit tests for every rule, boundary, and precedence case you touch (day 7 vs day 8, ₹500 vs ₹500.01, missing bill, opened item, each failure reason, payment method echo).
4. Keep `refunds.py` free of file I/O, network calls, logging side effects, and global mutable state.
5. Use clear names, type hints, and docstrings that reference the SOP rule numbers where relevant.
6. Do not silently change boundary semantics or currency/payment-method handling; call out any ambiguity in the SOP to the user before implementing an assumption.
7. When adding new files, keep this layout and update this file's project layout and commands sections.
