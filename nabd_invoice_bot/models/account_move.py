# -*- coding: utf-8 -*-
import logging

from markupsafe import Markup, escape

from odoo import fields, models, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class AccountMove(models.Model):
    _inherit = 'account.move'

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _nabd_invoice_days_overdue(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        return (today - self.invoice_date_due).days if self.invoice_date_due else 0

    def _nabd_cancel_pending_actions(self, method, current):
        """One reminder is enough: cancel the same button in the older digests."""
        self.env['nabd.message.action'].sudo().search([
            ('state', '=', 'pending'),
            ('res_model', '=', self._name),
            ('res_id', '=', self.id),
            ('callback_method', '=', method),
            ('id', '!=', current.id),
        ]).write({'state': 'cancelled'})

    # ------------------------------------------------------------------
    # Buttons
    # ------------------------------------------------------------------
    def nabd_action_send_reminder(self, action):
        self.ensure_one()
        if not self.partner_id.email:
            raise UserError(_("%s has no e-mail address.") % self.partner_id.display_name)
        template = self.env.ref('nabd_invoice_bot.mail_template_payment_reminder')
        mail = self.env['mail.mail']
        note = ''
        try:
            mail_id = template.send_mail(self.id, force_send=True)
            mail = self.env['mail.mail'].browse(mail_id)
            note = _('Reminder e-mail %s (%s)') % (mail.id, mail.state)
        except Exception as error:  # noqa: BLE001
            _logger.exception('Nabd: reminder e-mail failed for invoice %s', self.id)
            note = _('Reminder e-mail failed: %s') % error
        body = Markup(
            '<p><b>%s</b> sent a payment reminder to <b>%s</b> (%s).</p>'
            '<p>%s</p>'
        ) % (escape(self.env.user.name), escape(self.partner_id.display_name),
             escape(self.partner_id.email or ''), escape(note))
        self.message_post(body=body, subtype_xmlid='mail.mt_note')
        self.env['nabd.invoice.log'].create({
            'invoice_id': self.id,
            'action': 'reminder',
            'note': note,
            'mail_id': mail.id,
        })
        self._nabd_cancel_pending_actions('nabd_action_send_reminder', action)
        return {
            'title': _('Reminder sent'),
            'html': True,
            'body': str(Markup(
                '<p>Invoice <b>%s</b> (%s).</p><p>%s</p>'
            ) % (escape(self.name), escape(self.partner_id.display_name), escape(note))),
        }

    def nabd_action_escalate(self, action):
        self.ensure_one()
        bot = self.env['nabd.bot']._nabd_get('invoice')
        manager = bot._nabd_invoice_manager(self)
        if not manager:
            raise UserError(_("No manager to escalate to: set one in the settings."))
        message = bot._nabd_notify(
            manager,
            _('Escalation: %s') % self.name,
            template='nabd_invoice_bot.escalation_body',
            template_values={'invoice': self, 'escalated_by': self.env.user, 'days': self._nabd_invoice_days_overdue()},
            actions=[
                {'label': _('Mark reviewed'), 'method': 'nabd_action_mark_reviewed',
                 'record': self, 'style': 'primary'},
                {'label': _('Open invoice'), 'kind': 'url', 'confirm': False,
                 'url': bot._nabd_record_url(self)},
            ],
            send_now=True,
        )
        note = _('Escalated to %s') % manager.name
        self.message_post(body=Markup('<p>%s</p>') % escape(note), subtype_xmlid='mail.mt_note')
        self.env['nabd.invoice.log'].create({
            'invoice_id': self.id,
            'action': 'escalation',
            'note': note,
            'message_id': message.id,
        })
        self._nabd_cancel_pending_actions('nabd_action_escalate', action)
        return {
            'title': _('Escalated'),
            'html': True,
            'body': str(Markup('<p>Invoice <b>%s</b> was sent to <b>%s</b> in Discuss.</p>')
                        % (escape(self.name), escape(manager.name))),
        }

    def nabd_action_mark_reviewed(self, action):
        self.ensure_one()
        note = _('Escalation reviewed by %s') % self.env.user.name
        self.message_post(body=Markup('<p>%s</p>') % escape(note), subtype_xmlid='mail.mt_note')
        self.env['nabd.invoice.log'].create({'invoice_id': self.id, 'action': 'reviewed', 'note': note})
        return {
            'title': _('Reviewed'),
            'html': True,
            'body': str(Markup('<p>Invoice <b>%s</b> is marked as reviewed.</p>') % escape(self.name)),
        }
