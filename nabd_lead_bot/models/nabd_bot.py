# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields, models, _


class NabdBot(models.Model):
    _inherit = 'nabd.bot'

    def _nabd_run_lead(self):
        if not self._nabd_param('nabd_lead.enabled', True, bool):
            return _('Disabled in the settings.')
        days = self._nabd_param('nabd_lead.days', 5, int)
        limit = self._nabd_param('nabd_lead.limit', 20, int)
        now = fields.Datetime.now()
        quiet_since = now - timedelta(days=days)
        leads = self.env['crm.lead'].search([
            ('type', '=', 'opportunity'),
            ('active', '=', True),
            ('user_id', '!=', False),
            ('probability', '<', 100),
            ('date_last_stage_update', '<=', quiet_since),
            ('activity_date_deadline', '=', False),
            '|', ('nabd_snooze_until', '=', False), ('nabd_snooze_until', '<=', now),
            '|', ('nabd_last_nudge', '=', False), ('nabd_last_nudge', '<=', quiet_since),
        ], order='expected_revenue desc', limit=limit)
        count = 0
        for lead in leads:
            self._nabd_lead_nudge(lead)
            count += 1
        if not count:
            return _('No quiet opportunity to report.')
        return _('%s opportunity(ies) nudged.') % count

    def _nabd_lead_nudge(self, lead):
        user = lead.user_id
        days_quiet = lead._nabd_days_quiet()
        flow = self.env['nabd.flow']._nabd_get_or_create(
            'lead.followup', user=user, record=lead, vals={'state': 'nudged'})
        flow.nabd_transition('nudged', next_step_at=False, data={'last_nudge': str(fields.Datetime.now())})
        bot = self
        message = self._nabd_notify(
            user,
            _('Quiet opportunity: %s') % lead.name,
            template='nabd_lead_bot.nudge_body',
            template_values={
                'lead': lead,
                'days': days_quiet,
                'suggestion': self._nabd_lead_suggestion(lead),
                'flow': flow,
            },
            actions=[
                {'label': _('Log follow-up'), 'method': 'nabd_action_log_followup',
                 'record': lead, 'style': 'primary'},
                {'label': _('Snooze %s days') % self._nabd_param('nabd_lead.snooze_days', 3, int),
                 'method': 'nabd_action_snooze', 'record': lead, 'style': 'secondary'},
                {'label': _('Open opportunity'), 'kind': 'url', 'confirm': False,
                 'url': bot._nabd_record_url(lead)},
            ],
            send_now=True,
            flow=flow,
        )
        lead.write({
            'nabd_last_nudge': fields.Datetime.now(),
            'nabd_nudge_count': lead.nabd_nudge_count + 1,
        })
        return message

    def _nabd_lead_suggestion(self, lead):
        """A short follow-up text the salesperson can copy."""
        customer = lead.partner_id.name or lead.contact_name or lead.name
        stage = lead.stage_id.name or ''
        return _(
            "Hello %(customer)s, I wanted to follow up on %(topic)s. "
            "We are still at the \"%(stage)s\" step on our side and I would be glad to answer "
            "your questions or adjust the proposal. Would a short call this week work for you?"
        ) % {'customer': customer, 'topic': lead.name, 'stage': stage}
