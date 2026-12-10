# -*- coding: utf-8 -*-
import logging
from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class NabdBot(models.Model):
    """Registry of the bots and their schedule.

    A feature module creates one record (``code`` = short name) and implements
    ``_nabd_run_<code>`` on this model. The base tick cron calls ``_nabd_run``
    for every bot that is due, so feature modules never need their own cron.
    """
    _name = 'nabd.bot'
    _description = 'Nabd Bot'
    _order = 'sequence, name'

    name = fields.Char('Name', required=True, translate=True)
    code = fields.Char('Code', required=True, index=True, help="Technical code, for instance 'invoice'.")
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    description = fields.Text('Description')
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company, required=True)
    schedule_type = fields.Selection([
        ('interval', 'Every N minutes'),
        ('daily', 'Once a day'),
    ], string='Schedule', default='interval', required=True)
    interval_minutes = fields.Integer('Interval (minutes)', default=60)
    daily_hour = fields.Float('Hour of the day', default=9.0,
                              help="Local time of the company, used when the schedule is daily.")
    last_run_at = fields.Datetime('Last Run', readonly=True)
    last_run_date = fields.Date('Last Run Day', readonly=True)
    last_run_note = fields.Text('Last Run Result', readonly=True)
    run_count = fields.Integer('Runs', readonly=True, default=0)

    _uniq_bot_code = models.Constraint('unique(code)', 'The bot code must be unique.')

    # ------------------------------------------------------------------
    # Helpers shared by every feature bot
    # ------------------------------------------------------------------
    @api.model
    def _nabd_get(self, code):
        bot = self.search([('code', '=', code)], limit=1)
        if not bot:
            raise UserError(_("The bot '%s' is not installed.") % code)
        return bot

    @api.model
    def _nabd_param(self, key, default=None, cast=str):
        """Read a global setting written by ``res.config.settings``."""
        value = self.env['ir.config_parameter'].sudo().get_param(key)
        if value in (None, False, ''):
            return default
        try:
            if cast is bool:
                return str(value) in ('True', 'true', '1')
            return cast(value)
        except (TypeError, ValueError):
            return default

    @api.model
    def _nabd_param_m2o(self, key, model):
        value = self._nabd_param(key)
        if not value:
            return self.env[model].browse()
        try:
            return self.env[model].browse(int(value)).exists()
        except (TypeError, ValueError):
            return self.env[model].browse()

    def _nabd_notify(self, user, subject, **kwargs):
        """Queue a Discuss message signed by this bot.

        The message itself is always created with the rights of the bot: a user
        clicking a button triggers business code, not the plumbing.
        """
        kwargs.setdefault('bot_code', self.code)
        return self.env['nabd.message'].sudo().nabd_send(user, subject, **kwargs)


    def _nabd_record_url(self, record):
        """Web URL of a record, used by the "Open ..." buttons."""
        record.ensure_one()
        action = {}
        try:
            action = record.get_formview_action()
        except Exception:  # noqa: BLE001 - a missing action must not break the bot
            action = {}
        if action.get('id'):
            return '/odoo/action-%s/%s' % (action['id'], record.id)
        return '/web#id=%s&model=%s&view_type=form' % (record.id, record._name)

    # ------------------------------------------------------------------
    # Scheduling
    # ------------------------------------------------------------------
    def _nabd_is_due(self, now=None):
        self.ensure_one()
        now = now or fields.Datetime.now()
        if self.schedule_type == 'daily':
            local = fields.Datetime.context_timestamp(self, now)
            today = local.date()
            if self.last_run_date == today:
                return False
            return (local.hour + local.minute / 60.0) >= self.daily_hour
        if not self.last_run_at:
            return True
        return self.last_run_at + timedelta(minutes=self.interval_minutes or 60) <= now

    def _nabd_run(self):
        """Dispatch to the feature implementation ``_nabd_run_<code>``."""
        self.ensure_one()
        handler = getattr(self, '_nabd_run_%s' % (self.code or '').replace('.', '_'), None)
        if not handler:
            raise UserError(_("The bot '%s' has no implementation.") % self.code)
        return handler()

    def _nabd_mark_run(self, note=None):
        self.write({
            'last_run_at': fields.Datetime.now(),
            'last_run_date': fields.Date.context_today(self),
            'last_run_note': note or False,
            'run_count': self.run_count + 1,
        })

    @api.model
    def _cron_tick(self):
        """Cron: run every bot that is due, one broken bot cannot stop the others."""
        if self._nabd_param('nabd.enabled', True, bool) is False:
            return
        now = fields.Datetime.now()
        for bot in self.search([('active', '=', True)]):
            if not bot._nabd_is_due(now):
                continue
            try:
                note = bot._nabd_run()
                bot._nabd_mark_run(note if isinstance(note, str) else None)
            except Exception as error:  # noqa: BLE001
                _logger.exception('Nabd: bot %s failed', bot.code)
                bot.write({'last_run_at': now, 'last_run_date': fields.Date.context_today(bot),
                           'last_run_note': 'Error: %s' % str(error)[:2000]})
        return True

    def action_run_now(self):
        """Manual run from the bot form (handy for testing)."""
        for bot in self:
            note = bot._nabd_run()
            bot._nabd_mark_run(note if isinstance(note, str) else None)
        return True

    def action_nabd_reset_schedule(self):
        self.write({'last_run_at': False, 'last_run_date': False, 'last_run_note': False})
        return True
