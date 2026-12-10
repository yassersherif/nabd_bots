# -*- coding: utf-8 -*-
from datetime import timedelta

from markupsafe import Markup, escape

from odoo import fields, models, _


class CrmLead(models.Model):
    _inherit = 'crm.lead'

    nabd_last_nudge = fields.Datetime('Last Nabd Nudge', readonly=True, copy=False)
    nabd_nudge_count = fields.Integer('Nabd Nudges', readonly=True, copy=False, default=0)
    nabd_snooze_until = fields.Datetime('Nabd Snooze Until', copy=False,
                                        help="The lead bot leaves this opportunity alone until that date.")

    def _nabd_days_quiet(self):
        self.ensure_one()
        reference = self.date_last_stage_update or self.create_date
        return (fields.Datetime.now() - reference).days

    # ------------------------------------------------------------------
    # Buttons of the nudge message
    # ------------------------------------------------------------------
    def nabd_action_log_followup(self, action):
        self.ensure_one()
        activity_type = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        deadline = fields.Date.context_today(self) + timedelta(days=1)
        self.activity_schedule(
            activity_type_id=activity_type.id if activity_type else False,
            date_deadline=deadline,
            summary=_('Follow-up after a quiet period'),
            note=_('Scheduled by the Nabd lead bot.'),
            user_id=self.user_id.id or self.env.user.id,
        )
        note = _('Follow-up activity created for %s') % (self.user_id.name or self.env.user.name)
        self.message_post(body=Markup('<p>%s</p>') % escape(note), subtype_xmlid='mail.mt_note')
        self._nabd_close_flow('followup')
        return {
            'title': _('Follow-up logged'),
            'html': True,
            'body': str(Markup('<p>An activity is now planned on <b>%s</b> for %s.</p>')
                        % (escape(self.name), escape(deadline.strftime('%d %b %Y')))),
        }

    def nabd_action_snooze(self, action):
        self.ensure_one()
        days = self.env['nabd.bot']._nabd_param('nabd_lead.snooze_days', 3, int)
        until = fields.Datetime.now() + timedelta(days=days)
        self.write({'nabd_snooze_until': until})
        note = _('Snoozed for %s day(s)') % days
        self.message_post(body=Markup('<p>%s</p>') % escape(note), subtype_xmlid='mail.mt_note')
        self._nabd_close_flow('snoozed')
        return {
            'title': _('Snoozed'),
            'html': True,
            'body': str(Markup('<p><b>%s</b> is hidden from the bot until %s.</p>')
                        % (escape(self.name), escape(until.strftime('%d %b %Y')))),
        }

    def _nabd_close_flow(self, state):
        flow = self.env['nabd.flow'].sudo().search([
            ('flow_type', '=', 'lead.followup'),
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
        ])
        flow.nabd_transition(state, next_step_at=False)
        return flow
