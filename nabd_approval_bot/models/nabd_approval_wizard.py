# -*- coding: utf-8 -*-
from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import UserError


class NabdApprovalWizard(models.TransientModel):
    _name = 'nabd.approval.wizard'
    _description = 'Request an approval'

    res_model = fields.Char('Model', required=True)
    res_id = fields.Integer('Record ID', required=True)
    record_name = fields.Char('Record', readonly=True)
    approver_id = fields.Many2one(
        'res.users', 'Approver', required=True,
        default=lambda self: self.env['nabd.bot']._nabd_param_m2o('nabd_approval.default_approver_id', 'res.users')
        or self.env.user)
    field_name = fields.Char('Field', required=True, help="Technical name of the field to change, e.g. discount.")
    field_label = fields.Char('Field Label', readonly=True)
    old_value = fields.Char('Current Value', readonly=True)
    new_value = fields.Char('New Value', required=True)
    reason = fields.Text('Reason')

    @api.model
    def default_get(self, fields_list):
        values = super().default_get(fields_list)
        if values.get('res_model') and values.get('res_id'):
            record = self.env[values['res_model']].browse(values['res_id']).exists()
            if record:
                values['record_name'] = record.display_name
        return values

    @api.onchange('field_name')
    def _onchange_field_name(self):
        self.field_label = False
        self.old_value = False
        record = self.env[self.res_model].browse(self.res_id).exists() if self.res_model else None
        field = record and record._fields.get(self.field_name)
        if field:
            self.field_label = field.string
            value = record[self.field_name]
            if field.type == 'many2one':
                self.old_value = value.display_name or ''
            elif value is False:
                self.old_value = ''
            else:
                self.old_value = str(value)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('res_model') and vals.get('res_id') and not vals.get('record_name'):
                record = self.env[vals['res_model']].browse(vals['res_id']).exists()
                if record:
                    vals['record_name'] = record.display_name
        return super().create(vals_list)

    def action_request(self):
        self.ensure_one()
        record = self.env[self.res_model].browse(self.res_id).exists()
        if not record:
            raise UserError(_("The record does not exist anymore."))
        field = record._fields.get(self.field_name)
        if not field:
            raise UserError(_("The record %(record)s has no field '%(field)s'.")
                            % {'record': record.display_name, 'field': self.field_name})
        if field.readonly:
            raise UserError(_("The field '%s' cannot be changed.") % self.field_name)
        current = record[self.field_name]
        if field.type == 'many2one':
            old_value = current.display_name or ''
        else:
            old_value = '' if current is False else str(current)
        request = self.env['nabd.approval.request'].create({
            'approver_id': self.approver_id.id,
            'requested_by_id': self.env.user.id,
            'res_model': self.res_model,
            'res_id': self.res_id,
            'record_name': record.display_name,
            'field_name': self.field_name,
            'field_label': field.string,
            'old_value': old_value,
            'new_value': self.new_value,
            'reason': self.reason,
            'company_id': self.env.company.id,
        })
        bot = self.env['nabd.bot']._nabd_get('approval')
        message = bot._nabd_notify(
            request.approver_id,
            _('Approval needed: %s') % request.name,
            template='nabd_approval_bot.approval_body',
            template_values={'approval': request, 'record': record},
            actions=[
                {'label': _('Approve'), 'method': 'nabd_action_approve',
                 'record': request, 'style': 'primary'},
                {'label': _('Reject'), 'method': 'nabd_action_reject',
                 'record': request, 'style': 'danger'},
            ],
            send_now=True,
        )
        request.message_id = message
        request._nabd_log_on_record(record,
            _('Approval %(ref)s requested to %(approver)s: %(field)s -> "%(value)s".')
            % {'ref': request.name, 'approver': request.approver_id.name,
               'field': field.string, 'value': self.new_value})
        return {'type': 'ir.actions.act_window_close'}
