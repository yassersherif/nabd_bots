# -*- coding: utf-8 -*-
from odoo import api, fields, models


class NabdInvoiceLog(models.Model):
    """Journal of what the invoice bot did, one line per invoice and action."""
    _name = 'nabd.invoice.log'
    _description = 'Invoice Bot Log'
    _order = 'date desc, id desc'

    invoice_id = fields.Many2one('account.move', 'Invoice', required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one('res.partner', 'Customer', related='invoice_id.partner_id', store=True)
    company_id = fields.Many2one('res.company', 'Company', related='invoice_id.company_id', store=True)
    action = fields.Selection([
        ('digest', 'Added to a digest'),
        ('reminder', 'Payment reminder sent'),
        ('escalation', 'Escalated to the manager'),
        ('reviewed', 'Marked as reviewed'),
    ], string='Action', required=True, index=True)
    user_id = fields.Many2one('res.users', 'Done By', default=lambda self: self.env.user, required=True)
    date = fields.Datetime('Date', default=fields.Datetime.now, required=True, index=True)
    note = fields.Text('Note')
    mail_id = fields.Many2one('mail.mail', 'E-mail')
    message_id = fields.Many2one('nabd.message', 'Discuss Message', ondelete='set null')
