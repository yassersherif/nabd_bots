# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import fields, models, _


class NabdBot(models.Model):
    _inherit = 'nabd.bot'

    def _nabd_run_onboarding(self):
        if not self._nabd_param('nabd_onboarding.enabled', True, bool):
            return _('Disabled in the settings.')
        now = fields.Datetime.now()
        steps = self.env['nabd.onboarding.step'].search([
            ('state', '=', 'pending'),
            ('scheduled_at', '<=', now),
            ('onboarding_id.state', '=', 'running'),
        ], limit=50)
        sent = 0
        for step in steps:
            if self._nabd_onboarding_send(step):
                sent += 1
        reminded = self._nabd_onboarding_remind()
        return _('%(sent)s step(s) delivered, %(reminded)s reminder(s).') % {
            'sent': sent, 'reminded': reminded}

    def _nabd_onboarding_employee_user(self, step):
        user = step.user_id
        if not user and step.employee_id.work_contact_id:
            user = self.env['res.users'].search(
                [('partner_id', '=', step.employee_id.work_contact_id.id)], limit=1)
        return user

    def _nabd_onboarding_send(self, step):
        user = self._nabd_onboarding_employee_user(step)
        onboarding = step.onboarding_id
        if not user:
            # nobody to talk to: the step waits, the HR contact sees it in the list
            step.write({'state': 'skipped'})
            return False
        message = self._nabd_notify(
            user,
            _('Day %(day)s: %(task)s') % {'day': step.day, 'task': step.name},
            template='nabd_onboarding_bot.step_body',
            template_values={'step': step, 'onboarding': onboarding, 'employee': onboarding.employee_id},
            actions=[
                {'label': _('Confirm'), 'method': 'nabd_action_confirm', 'record': step, 'style': 'primary'},
            ],
            send_now=True,
            record=step,
        )
        step.write({'state': 'sent', 'sent_at': fields.Datetime.now(), 'message_id': message.id})
        return True

    def _nabd_onboarding_remind(self):
        hours = self._nabd_param('nabd_onboarding.reminder_hours', 24, int)
        max_reminders = self._nabd_param('nabd_onboarding.max_reminders', 2, int)
        limit = fields.Datetime.now() - timedelta(hours=hours)
        steps = self.env['nabd.onboarding.step'].search([
            ('state', '=', 'sent'),
            ('sent_at', '<=', limit),
            ('reminder_count', '<', max_reminders),
            ('onboarding_id.state', '=', 'running'),
            '|', ('last_reminder', '=', False), ('last_reminder', '<=', limit),
        ])
        count = 0
        for step in steps:
            user = self._nabd_onboarding_employee_user(step)
            if not user:
                continue
            message = self._nabd_notify(
                user,
                _('Reminder - day %(day)s: %(task)s') % {'day': step.day, 'task': step.name},
                template='nabd_onboarding_bot.step_body',
                template_values={'step': step, 'onboarding': step.onboarding_id,
                                 'employee': step.onboarding_id.employee_id, 'reminder': True},
                actions=[{'label': _('Confirm'), 'method': 'nabd_action_confirm',
                          'record': step, 'style': 'primary'}],
                send_now=True,
                record=step,
            )
            step.write({
                'reminder_count': step.reminder_count + 1,
                'last_reminder': fields.Datetime.now(),
                'message_id': message.id,
            })
            count += 1
        return count

    def _nabd_onboarding_finished(self, onboarding):
        """Tell the employee and the HR contact that the onboarding is over."""
        user = onboarding.user_id
        if user:
            self._nabd_notify(
                user,
                _('Onboarding complete'),
                template='nabd_onboarding_bot.finished_body',
                template_values={'onboarding': onboarding, 'employee': onboarding.employee_id},
                send_now=True,
                record=onboarding,
            )
        hr_user = self._nabd_param_m2o('nabd_onboarding.hr_user_id', 'res.users')
        if hr_user:
            self._nabd_notify(
                hr_user,
                _('Onboarding done: %s') % onboarding.employee_id.name,
                template='nabd_onboarding_bot.finished_body',
                template_values={'onboarding': onboarding, 'employee': onboarding.employee_id,
                                 'for_hr': True},
                send_now=True,
                record=onboarding,
            )
        return True
