# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields, models, _


class NabdBot(models.Model):
    _inherit = 'nabd.bot'

    def _nabd_run_approval(self):
        """Remind the approvers of the requests that are still pending."""
        if not self._nabd_param('nabd_approval.enabled', True, bool):
            return _('Disabled in the settings.')
        hours = self._nabd_param('nabd_approval.reminder_hours', 24, int)
        max_reminders = self._nabd_param('nabd_approval.max_reminders', 2, int)
        limit = fields.Datetime.now() - timedelta(hours=hours)
        requests = self.env['nabd.approval.request'].search([
            ('state', '=', 'pending'),
            ('request_date', '<=', limit),
            ('reminder_count', '<', max_reminders),
            '|', ('last_reminder', '=', False), ('last_reminder', '<=', limit),
        ])
        for request in requests:
            self._nabd_approval_remind(request)
        if not requests:
            return _('No pending approval to remind.')
        return _('%s approval reminder(s) sent.') % len(requests)

    def _nabd_approval_remind(self, request):
        message = self._nabd_notify(
            request.approver_id,
            _('Still waiting for you: %s') % request.name,
            template='nabd_approval_bot.approval_body',
            template_values={'approval': request, 'record': request._nabd_target(), 'reminder': True},
            actions=[
                {'label': _('Approve'), 'method': 'nabd_action_approve',
                 'record': request, 'style': 'primary'},
                {'label': _('Reject'), 'method': 'nabd_action_reject',
                 'record': request, 'style': 'danger'},
            ],
            send_now=True,
        )
        request.write({
            'reminder_count': request.reminder_count + 1,
            'last_reminder': fields.Datetime.now(),
            'message_id': message.id,
        })
        return message
