# -*- coding: utf-8 -*-
from odoo import api, fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_enabled = fields.Boolean(
        'Enable Nabd bots', config_parameter='nabd.enabled', default=True,
        help="Global switch. When off, no bot runs and no queued message is delivered.")
    nabd_dry_run = fields.Boolean(
        'Dry run', config_parameter='nabd.dry_run', default=False,
        help="Log the messages instead of posting them in Discuss.")
    nabd_batch_size = fields.Integer(
        'Messages per run', config_parameter='nabd.batch_size', default=50)
    nabd_quiet_hours_from = fields.Float(
        'Quiet hours from', config_parameter='nabd.quiet_from', default=22.0)
    nabd_quiet_hours_to = fields.Float(
        'Quiet hours to', config_parameter='nabd.quiet_to', default=7.0)
    nabd_bot_partner_id = fields.Many2one(
        'res.partner', 'Bot signature', config_parameter='nabd.bot_partner_id',
        default=lambda self: self.env.ref('nabd_bot.partner_nabd_bot', raise_if_not_found=False),
        help="The contact the bots post as in Discuss.")

    def action_nabd_open_bots(self):
        return self.env['ir.actions.act_window']._for_xml_id('nabd_bot.action_nabd_bot')
