# -*- coding: utf-8 -*-
from odoo import api, fields, models, _


class NabdFlow(models.Model):
    """A small state machine, either per user or per record.

    A flow keeps the current ``state`` of a process (for instance the follow-up
    of a lead, or the onboarding of one employee) plus a free ``data`` payload
    that the feature module can use to store whatever it needs.
    """
    _name = 'nabd.flow'
    _description = 'Nabd Flow (state machine)'
    _order = 'next_step_at asc, id desc'

    name = fields.Char('Name', required=True)
    flow_type = fields.Char('Flow Type', required=True, index=True,
                            help="Code given by the feature module, for instance 'lead.followup'.")
    state = fields.Char('State', required=True, default='new', index=True)
    step = fields.Integer('Step', default=0)
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company,
                                 required=True, index=True)
    user_id = fields.Many2one('res.users', 'Owner', required=True, index=True,
                              default=lambda self: self.env.user, ondelete='cascade')
    res_model = fields.Char('Record Model', default='', required=True)
    res_id = fields.Integer('Record ID', default=0, required=True)
    record_name = fields.Char('Record Name')
    data = fields.Json('Data')
    last_step_at = fields.Datetime('Last Transition', readonly=True)
    next_step_at = fields.Datetime('Next Step At', index=True,
                                   help="When the flow becomes due again (reminders, next onboarding day).")

    _uniq_flow = models.Constraint(
        'unique(flow_type, res_model, res_id, user_id)',
        'A flow of that type already exists for this record and this user.',
    )

    @api.model
    def _nabd_get_or_create(self, flow_type, user=None, record=None, vals=None):
        """Return the flow of ``flow_type`` for ``record``/``user``, creating it if needed."""
        user = user or self.env.user
        record = record if record is not None else self.browse()
        res_model = record._name if record else ''
        res_id = record.id if record else 0
        flow = self.search([
            ('flow_type', '=', flow_type),
            ('res_model', '=', res_model),
            ('res_id', '=', res_id),
            ('user_id', '=', user.id),
        ], limit=1)
        if flow:
            return flow
        values = {
            'name': '%s - %s' % (flow_type, record.display_name if record else user.name),
            'flow_type': flow_type,
            'res_model': res_model,
            'res_id': res_id,
            'record_name': record.display_name if record else False,
            'user_id': user.id,
        }
        values.update(vals or {})
        return self.create(values)

    def nabd_transition(self, state, next_step_at=None, data=None, step=None):
        """Move the flow to ``state`` and log the transition."""
        for flow in self:
            values = {'state': state, 'last_step_at': fields.Datetime.now()}
            if next_step_at is not False:
                values['next_step_at'] = next_step_at
            if step is not None:
                values['step'] = step
            if data is not None:
                merged = dict(flow.data or {})
                merged.update(data)
                values['data'] = merged
            flow.write(values)
        return self

    def nabd_reset(self):
        self.write({'state': 'new', 'step': 0, 'next_step_at': False, 'last_step_at': False})
