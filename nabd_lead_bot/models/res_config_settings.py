# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_lead_enabled = fields.Boolean(
        'Lead follow-up bot', config_parameter='nabd_lead.enabled', default=True)
    nabd_lead_days = fields.Integer(
        'Quiet for (days)', config_parameter='nabd_lead.days', default=5,
        help="An opportunity with no stage change and no pending activity for that many days is reported.")
    nabd_lead_snooze_days = fields.Integer(
        'Snooze (days)', config_parameter='nabd_lead.snooze_days', default=3)
    nabd_lead_limit = fields.Integer(
        'Maximum leads per run', config_parameter='nabd_lead.limit', default=20)

    def action_nabd_run_lead_now(self):
        bot = self.env['nabd.bot'].search([('code', '=', 'lead')], limit=1)
        note = bot._nabd_run()
        bot._nabd_mark_run(note if isinstance(note, str) else None)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Lead bot'),
                'message': note if isinstance(note, str) else _('Done'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
