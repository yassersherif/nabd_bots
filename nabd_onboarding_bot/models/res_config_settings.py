# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_onboarding_enabled = fields.Boolean(
        'Onboarding bot', config_parameter='nabd_onboarding.enabled', default=True)
    nabd_onboarding_default_plan_id = fields.Many2one(
        'nabd.onboarding.plan', 'Default plan', config_parameter='nabd_onboarding.default_plan_id',
        help="Started automatically when an employee is created.")
    nabd_onboarding_hr_user_id = fields.Many2one(
        'res.users', 'HR contact', config_parameter='nabd_onboarding.hr_user_id',
        help="Told when an onboarding is complete.")
    nabd_onboarding_hour = fields.Float(
        'Delivery hour', config_parameter='nabd_onboarding.hour', default=9.0,
        help="Local time when the daily step is posted.")
    nabd_onboarding_reminder_hours = fields.Integer(
        'Onboarding reminder after (hours)', config_parameter='nabd_onboarding.reminder_hours', default=24)
    nabd_onboarding_max_reminders = fields.Integer(
        'Onboarding maximum reminders', config_parameter='nabd_onboarding.max_reminders', default=2)

    def action_nabd_run_onboarding_now(self):
        bot = self.env['nabd.bot'].search([('code', '=', 'onboarding')], limit=1)
        note = bot._nabd_run()
        bot._nabd_mark_run(note if isinstance(note, str) else None)
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Onboarding bot'),
                'message': note if isinstance(note, str) else _('Done'),
                'type': 'success',
                'sticky': False,
                'next': {'type': 'ir.actions.act_window_close'},
            },
        }
