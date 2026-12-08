from odoo import fields, models


class MailActivity(models.Model):
    _inherit = "mail.activity"

    pl_credit_hold = fields.Boolean(
        string="Credit Hold Approval",
        default=False,
        index=True,
        help="Marks To-Do activities created by pl_credit_hold so they can be deduplicated and closed on approval or rejection.",
    )
