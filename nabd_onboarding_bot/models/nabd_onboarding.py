# -*- coding: utf-8 -*-
from datetime import datetime, time, timedelta

import pytz
from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError


class NabdOnboardingPlan(models.Model):
    _name = 'nabd.onboarding.plan'
    _description = 'Onboarding Plan'
    _order = 'sequence, name'

    name = fields.Char('Name', required=True, translate=True)
    sequence = fields.Integer(default=10)
    description = fields.Text('Description', translate=True)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company)
    line_ids = fields.One2many('nabd.onboarding.plan.line', 'plan_id', 'Steps', copy=True)
    line_count = fields.Integer(compute='_compute_line_count')

    @api.depends('line_ids')
    def _compute_line_count(self):
        for plan in self:
            plan.line_count = len(plan.line_ids)


class NabdOnboardingPlanLine(models.Model):
    _name = 'nabd.onboarding.plan.line'
    _description = 'Onboarding Plan Step'
    _order = 'day, sequence, id'

    plan_id = fields.Many2one('nabd.onboarding.plan', 'Plan', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    day = fields.Integer('Day', default=1, required=True, help="Day of the onboarding, day 1 is the first day.")
    name = fields.Char('Task', required=True, translate=True)
    description = fields.Text('Details', translate=True)
    requires_confirmation = fields.Boolean('Ask for a confirmation', default=True)


class NabdOnboarding(models.Model):
    _name = 'nabd.onboarding'
    _description = 'Employee Onboarding'
    _order = 'start_date desc, id desc'

    name = fields.Char('Reference', compute='_compute_name', store=True)
    employee_id = fields.Many2one('hr.employee', 'Employee', required=True, index=True, ondelete='cascade')
    user_id = fields.Many2one('res.users', 'Employee User', related='employee_id.user_id', store=True)
    plan_id = fields.Many2one('nabd.onboarding.plan', 'Plan', required=True)
    start_date = fields.Date('Start Date', required=True, default=fields.Date.context_today)
    state = fields.Selection([
        ('running', 'Running'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], default='running', required=True, index=True)
    step_ids = fields.One2many('nabd.onboarding.step', 'onboarding_id', 'Steps')
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company)
    progress = fields.Float('Progress', compute='_compute_progress')
    done_count = fields.Integer(compute='_compute_progress')
    step_count = fields.Integer(compute='_compute_progress')

    @api.depends('employee_id', 'plan_id')
    def _compute_name(self):
        for onboarding in self:
            onboarding.name = '%s - %s' % (onboarding.employee_id.name or '', onboarding.plan_id.name or '')

    @api.depends('step_ids.state')
    def _compute_progress(self):
        for onboarding in self:
            total = len(onboarding.step_ids)
            done = len(onboarding.step_ids.filtered(lambda step: step.state in ('confirmed', 'skipped')))
            onboarding.step_count = total
            onboarding.done_count = done
            onboarding.progress = (100.0 * done / total) if total else 0.0

    # ------------------------------------------------------------------
    def _nabd_local_to_utc(self, day_date, hour):
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        local = tz.localize(datetime.combine(day_date, time(int(hour), int(round((hour % 1) * 60)))))
        return local.astimezone(pytz.utc).replace(tzinfo=None)

    @api.model
    def _nabd_start(self, employee, plan, start_date=None):
        """Create the onboarding and its day-by-day steps."""
        start_date = start_date or fields.Date.context_today(self)
        hour = self.env['nabd.bot']._nabd_param('nabd_onboarding.hour', 9.0, float)
        onboarding = self.create({
            'employee_id': employee.id,
            'plan_id': plan.id,
            'start_date': start_date,
            'company_id': employee.company_id.id or self.env.company.id,
        })
        for line in plan.line_ids:
            day_date = start_date + timedelta(days=max(line.day - 1, 0))
            self.env['nabd.onboarding.step'].create({
                'onboarding_id': onboarding.id,
                'line_id': line.id,
                'name': line.name,
                'description': line.description,
                'day': line.day,
                'sequence': line.sequence,
                'scheduled_at': self._nabd_local_to_utc(day_date, hour),
                'requires_confirmation': line.requires_confirmation,
            })
        return onboarding

    def action_cancel(self):
        self.write({'state': 'cancelled'})
        self.step_ids.filtered(lambda step: step.state in ('pending', 'sent')).write({'state': 'skipped'})
        return True

    def action_restart(self):
        for onboarding in self:
            onboarding.write({'state': 'running'})
            onboarding.step_ids.write({'state': 'pending', 'sent_at': False, 'confirmed_at': False})
        return True


class NabdOnboardingStep(models.Model):
    _name = 'nabd.onboarding.step'
    _description = 'Onboarding Step'
    _order = 'scheduled_at, sequence, id'

    onboarding_id = fields.Many2one('nabd.onboarding', 'Onboarding', required=True, ondelete='cascade', index=True)
    employee_id = fields.Many2one('hr.employee', related='onboarding_id.employee_id', store=True)
    user_id = fields.Many2one('res.users', related='onboarding_id.user_id', store=True)
    line_id = fields.Many2one('nabd.onboarding.plan.line', 'Plan Step', ondelete='set null')
    sequence = fields.Integer(default=10)
    day = fields.Integer('Day', default=1)
    name = fields.Char('Task', required=True)
    description = fields.Text('Details')
    requires_confirmation = fields.Boolean('Ask for a confirmation', default=True)
    scheduled_at = fields.Datetime('Scheduled At', required=True, index=True)
    state = fields.Selection([
        ('pending', 'Pending'),
        ('sent', 'Sent'),
        ('confirmed', 'Confirmed'),
        ('skipped', 'Skipped'),
    ], default='pending', required=True, index=True)
    sent_at = fields.Datetime('Sent At', readonly=True)
    confirmed_at = fields.Datetime('Confirmed At', readonly=True)
    reminder_count = fields.Integer('Reminders', readonly=True, default=0)
    last_reminder = fields.Datetime('Last Reminder', readonly=True)
    message_id = fields.Many2one('nabd.message', 'Last Discuss Message', readonly=True, ondelete='set null')

    def nabd_action_confirm(self, action):
        self.ensure_one()
        if self.state == 'confirmed':
            raise UserError(_("This step is already confirmed."))
        if self.user_id and self.user_id != self.env.user \
                and not self.env.user.has_group('nabd_bot.group_nabd_manager'):
            raise AccessError(_("This step belongs to %s.") % self.user_id.name)
        self.sudo().write({'state': 'confirmed', 'confirmed_at': fields.Datetime.now()})
        onboarding = self.onboarding_id.sudo()
        bot = self.env['nabd.bot']._nabd_get('onboarding')
        remaining = onboarding.step_ids.filtered(lambda step: step.state in ('pending', 'sent'))
        if not remaining and onboarding.state == 'running':
            onboarding.sudo().write({'state': 'done'})
            bot._nabd_onboarding_finished(onboarding)
        return {
            'title': _('Step confirmed'),
            'html': True,
            'body': str(Markup('<p><b>%s</b> is done. %s of %s steps confirmed.</p>')
                        % (escape(self.name), onboarding.done_count, onboarding.step_count)),
        }
