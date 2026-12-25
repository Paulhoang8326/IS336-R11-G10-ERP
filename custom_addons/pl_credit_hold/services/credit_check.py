"""Pure Python credit limit and overdue invoice checks for pl_credit_hold.

Kept free of Odoo imports so unit tests can run directly via unittest without Odoo.
"""

from dataclasses import dataclass
import datetime as dt

EXCLUDED_PAYMENT_STATES = frozenset({"paid", "in_payment", "reversed"})
EPSILON = 1e-6


@dataclass(frozen=True)
class CreditLimitResult:
    exceeded: bool
    credit_limit: float
    current_credit: float
    order_amount: float
    projected_credit: float
    excess_amount: float
    # Confirmed sales orders not yet invoiced (Odoo res.partner.credit_to_invoice), excluding this order.
    credit_to_invoice: float = 0.0


@dataclass(frozen=True)
class OverdueInvoice:
    name: str
    due_date: dt.date | None
    amount_residual: float
    move_type: str = "out_invoice"
    state: str = "posted"
    payment_state: str = "not_paid"


@dataclass(frozen=True)
class OverdueResult:
    has_overdue: bool
    count: int
    total_amount: float
    invoice_names: tuple[str, ...]


@dataclass(frozen=True)
class CreditHoldEvaluation:
    blocked: bool
    credit_limit: CreditLimitResult
    overdue: OverdueResult


def check_credit_limit(
    use_credit_limit: bool,
    credit_limit: float,
    current_credit: float,
    order_amount: float,
    epsilon: float = EPSILON,
    credit_to_invoice: float = 0.0,
) -> CreditLimitResult:
    """Check condition (a): credit limit enabled, limit > 0, and projected credit > limit.

    Projected credit = posted receivable (credit) + confirmed orders not yet invoiced (credit_to_invoice)
    + this order. credit_to_invoice must not already contain this order: only confirmed orders count there,
    and the order being checked is still a quotation.
    """
    limit_val = float(credit_limit or 0.0)
    credit_val = float(current_credit or 0.0)
    to_invoice_val = float(credit_to_invoice or 0.0)
    amount_val = float(order_amount or 0.0)
    projected = credit_val + to_invoice_val + amount_val
    if not use_credit_limit or limit_val <= 0.0:
        return CreditLimitResult(
            exceeded=False,
            credit_limit=limit_val,
            current_credit=credit_val,
            order_amount=amount_val,
            projected_credit=projected,
            excess_amount=0.0,
            credit_to_invoice=to_invoice_val,
        )
    excess = projected - limit_val
    exceeded = excess > epsilon
    return CreditLimitResult(
        exceeded=exceeded,
        credit_limit=limit_val,
        current_credit=credit_val,
        order_amount=amount_val,
        projected_credit=projected,
        excess_amount=excess if exceeded else 0.0,
        credit_to_invoice=to_invoice_val,
    )


def _normalize_date(value) -> dt.date | None:
    if value is None or value is False:
        return None
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str):
        return dt.date.fromisoformat(value[:10])
    return None


def check_overdue_invoices(invoices, today: dt.date) -> OverdueResult:
    """Check condition (b): posted out_invoice not paid/in_payment/reversed with due < today.

    No grace period: an invoice due today is not overdue.
    """
    ref_date = _normalize_date(today)
    if ref_date is None:
        raise ValueError("today must be a valid date")

    count = 0
    total = 0.0
    names = []
    for inv in invoices or ():
        if isinstance(inv, dict):
            move_type = inv.get("move_type")
            state = inv.get("state")
            payment_state = inv.get("payment_state")
            due_date = _normalize_date(inv.get("invoice_date_due", inv.get("due_date")))
            residual = float(inv.get("amount_residual", 0.0) or 0.0)
            name = inv.get("name") or ""
        else:
            move_type = inv.move_type
            state = inv.state
            payment_state = inv.payment_state
            due_date = _normalize_date(inv.due_date)
            residual = float(inv.amount_residual or 0.0)
            name = inv.name or ""

        if move_type != "out_invoice":
            continue
        if state != "posted":
            continue
        if payment_state in EXCLUDED_PAYMENT_STATES:
            continue
        if due_date is None or due_date >= ref_date:
            continue

        count += 1
        total += residual
        if name:
            names.append(name)

    return OverdueResult(
        has_overdue=count > 0,
        count=count,
        total_amount=total,
        invoice_names=tuple(names),
    )


def evaluate_credit_hold(
    use_credit_limit: bool,
    credit_limit: float,
    current_credit: float,
    order_amount: float,
    invoices,
    today: dt.date,
    epsilon: float = EPSILON,
    credit_to_invoice: float = 0.0,
) -> CreditHoldEvaluation:
    """Combine conditions (a) and (b) into a single credit hold evaluation."""
    limit_result = check_credit_limit(
        use_credit_limit=use_credit_limit,
        credit_limit=credit_limit,
        current_credit=current_credit,
        order_amount=order_amount,
        epsilon=epsilon,
        credit_to_invoice=credit_to_invoice,
    )
    overdue_result = check_overdue_invoices(invoices=invoices, today=today)
    return CreditHoldEvaluation(
        blocked=limit_result.exceeded or overdue_result.has_overdue,
        credit_limit=limit_result,
        overdue=overdue_result,
    )
