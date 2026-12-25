"""Unit tests cho pl_credit_hold, chạy bằng Python thuần (không cần Odoo):

    python3 -m unittest discover -s custom_addons/pl_credit_hold/tests -v

Kiểm tra:
- Hàm kiểm tra điều kiện (a) vượt hạn mức công nợ và (b) hóa đơn quá hạn trong services/credit_check.py, công nợ
  dự kiến = credit + credit_to_invoice (đơn đã xác nhận chưa xuất hóa đơn) + đơn hiện tại.
- Hành vi SaleOrder.action_confirm trong models/sale_order.py (giữ đơn KHÔNG raise exception, xác nhận đơn
  không vi phạm khi confirm nhiều đơn một lần, quản lý xác nhận thẳng và ghi chatter, duyệt/từ chối, nhiều đơn
  liên tiếp hoặc một lần của cùng khách mà tổng vượt hạn mức, không tính trùng đơn hiện tại).

File không được tests/__init__.py import nên Odoo không tự chạy nó khi cài module.
"""

import datetime as dt
import importlib.util
import sys
import types
import unittest
from pathlib import Path

MODULE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MODULE_DIR / "services"))

import credit_check  # noqa: E402


# ---------------------------------------------------------------------------
# Lightweight fake Odoo runtime to load and test models/sale_order.py directly
# without requiring an Odoo installation (matches CI pure-Python unit test step).
# ---------------------------------------------------------------------------


class _FakeAccessError(Exception):
    pass


class _FakeUserError(Exception):
    pass


class _FakeField:
    def __init__(self, *args, **kwargs):
        self.args = args
        self.kwargs = kwargs


class _FakeBaseSaleOrder:
    """Minimal base class simulating Odoo's sale.order recordset for super().action_confirm()."""

    def __init__(self, records=None, env=None):
        self._records = list(records) if records is not None else [self]
        self.env = env

    def __iter__(self):
        return iter(self._records)

    def __len__(self):
        return len(self._records)

    def __bool__(self):
        return bool(self._records)

    def __getattr__(self, name):
        if len(self._records) == 1 and self._records[0] is not self:
            return getattr(self._records[0], name)
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")

    def __or__(self, other):
        seen = {id(r) for r in self._records}
        merged = list(self._records)
        for r in other:
            if id(r) not in seen:
                merged.append(r)
                seen.add(id(r))
        return self.__class__(merged, env=self.env)

    def ensure_one(self):
        if len(self._records) != 1:
            raise ValueError(f"Expected singleton, got {len(self._records)}")

    def filtered(self, func):
        if isinstance(func, str):
            pred = lambda r: bool(getattr(r, func))
        else:
            pred = func
        return self.__class__([r for r in self._records if pred(r)], env=self.env)

    def mapped(self, name):
        return [getattr(r, name) for r in self._records]

    def write(self, vals):
        for rec in self._records:
            for k, v in vals.items():
                setattr(rec, k, v)
        return True

    def sudo(self):
        return self

    def with_company(self, company):
        return self

    def with_context(self, **kwargs):
        return self

    def action_confirm(self):
        for rec in self._records:
            rec.state = "sale"
            rec.super_confirmed = True
        return True

    def action_cancel(self):
        for rec in self._records:
            rec.state = "cancel"
        return True

    def _action_cancel(self):
        return True

    def action_draft(self):
        for rec in self._records:
            rec.state = "draft"
        return True


def _load_sale_order_class():
    """Import custom_addons/pl_credit_hold/models/sale_order.py against lightweight stubs."""
    saved = {}
    stub_names = [
        "markupsafe",
        "odoo",
        "odoo.exceptions",
        "odoo.tools",
        "odoo.tools.misc",
        "pl_credit_hold_pkg",
        "pl_credit_hold_pkg.services",
        "pl_credit_hold_pkg.models",
    ]
    for name in stub_names:
        if name in sys.modules:
            saved[name] = sys.modules[name]

    try:
        if "markupsafe" not in sys.modules:
            ms_mod = types.ModuleType("markupsafe")

            class _Markup(str):
                pass

            ms_mod.Markup = _Markup
            sys.modules["markupsafe"] = ms_mod

        odoo_mod = types.ModuleType("odoo")
        odoo_mod._ = lambda s, *args, **kwargs: (s % kwargs if kwargs else (s % args if args else s))
        odoo_mod.fields = types.SimpleNamespace(
            Selection=_FakeField,
            Text=_FakeField,
            Boolean=_FakeField,
            Date=types.SimpleNamespace(context_today=lambda rec: rec.env.today),
        )
        odoo_mod.models = types.SimpleNamespace(Model=_FakeBaseSaleOrder)

        exc_mod = types.ModuleType("odoo.exceptions")
        exc_mod.AccessError = _FakeAccessError
        exc_mod.UserError = _FakeUserError

        tools_mod = types.ModuleType("odoo.tools")
        misc_mod = types.ModuleType("odoo.tools.misc")
        misc_mod.formatLang = lambda env, val, currency_obj=None: f"{val:,.0f} ₫"
        tools_mod.misc = misc_mod

        pkg = types.ModuleType("pl_credit_hold_pkg")
        pkg.__path__ = [str(MODULE_DIR)]
        services_pkg = types.ModuleType("pl_credit_hold_pkg.services")
        services_pkg.__path__ = [str(MODULE_DIR / "services")]
        services_pkg.credit_check = credit_check
        models_pkg = types.ModuleType("pl_credit_hold_pkg.models")
        models_pkg.__path__ = [str(MODULE_DIR / "models")]

        sys.modules["odoo"] = odoo_mod
        sys.modules["odoo.exceptions"] = exc_mod
        sys.modules["odoo.tools"] = tools_mod
        sys.modules["odoo.tools.misc"] = misc_mod
        sys.modules["pl_credit_hold_pkg"] = pkg
        sys.modules["pl_credit_hold_pkg.services"] = services_pkg
        sys.modules["pl_credit_hold_pkg.models"] = models_pkg

        spec = importlib.util.spec_from_file_location(
            "pl_credit_hold_pkg.models.sale_order",
            MODULE_DIR / "models" / "sale_order.py",
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.SaleOrder
    finally:
        for name in stub_names:
            if name in saved:
                sys.modules[name] = saved[name]
            else:
                sys.modules.pop(name, None)


SaleOrderModel = _load_sale_order_class()


# ---------------------------------------------------------------------------
# Unit Tests for Condition (a): Credit Limit
# ---------------------------------------------------------------------------


class TestCheckCreditLimit(unittest.TestCase):
    def test_disabled_on_company_never_exceeds(self):
        res = credit_check.check_credit_limit(
            use_credit_limit=False,
            credit_limit=10_000_000,
            current_credit=9_000_000,
            order_amount=5_000_000,
        )
        self.assertFalse(res.exceeded)
        self.assertEqual(res.excess_amount, 0.0)

    def test_zero_or_no_partner_limit_never_exceeds(self):
        for limit in (0, 0.0, None, -100):
            res = credit_check.check_credit_limit(
                use_credit_limit=True,
                credit_limit=limit,
                current_credit=50_000_000,
                order_amount=10_000_000,
            )
            self.assertFalse(res.exceeded)

    def test_within_and_exact_boundary_not_exceeded(self):
        within = credit_check.check_credit_limit(True, 30_000_000, 10_000_000, 5_000_000)
        self.assertFalse(within.exceeded)
        self.assertEqual(within.projected_credit, 15_000_000.0)

        exact = credit_check.check_credit_limit(True, 30_000_000, 20_000_000, 10_000_000)
        self.assertFalse(exact.exceeded)
        self.assertEqual(exact.excess_amount, 0.0)

    def test_exceeds_limit_calculates_excess(self):
        res = credit_check.check_credit_limit(True, 30_000_000, 29_500_000, 1_200_000)
        self.assertTrue(res.exceeded)
        self.assertEqual(res.projected_credit, 30_700_000.0)
        self.assertEqual(res.excess_amount, 700_000.0)

    def test_negative_credit_offsets_order_amount(self):
        res = credit_check.check_credit_limit(True, 10_000_000, -2_000_000, 11_000_000)
        self.assertFalse(res.exceeded)
        self.assertEqual(res.projected_credit, 9_000_000.0)

    def test_rounding_epsilon_avoids_float_noise(self):
        res = credit_check.check_credit_limit(True, 30_000_000, 20_000_000, 10_000_000.0001, epsilon=0.5)
        self.assertFalse(res.exceeded)
        res2 = credit_check.check_credit_limit(True, 30_000_000, 20_000_000, 10_000_001.0, epsilon=0.5)
        self.assertTrue(res2.exceeded)


# ---------------------------------------------------------------------------
# Unit Tests for Condition (b): Overdue Invoices
# ---------------------------------------------------------------------------


class TestCreditToInvoice(unittest.TestCase):
    """Công nợ dự kiến = credit + credit_to_invoice (đơn đã xác nhận chưa xuất hóa đơn) + đơn hiện tại."""

    def test_uninvoiced_orders_count_toward_projection(self):
        res = credit_check.check_credit_limit(True, 10_000_000, 3_000_000, 3_000_000, credit_to_invoice=5_000_000)
        self.assertTrue(res.exceeded)
        self.assertEqual(res.projected_credit, 11_000_000)
        self.assertEqual(res.excess_amount, 1_000_000)
        self.assertEqual(res.credit_to_invoice, 5_000_000)

    def test_exact_limit_with_uninvoiced_orders_not_exceeded(self):
        res = credit_check.check_credit_limit(True, 10_000_000, 2_000_000, 3_000_000, credit_to_invoice=5_000_000)
        self.assertFalse(res.exceeded)
        self.assertEqual(res.projected_credit, 10_000_000)

    def test_default_keeps_old_behaviour(self):
        res = credit_check.check_credit_limit(True, 10_000_000, 9_000_000, 2_000_000)
        self.assertEqual(res.credit_to_invoice, 0.0)
        self.assertEqual(res.projected_credit, 11_000_000)

    def test_evaluate_passes_credit_to_invoice(self):
        ev = credit_check.evaluate_credit_hold(
            True, 10_000_000, 0.0, 4_000_000, [], dt.date(2026, 12, 9), credit_to_invoice=8_000_000
        )
        self.assertTrue(ev.blocked)
        self.assertEqual(ev.credit_limit.excess_amount, 2_000_000)


class TestCheckOverdueInvoices(unittest.TestCase):
    TODAY = dt.date(2026, 12, 9)

    def test_due_today_or_future_not_overdue_no_grace_period(self):
        invoices = [
            credit_check.OverdueInvoice("INV/1", self.TODAY, 5_000_000),
            credit_check.OverdueInvoice("INV/2", self.TODAY + dt.timedelta(days=1), 3_000_000),
            credit_check.OverdueInvoice("INV/3", None, 1_000_000),
        ]
        res = credit_check.check_overdue_invoices(invoices, self.TODAY)
        self.assertFalse(res.has_overdue)
        self.assertEqual(res.count, 0)
        self.assertEqual(res.total_amount, 0.0)

    def test_due_yesterday_is_overdue(self):
        invoices = [
            credit_check.OverdueInvoice("INV/1", self.TODAY - dt.timedelta(days=1), 2_500_000),
        ]
        res = credit_check.check_overdue_invoices(invoices, self.TODAY)
        self.assertTrue(res.has_overdue)
        self.assertEqual(res.count, 1)
        self.assertEqual(res.total_amount, 2_500_000.0)
        self.assertEqual(res.invoice_names, ("INV/1",))

    def test_excludes_paid_in_payment_reversed_and_non_posted_out_invoices(self):
        yesterday = self.TODAY - dt.timedelta(days=1)
        invoices = [
            credit_check.OverdueInvoice("INV/PAID", yesterday, 1_000_000, payment_state="paid"),
            credit_check.OverdueInvoice("INV/INPAY", yesterday, 1_000_000, payment_state="in_payment"),
            credit_check.OverdueInvoice("INV/REV", yesterday, 1_000_000, payment_state="reversed"),
            credit_check.OverdueInvoice("INV/DRAFT", yesterday, 1_000_000, state="draft"),
            credit_check.OverdueInvoice("INV/CANCEL", yesterday, 1_000_000, state="cancel"),
            credit_check.OverdueInvoice("BILL/1", yesterday, 1_000_000, move_type="in_invoice"),
            credit_check.OverdueInvoice("RINV/1", yesterday, 1_000_000, move_type="out_refund"),
        ]
        res = credit_check.check_overdue_invoices(invoices, self.TODAY)
        self.assertFalse(res.has_overdue)
        self.assertEqual(res.count, 0)

    def test_includes_not_paid_and_partial_and_sums_total(self):
        invoices = [
            credit_check.OverdueInvoice("INV/1", self.TODAY - dt.timedelta(days=5), 4_000_000, payment_state="not_paid"),
            credit_check.OverdueInvoice("INV/2", self.TODAY - dt.timedelta(days=2), 1_500_000, payment_state="partial"),
            credit_check.OverdueInvoice("INV/3", self.TODAY, 9_000_000, payment_state="not_paid"),
        ]
        res = credit_check.check_overdue_invoices(invoices, self.TODAY)
        self.assertTrue(res.has_overdue)
        self.assertEqual(res.count, 2)
        self.assertEqual(res.total_amount, 5_500_000.0)
        self.assertEqual(res.invoice_names, ("INV/1", "INV/2"))


class TestEvaluateCreditHold(unittest.TestCase):
    TODAY = dt.date(2026, 12, 9)

    def test_combined_matrix(self):
        overdue_inv = [credit_check.OverdueInvoice("INV/1", self.TODAY - dt.timedelta(days=3), 1_000_000)]

        clean = credit_check.evaluate_credit_hold(True, 30_000_000, 10_000_000, 5_000_000, [], self.TODAY)
        self.assertFalse(clean.blocked)

        only_limit = credit_check.evaluate_credit_hold(True, 30_000_000, 28_000_000, 5_000_000, [], self.TODAY)
        self.assertTrue(only_limit.blocked)
        self.assertTrue(only_limit.credit_limit.exceeded)
        self.assertFalse(only_limit.overdue.has_overdue)

        only_overdue = credit_check.evaluate_credit_hold(True, 30_000_000, 1_000_000, 500_000, overdue_inv, self.TODAY)
        self.assertTrue(only_overdue.blocked)
        self.assertFalse(only_overdue.credit_limit.exceeded)
        self.assertTrue(only_overdue.overdue.has_overdue)

        both = credit_check.evaluate_credit_hold(True, 30_000_000, 29_000_000, 5_000_000, overdue_inv, self.TODAY)
        self.assertTrue(both.blocked)
        self.assertTrue(both.credit_limit.exceeded)
        self.assertTrue(both.overdue.has_overdue)


# ---------------------------------------------------------------------------
# Unit Tests for SaleOrder.action_confirm (does NOT raise when holding orders)
# ---------------------------------------------------------------------------


class _FakeRecordList(list):
    def filtered(self, pred):
        if isinstance(pred, str):
            return _FakeRecordList([x for x in self if getattr(x, pred, False)])
        return _FakeRecordList([x for x in self if pred(x)])

    def mapped(self, name):
        res = _FakeRecordList([getattr(x, name) for x in self])
        return res

    @property
    def ids(self):
        return [x.id for x in self]

    def action_feedback(self, feedback=None):
        for act in self:
            act.done = True
            act.feedback = feedback


class _FakeEnv:
    def __init__(self, user, managers, overdue_by_partner=None, today=dt.date(2026, 12, 9)):
        self.user = user
        self.today = today
        self._managers = _FakeRecordList(managers)
        self._overdue_by_partner = overdue_by_partner or {}

    def ref(self, xmlid, raise_if_not_found=True):
        if xmlid == "sales_team.group_sale_manager":
            return types.SimpleNamespace(sudo=lambda: types.SimpleNamespace(users=self._managers))
        return None

    def __getitem__(self, model_name):
        if model_name == "sale.order":
            return _FakeSaleOrder([], env=self)
        if model_name == "res.users":
            return _FakeRecordList()
        if model_name == "account.move":
            env = self

            class _FakeMoveModel:
                def sudo(self_m):
                    return self_m

                def search(self_m, domain, order=None):
                    pid = next((v for f, op, v in domain if f == "commercial_partner_id"), None)
                    return env._overdue_by_partner.get(pid, [])

            return _FakeMoveModel()
        raise KeyError(model_name)


class _FakeSaleOrder(SaleOrderModel):
    def __init__(self, records=None, env=None, **attrs):
        if records is None:
            self._records = [self]
            self.env = env
            self.name = attrs.get("name", "S00001")
            self.state = attrs.get("state", "draft")
            self.pl_credit_state = attrs.get("pl_credit_state", "none")
            self.pl_credit_reason = attrs.get("pl_credit_reason", False)
            self.company_id = attrs.get("company_id")
            self.partner_id = attrs.get("partner_id")
            self.amount_total = attrs.get("amount_total", 0.0)
            self.currency_rate = attrs.get("currency_rate", 1.0)
            self.super_confirmed = False
            self.posted_messages = []
            self.activity_ids = _FakeRecordList()
        else:
            super().__init__(records, env=env)

    def message_post(self, body="", subtype_xmlid=None):
        self.posted_messages.append(str(body))

    def activity_schedule(self, act_type_xmlid, user_id=None, summary="", note="", **act_values):
        act = types.SimpleNamespace(
            act_type_xmlid=act_type_xmlid,
            user_id=types.SimpleNamespace(id=user_id),
            summary=summary,
            note=str(note),
            pl_credit_hold=act_values.get("pl_credit_hold", False),
            done=False,
            feedback=None,
        )
        self.activity_ids.append(act)
        return act


def _make_company(use_credit_limit=True):
    return types.SimpleNamespace(
        id=1,
        account_use_credit_limit=use_credit_limit,
        currency_id=types.SimpleNamespace(rounding=1.0),
    )


def _make_partner(pid, name, credit_limit=0.0, credit=0.0, credit_to_invoice=0.0):
    p = types.SimpleNamespace(
        id=pid, display_name=name, credit_limit=credit_limit, credit=credit, credit_to_invoice=credit_to_invoice
    )
    p.commercial_partner_id = p
    return p


def _make_user(uid, name, is_manager, company):
    return types.SimpleNamespace(
        id=uid,
        name=name,
        active=True,
        share=False,
        company_ids=[company],
        has_group=lambda xmlid: is_manager if xmlid == "sales_team.group_sale_manager" else False,
    )


class TestActionConfirmNoRaise(unittest.TestCase):
    def setUp(self):
        self.company = _make_company(use_credit_limit=True)
        self.salesperson = _make_user(10, "NV kinh doanh", is_manager=False, company=self.company)
        self.manager = _make_user(20, "Quản lý bán hàng", is_manager=True, company=self.company)

    def test_salesperson_over_limit_holds_without_raising(self):
        partner = _make_partner(100, "Minimart A", credit_limit=30_000_000, credit=29_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        order = _FakeSaleOrder(
            env=env, name="S00100", company_id=self.company, partner_id=partner, amount_total=2_000_000
        )

        # Must NOT raise any exception so state & activities persist!
        result = order.action_confirm()

        self.assertEqual(order.state, "draft")
        self.assertFalse(order.super_confirmed)
        self.assertEqual(order.pl_credit_state, "pending")
        self.assertTrue(order.pl_credit_reason)
        self.assertEqual(len(order.posted_messages), 1)
        self.assertEqual(len(order.activity_ids), 1)
        self.assertEqual(order.activity_ids[0].act_type_xmlid, "mail.mail_activity_data_todo")
        self.assertEqual(order.activity_ids[0].user_id.id, self.manager.id)
        self.assertIsInstance(result, dict)
        self.assertEqual(result["tag"], "display_notification")

    def test_salesperson_overdue_holds_without_raising(self):
        partner = _make_partner(101, "Minimart B", credit_limit=50_000_000, credit=1_000_000)
        overdue_move = types.SimpleNamespace(
            name="INV/2026/0001",
            invoice_date_due=dt.date(2026, 12, 1),
            amount_residual_signed=1_000_000.0,
            move_type="out_invoice",
            state="posted",
            payment_state="not_paid",
        )
        env = _FakeEnv(self.salesperson, managers=[self.manager], overdue_by_partner={101: [overdue_move]})
        order = _FakeSaleOrder(
            env=env, name="S00101", company_id=self.company, partner_id=partner, amount_total=500_000
        )

        result = order.action_confirm()

        self.assertEqual(order.state, "draft")
        self.assertEqual(order.pl_credit_state, "pending")
        self.assertIn("INV/2026/0001", order.pl_credit_reason)
        self.assertEqual(result["tag"], "display_notification")

    def test_batch_confirm_holds_only_violating_order(self):
        p_bad = _make_partner(102, "Khách vượt", credit_limit=10_000_000, credit=9_500_000)
        p_ok = _make_partner(103, "Khách sạch", credit_limit=10_000_000, credit=1_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        o_bad = _FakeSaleOrder(env=env, name="S00102", company_id=self.company, partner_id=p_bad, amount_total=1_000_000)
        o_ok = _FakeSaleOrder(env=env, name="S00103", company_id=self.company, partner_id=p_ok, amount_total=1_000_000)

        result = (o_bad | o_ok).action_confirm()

        self.assertEqual(o_bad.state, "draft")
        self.assertEqual(o_bad.pl_credit_state, "pending")
        self.assertEqual(o_ok.state, "sale")
        self.assertEqual(o_ok.pl_credit_state, "none")
        self.assertTrue(o_ok.super_confirmed)
        self.assertEqual(result["tag"], "display_notification")

    def _don(self, env, name, partner, amount):
        return _FakeSaleOrder(env=env, name=name, company_id=self.company, partner_id=partner, amount_total=amount)

    def test_sequential_orders_under_limit_but_total_exceeds_hold_the_crossing_one(self):
        """Nhiều đơn liên tiếp, từng đơn dưới hạn mức nhưng tổng vượt: đơn làm vượt bị giữ."""
        partner = _make_partner(110, "Minimart liên tiếp", credit_limit=10_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        don = [self._don(env, f"S0011{i}", partner, 4_000_000) for i in range(3)]

        for o in don:
            o.action_confirm()
            if o.state == "sale":
                # Odoo: đơn đã xác nhận, chưa xuất hóa đơn nằm trong res.partner.credit_to_invoice.
                partner.credit_to_invoice += o.amount_total

        self.assertEqual([o.state for o in don], ["sale", "sale", "draft"])
        self.assertEqual([o.pl_credit_state for o in don], ["none", "none", "pending"])
        reason = don[2].pl_credit_reason
        self.assertIn("confirmed orders not yet invoiced 8,000,000 ₫", reason)
        self.assertIn("this order 4,000,000 ₫", reason)
        self.assertIn("= 12,000,000 ₫ > limit 10,000,000 ₫", reason)

    def test_batch_confirm_same_customer_accumulates(self):
        """Xác nhận nhiều đơn của cùng khách một lần: đơn trước trong lô được cộng vào đơn sau."""
        partner = _make_partner(111, "Minimart một lần", credit_limit=10_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        don = [self._don(env, f"S0012{i}", partner, 4_000_000) for i in range(3)]

        result = (don[0] | don[1] | don[2]).action_confirm()

        self.assertEqual([o.state for o in don], ["sale", "sale", "draft"])
        self.assertEqual(don[2].pl_credit_state, "pending")
        self.assertIn("confirmed orders not yet invoiced 8,000,000 ₫", don[2].pl_credit_reason)
        self.assertEqual(result["tag"], "display_notification")

    def test_current_order_not_counted_twice(self):
        """Đơn hiện tại chỉ cộng một lần: 6 tr đơn khác chưa xuất hóa đơn + 4 tr đơn này = đúng hạn mức."""
        partner = _make_partner(112, "Khách sát hạn mức", credit_limit=10_000_000, credit_to_invoice=6_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        order = self._don(env, "S00130", partner, 4_000_000)

        order.action_confirm()

        self.assertEqual(order.state, "sale")
        self.assertEqual(order.pl_credit_state, "none")

    def test_reason_separates_uninvoiced_orders(self):
        partner = _make_partner(113, "Khách có đơn treo", credit_limit=10_000_000, credit=3_000_000,
                                credit_to_invoice=5_000_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        order = self._don(env, "S00131", partner, 3_000_000)

        order.action_confirm()

        self.assertEqual(order.pl_credit_state, "pending")
        self.assertEqual(
            order.pl_credit_reason,
            "Exceeds credit limit by 1,000,000 ₫ (current debt 3,000,000 ₫ + confirmed orders not yet invoiced "
            "5,000,000 ₫ + this order 3,000,000 ₫ = 11,000,000 ₫ > limit 10,000,000 ₫).",
        )

    def test_manager_confirms_directly_and_posts_chatter(self):
        partner = _make_partner(104, "Khách vượt", credit_limit=10_000_000, credit=9_500_000)
        env = _FakeEnv(self.manager, managers=[self.manager])
        order = _FakeSaleOrder(
            env=env, name="S00104", company_id=self.company, partner_id=partner, amount_total=2_000_000
        )

        result = order.action_confirm()

        self.assertTrue(result)
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.pl_credit_state, "none")
        self.assertEqual(len(order.posted_messages), 1)
        self.assertEqual(len(order.activity_ids), 0)

    def test_non_manager_cannot_approve_or_reject(self):
        partner = _make_partner(105, "Khách vượt", credit_limit=10_000_000, credit=9_500_000)
        env = _FakeEnv(self.salesperson, managers=[self.manager])
        order = _FakeSaleOrder(
            env=env, name="S00105", company_id=self.company, partner_id=partner, amount_total=2_000_000,
            pl_credit_state="pending",
        )
        with self.assertRaises(_FakeAccessError):
            order.action_pl_credit_approve()
        with self.assertRaises(_FakeAccessError):
            order.action_pl_credit_reject()

    def test_manager_approve_confirms_and_closes_activity(self):
        partner = _make_partner(106, "Khách vượt", credit_limit=10_000_000, credit=9_500_000)
        env_sp = _FakeEnv(self.salesperson, managers=[self.manager])
        order = _FakeSaleOrder(
            env=env_sp, name="S00106", company_id=self.company, partner_id=partner, amount_total=2_000_000
        )
        order.action_confirm()
        self.assertEqual(order.pl_credit_state, "pending")
        self.assertEqual(len(order.activity_ids), 1)
        self.assertFalse(order.activity_ids[0].done)

        order.env = _FakeEnv(self.manager, managers=[self.manager])
        order.action_pl_credit_approve()
        self.assertEqual(order.state, "sale")
        self.assertEqual(order.pl_credit_state, "approved")
        self.assertTrue(order.activity_ids[0].done)
        # Approve posts once, does NOT post a duplicate manager-bypass chatter note.
        self.assertEqual(len(order.posted_messages), 2)

    def test_manager_reject_cancels_and_closes_activity(self):
        partner = _make_partner(107, "Khách vượt", credit_limit=10_000_000, credit=9_500_000)
        env_sp = _FakeEnv(self.salesperson, managers=[self.manager])
        order = _FakeSaleOrder(
            env=env_sp, name="S00107", company_id=self.company, partner_id=partner, amount_total=2_000_000
        )
        order.action_confirm()
        order.env = _FakeEnv(self.manager, managers=[self.manager])
        order.action_pl_credit_reject()
        self.assertEqual(order.state, "cancel")
        self.assertEqual(order.pl_credit_state, "rejected")
        self.assertTrue(order.activity_ids[0].done)


if __name__ == "__main__":
    unittest.main()
