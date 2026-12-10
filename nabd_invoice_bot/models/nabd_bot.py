# -*- coding: utf-8 -*-
from datetime import timedelta

from odoo import api, fields, models, _


class NabdBot(models.Model):
    _inherit = 'nabd.bot'

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _nabd_invoice_users_of_group(self, xmlid, company):
        group = self.env.ref(xmlid, raise_if_not_found=False)
        if not group:
            return self.env['res.users']
        return group.all_user_ids.filtered(
            lambda user: user.active and not user.share
            and (not user.company_ids or company in user.company_ids)
        ).sorted('id')

    def _nabd_invoice_recipients(self, invoice):
        """Configured user, else the accountants, else the salesperson of the invoice."""
        user = self._nabd_param_m2o('nabd_invoice.recipient_id', 'res.users')
        if user:
            return user
        users = self._nabd_invoice_users_of_group('account.group_account_invoice', invoice.company_id)
        if users:
            return users
        return invoice.invoice_user_id or invoice.create_uid

    def _nabd_invoice_manager(self, invoice):
        user = self._nabd_param_m2o('nabd_invoice.manager_id', 'res.users')
        if user:
            return user
        users = self._nabd_invoice_users_of_group('account.group_account_manager', invoice.company_id)
        return users[:1] or invoice.invoice_user_id or self.env.ref('base.user_admin')

    def _nabd_invoice_is_due(self, invoice, gap_days):
        """Skip an invoice that was already put in a digest or reminded recently."""
        limit = fields.Datetime.now() - timedelta(days=gap_days)
        log = self.env['nabd.invoice.log'].search([
            ('invoice_id', '=', invoice.id),
            ('action', 'in', ('digest', 'reminder')),
            ('date', '>=', limit),
        ], limit=1)
        return not log

    # ------------------------------------------------------------------
    # The bot itself
    # ------------------------------------------------------------------
    def _nabd_run_invoice(self):
        if not self._nabd_param('nabd_invoice.enabled', True, bool):
            return _('Disabled in the settings.')
        days = self._nabd_param('nabd_invoice.days', 7, int)
        gap = self._nabd_param('nabd_invoice.gap', 3, int)
        today = fields.Date.context_today(self)
        deadline = today - timedelta(days=days)
        invoices = self.env['account.move'].search([
            ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'),
            ('payment_state', 'in', ('not_paid', 'partial')),
            ('invoice_date_due', '!=', False),
            ('invoice_date_due', '<=', deadline),
            ('company_id', '=', self.company_id.id),
        ], order='invoice_date_due, name')
        invoices = invoices.filtered(lambda invoice: self._nabd_invoice_is_due(invoice, gap))
        if not invoices:
            return _('No overdue invoice to report.')

        groups = {}
        for invoice in invoices:
            for user in self._nabd_invoice_recipients(invoice):
                groups.setdefault(user, self.env['account.move'])
                groups[user] |= invoice

        for user, moves in groups.items():
            self._nabd_invoice_post_digest(user, moves, days)
        return _('%s overdue invoice(s) sent to %s recipient(s).') % (len(invoices), len(groups))

    def _nabd_invoice_post_digest(self, user, invoices, days):
        today = fields.Date.context_today(self)
        currency = invoices[0].currency_id
        message = self.env['nabd.message'].nabd_create(
            user,
            _('Overdue invoices: %s') % today.strftime('%d %b %Y'),
            bot_code=self.code,
            company=self.company_id,
        )
        rows = []
        total = 0.0
        for invoice in invoices:
            overdue = (today - invoice.invoice_date_due).days
            total += invoice.amount_residual
            actions = [
                message.nabd_add_action(
                    _('Send reminder'),
                    method='nabd_action_send_reminder',
                    record=invoice,
                    style='secondary',
                    inline=True,
                    group='invoice-%s' % invoice.id,
                ),
                message.nabd_add_action(
                    _('Escalate'),
                    method='nabd_action_escalate',
                    record=invoice,
                    style='danger',
                    inline=True,
                    group='invoice-%s' % invoice.id,
                ),
            ]
            rows.append({
                'customer': invoice.partner_id.display_name,
                'invoice': invoice.name,
                'due': invoice.invoice_date_due.strftime('%d %b %Y'),
                'days': overdue,
                'amount': '%s %s' % ('{:,.2f}'.format(invoice.amount_residual), currency.name),
                'actions': actions,
            })
        message.nabd_render('nabd_invoice_bot.digest_body', {
            'rows': rows,
            'days': days,
            'total': '%s %s' % ('{:,.2f}'.format(total), currency.name),
            'today': today.strftime('%d %b %Y'),
        })
        message.nabd_queue(send_now=True)
        for invoice in invoices:
            self.env['nabd.invoice.log'].create({
                'invoice_id': invoice.id,
                'action': 'digest',
                'note': _('Posted in the digest of %s') % user.name,
                'message_id': message.id,
            })
        return message
