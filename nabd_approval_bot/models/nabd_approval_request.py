# -*- coding: utf-8 -*-
import logging

from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class NabdApprovalRequest(models.Model):
    _name = 'nabd.approval.request'
    _description = 'Nabd Approval Request'
    _order = 'request_date desc, id desc'
    _rec_name = 'name'

    name = fields.Char('Reference', default='New', copy=False, readonly=True)
    approver_id = fields.Many2one('res.users', 'Approver', required=True, index=True,
                                  default=lambda self: self.env.user)
    requested_by_id = fields.Many2one('res.users', 'Requested By', required=True, index=True,
                                      default=lambda self: self.env.user)
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company, required=True)
    res_model = fields.Char('Record Model', required=True)
    res_id = fields.Integer('Record ID', required=True)
    record_name = fields.Char('Record')
    field_name = fields.Char('Field to change', help="Technical name of the field, e.g. discount.")
    field_label = fields.Char('Field Label', readonly=True)
    old_value = fields.Char('Current Value', readonly=True)
    new_value = fields.Char('Requested Value')
    reason = fields.Text('Reason')
    state = fields.Selection([
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('cancelled', 'Cancelled'),
    ], default='pending', required=True, index=True)
    request_date = fields.Datetime('Requested On', default=fields.Datetime.now, required=True)
    decision_date = fields.Datetime('Decided On', readonly=True)
    decided_by_id = fields.Many2one('res.users', 'Decided By', readonly=True)
    decision_note = fields.Text('Decision Note', readonly=True)
    message_id = fields.Many2one('nabd.message', 'Discuss Message', readonly=True, ondelete='set null')
    reminder_count = fields.Integer('Reminders', readonly=True, default=0)
    last_reminder = fields.Datetime('Last Reminder', readonly=True)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('name', 'New') == 'New':
                vals['name'] = self.env['ir.sequence'].next_by_code('nabd.approval.request') or 'New'
        return super().create(vals_list)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _nabd_target(self):
        self.ensure_one()
        if self.res_model and self.res_model in self.env:
            return self.env[self.res_model].browse(self.res_id).exists()
        return self.browse()

    def _nabd_cast_value(self, field, value):
        """Convert the text typed in the request into a value the field accepts."""
        if value in (None, '', False):
            return False
        if field.type == 'integer':
            return int(float(value))
        if field.type in ('float', 'monetary'):
            return float(value)
        if field.type == 'boolean':
            return str(value).lower() in ('1', 'true', 'yes', 'y', 'on')
        if field.type == 'date':
            return fields.Date.to_date(value)
        if field.type == 'datetime':
            return fields.Datetime.to_datetime(value)
        if field.type == 'many2one':
            try:
                return int(value)
            except (TypeError, ValueError):
                record = self.env[field.comodel_name].search([('display_name', 'ilike', value)], limit=1)
                if not record:
                    raise UserError(_("No %(model)s found for '%(value)s'.")
                                    % {'model': field.comodel_name, 'value': value})
                return record.id
        if field.type == 'selection':
            keys = [key for key, _label in (field.selection or [])]
            if value not in keys:
                raise UserError(_("'%s' is not an allowed value.") % value)
            return value
        return value

    def _nabd_apply_change(self):
        """Write the requested value on the record, with the rights of the approver."""
        self.ensure_one()
        record = self._nabd_target()
        if not record:
            raise UserError(_("The record %s no longer exists.") % (self.record_name or ''))
        if not self.field_name:
            return False
        field = record._fields.get(self.field_name)
        if not field:
            raise UserError(_("The field '%s' does not exist anymore.") % self.field_name)
        if field.readonly:
            raise UserError(_("The field '%s' cannot be changed.") % self.field_name)
        value = self._nabd_cast_value(field, self.new_value)
        record.write({self.field_name: value})
        self._nabd_log_on_record(record,
            _('%(field)s changed from "%(old)s" to "%(new)s" after the approval %(ref)s of %(approver)s.')
            % {'field': self.field_label or self.field_name,
               'old': self.old_value or '',
               'new': self.new_value or '',
               'ref': self.name,
               'approver': self.env.user.name})
        return True

    def _nabd_log_on_record(self, record, text):
        """Write a note in the chatter of the record, when it has one."""
        if record and hasattr(record, 'message_post'):
            record.message_post(body=Markup('<p>%s</p>') % escape(text), subtype_xmlid='mail.mt_note')

    def _nabd_notify_requester(self, text):
        self.ensure_one()
        if not self.requested_by_id:
            return
        self.env['nabd.message'].sudo().nabd_send(
            self.requested_by_id,
            _('Approval %(ref)s: %(state)s') % {'ref': self.name, 'state': self.state},
            body=Markup('<p>%s</p>') % escape(text),
            record=self,
            bot_code='approval',
        )

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------
    def nabd_action_approve(self, action):
        self.ensure_one()
        if self.state != 'pending':
            raise UserError(_("This request is already %s.") % self.state)
        self._nabd_apply_change()
        self.write({
            'state': 'approved',
            'decision_date': fields.Datetime.now(),
            'decided_by_id': self.env.user.id,
            'decision_note': _('Approved from Discuss.'),
        })
        self._nabd_notify_requester(
            _('%(approver)s approved %(ref)s: %(field)s is now "%(value)s".')
            % {'approver': self.env.user.name, 'ref': self.name,
               'field': self.field_label or self.field_name or _('the change'),
               'value': self.new_value or ''})
        return {
            'title': _('Approved'),
            'html': True,
            'body': str(Markup('<p>Approval <b>%s</b> is done, the record has been updated.</p>')
                        % escape(self.name)),
        }

    def nabd_action_reject(self, action):
        self.ensure_one()
        if self.state != 'pending':
            raise UserError(_("This request is already %s.") % self.state)
        self.write({
            'state': 'rejected',
            'decision_date': fields.Datetime.now(),
            'decided_by_id': self.env.user.id,
            'decision_note': _('Rejected from Discuss.'),
        })
        record = self._nabd_target()
        if record:
            self._nabd_log_on_record(record,
                _('Approval %(ref)s rejected by %(approver)s.')
                % {'ref': self.name, 'approver': self.env.user.name})
        self._nabd_notify_requester(
            _('%(approver)s rejected %(ref)s. Nothing was changed.')
            % {'approver': self.env.user.name, 'ref': self.name})
        return {
            'title': _('Rejected'),
            'html': True,
            'body': str(Markup('<p>Approval <b>%s</b> was rejected, nothing was changed.</p>')
                        % escape(self.name)),
        }
