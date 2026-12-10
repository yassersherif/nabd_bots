# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_approval_enabled = fields.Boolean(
        'Approval bot', config_parameter='nabd_approval.enabled', default=True)
    nabd_approval_default_approver_id = fields.Many2one(
        'res.users', 'Default approver', config_parameter='nabd_approval.default_approver_id',
        help="Pre-filled in the approval request form.")
    nabd_approval_reminder_hours = fields.Integer(
        'Approval reminder after (hours)', config_parameter='nabd_approval.reminder_hours', default=24)
    nabd_approval_max_reminders = fields.Integer(
        'Approval maximum reminders', config_parameter='nabd_approval.max_reminders', default=2)

    def action_nabd_run_approval_now(self):
        bot = self.env['nabd.bot'].search([('code', '=', 'approval')], limit=1)
        note = bot._nabd_run()
        bot._nabd_mark_run(note if isinstance(note, str) else None)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Approval bot'),
                'message': note if isinstance(note, str) else _('Done'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
