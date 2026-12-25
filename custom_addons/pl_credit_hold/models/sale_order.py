from markupsafe import Markup

from odoo import _, fields, models
from odoo.exceptions import AccessError, UserError
from odoo.tools.misc import formatLang

from ..services import credit_check


class SaleOrder(models.Model):
    _inherit = "sale.order"

    pl_credit_state = fields.Selection(
        selection=[
            ("none", "None"),
            ("pending", "Pending Credit Approval"),
            ("approved", "Credit Approved"),
            ("rejected", "Credit Rejected"),
        ],
        string="Credit Approval",
        default="none",
        copy=False,
        readonly=True,
        tracking=True,
    )
    pl_credit_reason = fields.Text(
        string="Credit Hold Reason",
        copy=False,
        readonly=True,
        tracking=True,
    )

    def _pl_order_amount(self):
        """Order total in company currency (what this order adds to the customer's debt)."""
        self.ensure_one()
        order_sudo = self.sudo()
        return (order_sudo.amount_total or 0.0) / (order_sudo.currency_rate or 1.0)

    def _pl_evaluate_credit_hold(self, pending_amount=0.0):
        """Evaluate credit limit (a) and overdue invoices (b) on the commercial partner.

        Projected debt = posted receivable (partner.credit) + confirmed orders not yet invoiced
        (partner.credit_to_invoice) + pending_amount + this order. pending_amount is the total of orders of the
        same customer confirmed earlier in the same action_confirm call: they are not in credit_to_invoice yet
        because super().action_confirm() runs after every order has been evaluated.

        Uses sudo() to read accounting fields so salespeople without accounting
        permissions can confirm orders without triggering AccessError.
        """
        self.ensure_one()
        order = self.with_company(self.company_id)
        order_sudo = order.sudo()
        partner = order_sudo.partner_id.commercial_partner_id
        company = order_sudo.company_id
        today = fields.Date.context_today(order)

        if not partner:
            return credit_check.evaluate_credit_hold(
                use_credit_limit=False,
                credit_limit=0.0,
                current_credit=0.0,
                order_amount=0.0,
                invoices=(),
                today=today,
            )

        # Odoo 18: company.account_use_credit_limit enables credit limit checks.
        # partner.credit_limit is company-dependent and falls back to the company
        # default (account_default_credit_limit) when use_partner_credit_limit is False.
        use_credit_limit = bool(company.account_use_credit_limit)
        credit_limit = partner.credit_limit or 0.0
        current_credit = partner.credit or 0.0
        # Odoo (sale) sums amount_to_invoice of the customer's confirmed orders, only when the company uses
        # credit limits. A quotation is not in it, so this order is never counted twice; an order already
        # confirmed is taken out in case this method is called on it.
        credit_to_invoice = partner.credit_to_invoice or 0.0
        currency_rate = order_sudo.currency_rate or 1.0
        if order_sudo.state == "sale":
            credit_to_invoice -= (order_sudo.amount_to_invoice or 0.0) / currency_rate
        credit_to_invoice += pending_amount or 0.0
        order_amount = order._pl_order_amount()

        overdue_moves = self.env["account.move"].sudo().search(
            [
                ("company_id", "=", company.id),
                ("commercial_partner_id", "=", partner.id),
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
                ("payment_state", "not in", tuple(credit_check.EXCLUDED_PAYMENT_STATES)),
                ("invoice_date_due", "<", today),
            ],
            order="invoice_date_due asc, id asc",
        )
        overdue_items = [
            credit_check.OverdueInvoice(
                name=move.name or "",
                due_date=move.invoice_date_due,
                amount_residual=move.amount_residual_signed,
                move_type=move.move_type,
                state=move.state,
                payment_state=move.payment_state,
            )
            for move in overdue_moves
        ]

        rounding = company.currency_id.rounding if company.currency_id else credit_check.EPSILON
        return credit_check.evaluate_credit_hold(
            use_credit_limit=use_credit_limit,
            credit_limit=credit_limit,
            current_credit=current_credit,
            order_amount=order_amount,
            invoices=overdue_items,
            today=today,
            epsilon=(rounding / 2.0) if rounding else credit_check.EPSILON,
            credit_to_invoice=credit_to_invoice,
        )

    def _pl_format_credit_reason(self, evaluation):
        """Format a human-readable credit hold reason from a CreditHoldEvaluation."""
        self.ensure_one()
        currency = self.company_id.currency_id

        def fmt(amount):
            return formatLang(self.env, amount, currency_obj=currency)

        lines = []
        if evaluation.credit_limit.exceeded:
            cl = evaluation.credit_limit
            lines.append(
                _(
                    "Exceeds credit limit by %(excess)s (current debt %(credit)s + confirmed orders not yet "
                    "invoiced %(to_invoice)s + this order %(order)s = %(total)s > limit %(limit)s).",
                    excess=fmt(cl.excess_amount),
                    credit=fmt(cl.current_credit),
                    to_invoice=fmt(cl.credit_to_invoice),
                    order=fmt(cl.order_amount),
                    total=fmt(cl.projected_credit),
                    limit=fmt(cl.credit_limit),
                )
            )
        if evaluation.overdue.has_overdue:
            ov = evaluation.overdue
            inv_list = ", ".join(ov.invoice_names[:5])
            if len(ov.invoice_names) > 5:
                inv_list = "%s, ..." % inv_list
            if inv_list:
                lines.append(
                    _(
                        "Has %(count)s overdue invoice(s) totaling %(amount)s (%(invoices)s).",
                        count=ov.count,
                        amount=fmt(ov.total_amount),
                        invoices=inv_list,
                    )
                )
            else:
                lines.append(
                    _(
                        "Has %(count)s overdue invoice(s) totaling %(amount)s.",
                        count=ov.count,
                        amount=fmt(ov.total_amount),
                    )
                )
        return "\n".join(lines)

    def _pl_get_sale_managers(self):
        """Return active internal users in sales_team.group_sale_manager for this order's company."""
        self.ensure_one()
        group = self.env.ref("sales_team.group_sale_manager", raise_if_not_found=False)
        if not group:
            return self.env["res.users"]
        company = self.company_id
        return group.sudo().users.filtered(
            lambda u: u.active and not u.share and (not company or company in u.company_ids)
        )

    def _pl_format_chatter_body(self, header, reason=None):
        if not reason:
            return Markup("<p>%s</p>") % header
        reason_lines = Markup("<br/>").join(reason.splitlines())
        return Markup("<p>%s</p><p>%s</p>") % (header, reason_lines)

    def _pl_put_on_credit_hold(self, reason):
        """Mark order pending credit approval, log chatter note, and schedule manager To-Do activities."""
        self.ensure_one()
        self.write(
            {
                "pl_credit_state": "pending",
                "pl_credit_reason": reason,
            }
        )
        self.message_post(
            body=self._pl_format_chatter_body(
                _("Order placed on credit hold pending Sales Manager approval:"),
                reason,
            ),
            subtype_xmlid="mail.mt_note",
        )
        managers = self._pl_get_sale_managers()
        existing_user_ids = set(
            self.sudo().activity_ids.filtered("pl_credit_hold").mapped("user_id").ids
        )
        summary = _("Credit Approval Required")
        note = self._pl_format_chatter_body(
            _(
                "Order %(order)s for %(partner)s requires credit approval:",
                order=self.name,
                partner=self.partner_id.commercial_partner_id.display_name,
            ),
            reason,
        )
        for manager in managers:
            if manager.id in existing_user_ids:
                continue
            self.sudo().activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=manager.id,
                summary=summary,
                note=note,
                pl_credit_hold=True,
            )

    def _pl_close_credit_activities(self, feedback=None):
        """Mark all open pl_credit_hold To-Do activities on these orders as done."""
        activities = self.sudo().activity_ids.filtered("pl_credit_hold")
        if activities:
            activities.action_feedback(feedback=feedback)

    def _pl_credit_hold_notification(self, held_orders, confirmed_orders=None):
        """Build a client display_notification action informing the user about held orders."""
        held_names = ", ".join(held_orders.mapped("name"))
        if len(held_orders) == 1:
            message = _(
                "Order %(order)s has been placed on credit hold pending Sales Manager approval.\n%(reason)s",
                order=held_orders.name,
                reason=held_orders.pl_credit_reason or "",
            )
        elif confirmed_orders:
            message = _(
                "%(held_count)s order(s) placed on credit hold pending Sales Manager approval (%(held)s). "
                "%(confirmed_count)s order(s) confirmed.",
                held_count=len(held_orders),
                held=held_names,
                confirmed_count=len(confirmed_orders),
            )
        else:
            message = _(
                "%(held_count)s order(s) placed on credit hold pending Sales Manager approval (%(held)s).",
                held_count=len(held_orders),
                held=held_names,
            )
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": _("Credit Approval Required"),
                "message": message,
                "type": "warning",
                "sticky": True,
                "next": {"type": "ir.actions.client", "tag": "soft_reload"},
            },
        }

    def action_confirm(self):
        if not self:
            return True

        is_manager = self.env.user.has_group("sales_team.group_sale_manager")
        to_confirm = self.env["sale.order"]
        held = self.env["sale.order"]
        manager_bypass_notes = []
        # Commercial partner id -> total of this call's orders already accepted for confirmation.
        pending = {}

        def accept(order):
            key = order.partner_id.commercial_partner_id.id
            pending[key] = pending.get(key, 0.0) + order._pl_order_amount()

        for order in self:
            if order.state not in ("draft", "sent"):
                to_confirm |= order
                continue
            if order.pl_credit_state == "approved":
                to_confirm |= order
                accept(order)
                continue

            evaluation = order._pl_evaluate_credit_hold(
                pending_amount=pending.get(order.partner_id.commercial_partner_id.id, 0.0)
            )
            if not evaluation.blocked:
                if order.pl_credit_state == "pending":
                    order.write({"pl_credit_state": "none", "pl_credit_reason": False})
                    order._pl_close_credit_activities(
                        feedback=_("Credit hold condition cleared before confirmation.")
                    )
                to_confirm |= order
                accept(order)
                continue

            reason = order._pl_format_credit_reason(evaluation)
            if is_manager:
                to_confirm |= order
                accept(order)
                manager_bypass_notes.append((order, reason))
            else:
                order._pl_put_on_credit_hold(reason)
                held |= order

        res = True
        if to_confirm:
            res = super(SaleOrder, to_confirm).action_confirm()
            for order, reason in manager_bypass_notes:
                if order.pl_credit_state == "pending":
                    order.write({"pl_credit_state": "approved"})
                    order._pl_close_credit_activities(
                        feedback=_("Confirmed directly by Sales Manager.")
                    )
                order.message_post(
                    body=self._pl_format_chatter_body(
                        _(
                            "Order confirmed directly by Sales Manager %(user)s despite credit hold condition:",
                            user=self.env.user.name,
                        ),
                        reason,
                    ),
                    subtype_xmlid="mail.mt_note",
                )

        if held:
            return self._pl_credit_hold_notification(held, confirmed_orders=to_confirm)
        return res

    def _pl_check_manager_pending(self):
        if not self.env.user.has_group("sales_team.group_sale_manager"):
            raise AccessError(_("Only Sales Managers can approve or reject credit holds."))
        invalid = self.filtered(
            lambda o: o.pl_credit_state != "pending" or o.state not in ("draft", "sent")
        )
        if invalid:
            raise UserError(
                _("Only quotations pending credit approval can be approved or rejected.")
            )

    def action_pl_credit_approve(self):
        """Approve credit hold (Sales Manager only), close To-Do activities, and confirm order."""
        self._pl_check_manager_pending()
        self.write({"pl_credit_state": "approved"})
        feedback = _("Credit hold approved by %s.", self.env.user.name)
        for order in self:
            order.message_post(
                body=self._pl_format_chatter_body(
                    _("Credit hold approved by Sales Manager %s.", self.env.user.name)
                ),
                subtype_xmlid="mail.mt_note",
            )
            order._pl_close_credit_activities(feedback=feedback)
        return self.action_confirm()

    def action_pl_credit_reject(self):
        """Reject credit hold (Sales Manager only), close To-Do activities, and cancel order."""
        self._pl_check_manager_pending()
        self.write({"pl_credit_state": "rejected"})
        feedback = _("Credit hold rejected by %s.", self.env.user.name)
        for order in self:
            order.message_post(
                body=self._pl_format_chatter_body(
                    _("Credit hold rejected by Sales Manager %s.", self.env.user.name)
                ),
                subtype_xmlid="mail.mt_note",
            )
            order._pl_close_credit_activities(feedback=feedback)
        return self.with_context(disable_cancel_warning=True).action_cancel()

    def _action_cancel(self):
        res = super()._action_cancel()
        for order in self:
            order._pl_close_credit_activities(feedback=_("Order cancelled."))
        return res

    def action_draft(self):
        res = super().action_draft()
        self.write({"pl_credit_state": "none", "pl_credit_reason": False})
        return res
