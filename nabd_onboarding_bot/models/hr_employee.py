# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    nabd_onboarding_ids = fields.One2many('nabd.onboarding', 'employee_id', 'Onboardings')
    nabd_onboarding_count = fields.Integer(compute='_compute_nabd_onboarding_count')

    @api.depends('nabd_onboarding_ids')
    def _compute_nabd_onboarding_count(self):
        for employee in self:
            employee.nabd_onboarding_count = len(employee.nabd_onboarding_ids)

    @api.model_create_multi
    def create(self, vals_list):
        employees = super().create(vals_list)
        plan = self.env['nabd.bot']._nabd_param_m2o('nabd_onboarding.default_plan_id', 'nabd.onboarding.plan')
        if not plan:
            return employees
        for employee in employees:
            if employee.nabd_onboarding_ids:
                continue
            self.env['nabd.onboarding']._nabd_start(employee, plan)
        return employees

    def action_nabd_start_onboarding(self):
        """Manual start from the employee form."""
        plan = self.env['nabd.bot']._nabd_param_m2o('nabd_onboarding.default_plan_id', 'nabd.onboarding.plan')
        if not plan:
            plan = self.env['nabd.onboarding.plan'].search([], limit=1)
        for employee in self:
            self.env['nabd.onboarding']._nabd_start(employee, plan)
        return True
