# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_invoice_enabled = fields.Boolean(
        'Invoice collections bot', config_parameter='nabd_invoice.enabled', default=True)
    nabd_invoice_days = fields.Integer(
        'Overdue by (days)', config_parameter='nabd_invoice.days', default=7,
        help="Only the invoices whose due date is older than this number of days are reported.")
    nabd_invoice_gap = fields.Integer(
        'Do not repeat before (days)', config_parameter='nabd_invoice.gap', default=3,
        help="An invoice already in a digest or reminded less than this number of days ago is skipped.")
    nabd_invoice_hour = fields.Float('Digest hour', default=9.0,
                                     help="Local time when the digest is posted (stored on the bot).")
    nabd_invoice_recipient_id = fields.Many2one(
        'res.users', 'Send the digest to', config_parameter='nabd_invoice.recipient_id',
        help="Leave empty to send it to the accountants (Accounting / Billing group) and, "
             "for a company without accountant, to the salesperson of the invoice.")
    nabd_invoice_manager_id = fields.Many2one(
        'res.users', 'Escalate to', config_parameter='nabd_invoice.manager_id',
        help="Leave empty to escalate to the accounting managers, then to the salesperson.")

    @api.model
    def get_values(self):
        values = super().get_values()
        bot = self.env['nabd.bot'].search([('code', '=', 'invoice')], limit=1)
        values['nabd_invoice_hour'] = bot.daily_hour if bot else 9.0
        return values

    def set_values(self):
        super().set_values()
        bot = self.env['nabd.bot'].search([('code', '=', 'invoice')], limit=1)
        if bot:
            bot.daily_hour = self.nabd_invoice_hour
            bot.schedule_type = 'daily'

    def action_nabd_run_invoice_now(self):
        bot = self.env['nabd.bot'].search([('code', '=', 'invoice')], limit=1)
        note = bot._nabd_run()
        bot._nabd_mark_run(note if isinstance(note, str) else None)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Invoice bot'),
                'message': note if isinstance(note, str) else _('Done'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
