# -*- coding: utf-8 -*-
import json
import logging
import secrets
from datetime import timedelta

from markupsafe import Markup, escape

from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError
from odoo.fields import Command

_logger = logging.getLogger(__name__)

BUTTON_STYLES = {
    'primary': 'display:inline-block;padding:6px 14px;margin:0 6px 6px 0;border-radius:4px;'
               'background-color:#875a7b;color:#ffffff;text-decoration:none;font-weight:600;',
    'secondary': 'display:inline-block;padding:6px 14px;margin:0 6px 6px 0;border-radius:4px;'
                 'background-color:#f1f1f1;color:#374151;text-decoration:none;font-weight:600;'
                 'border:1px solid #d6d6d6;',
    'danger': 'display:inline-block;padding:6px 14px;margin:0 6px 6px 0;border-radius:4px;'
              'background-color:#c0392b;color:#ffffff;text-decoration:none;font-weight:600;',
}


class NabdMessage(models.Model):
    """A message queued for delivery into Discuss, with optional action buttons."""
    _name = 'nabd.message'
    _description = 'Nabd Message'
    _order = 'scheduled_at desc, id desc'
    _rec_name = 'name'

    name = fields.Char('Subject', required=True)
    body = fields.Html('Body', sanitize=False)
    state = fields.Selection([
        ('draft', 'Draft'),
        ('queued', 'Queued'),
        ('sent', 'Sent'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ], string='Status', default='draft', required=True, index=True, copy=False)
    priority = fields.Selection([('0', 'Normal'), ('1', 'Urgent')], default='0', required=True)
    bot_code = fields.Char('Bot', index=True, help="Code of the bot that queued the message.")
    scheduled_at = fields.Datetime('Scheduled At', default=fields.Datetime.now, required=True, index=True)
    sent_at = fields.Datetime('Sent At', readonly=True, copy=False)
    error = fields.Text('Error', readonly=True, copy=False)
    user_id = fields.Many2one('res.users', 'Recipient', required=True, index=True,
                              default=lambda self: self.env.user, ondelete='cascade')
    partner_id = fields.Many2one('res.partner', 'Recipient Partner', related='user_id.partner_id', store=True)
    channel_id = fields.Many2one('discuss.channel', 'Discuss Channel', readonly=True, copy=False, ondelete='set null')
    mail_message_id = fields.Many2one('mail.message', 'Discuss Message', readonly=True, copy=False, ondelete='set null')
    company_id = fields.Many2one('res.company', 'Company', default=lambda self: self.env.company, required=True, index=True)
    res_model = fields.Char('Record Model', index=True)
    res_id = fields.Integer('Record ID', index=True)
    record_name = fields.Char('Record Name')
    flow_id = fields.Many2one('nabd.flow', 'Flow', ondelete='set null', index=True)
    action_ids = fields.One2many('nabd.message.action', 'message_id', 'Actions', copy=True)
    action_count = fields.Integer(compute='_compute_action_count')
    pending_action_count = fields.Integer(compute='_compute_action_count')

    @api.depends('action_ids', 'action_ids.state')
    def _compute_action_count(self):
        for message in self:
            message.action_count = len(message.action_ids)
            message.pending_action_count = len(message.action_ids.filtered(lambda a: a.state == 'pending'))

    # ------------------------------------------------------------------
    # Public API used by the feature modules
    # ------------------------------------------------------------------
    @api.model
    def nabd_create(self, user, subject, bot_code=None, body=None, record=None, flow=None,
                    priority='0', company=None):
        """Create a message in draft state. Chain ``nabd_add_action`` / ``nabd_render`` then ``nabd_queue``."""
        values = {
            'name': subject,
            'user_id': user.id,
            'bot_code': bot_code,
            'body': body or '',
            'priority': priority,
            'flow_id': flow.id if flow else False,
            'company_id': (company or self.env.company).id,
        }
        if record is not None and record:
            values.update({
                'res_model': record._name,
                'res_id': record.id,
                'record_name': record.display_name,
            })
        return self.create(values)

    def nabd_add_action(self, label, method=None, payload=None, style='primary', kind='callback',
                        record=None, url=None, confirm=True, inline=False, group=''):
        """Attach a button to the message and return the action record."""
        self.ensure_one()
        record = record if record is not None else self.browse()
        values = {
            'message_id': self.id,
            'label': label,
            'kind': kind,
            'style': style,
            'callback_method': method,
            'payload': json.dumps(payload or {}),
            'confirm': confirm,
            'inline': inline,
            'url': url,
            'group': group or '',
        }
        if record:
            values.update({'res_model': record._name, 'res_id': record.id, 'record_name': record.display_name})
        return self.env['nabd.message.action'].create(values)

    def nabd_render(self, template, values=None):
        """Render a QWeb template (xmlid or id) into the message body."""
        self.ensure_one()
        ctx = {
            'message': self,
            'user': self.user_id,
            'res.company': self.company_id,
            'record': self._nabd_record(),
        }
        ctx.update(values or {})
        self.body = self.env['ir.qweb']._render(template, ctx)
        return self.body

    def nabd_queue(self, scheduled_at=None, send_now=False):
        """Put the message in the delivery queue (or deliver it right away)."""
        for message in self:
            values = {'state': 'queued', 'error': False}
            if scheduled_at:
                values['scheduled_at'] = scheduled_at
            message.write(values)
        if send_now:
            self._nabd_deliver()
        return self

    @api.model
    def nabd_send(self, user, subject, body=None, actions=None, scheduled_at=None,
                  record=None, flow=None, bot_code=None, priority='0', send_now=True, template=None,
                  template_values=None):
        """One-shot helper: create a message, add its buttons and queue it."""
        message = self.nabd_create(user, subject, bot_code=bot_code, record=record, flow=flow, priority=priority)
        if template:
            message.nabd_render(template, template_values)
        elif body:
            message.body = body
        for action in actions or []:
            message.nabd_add_action(**action)
        return message.nabd_queue(scheduled_at=scheduled_at, send_now=send_now)

    # ------------------------------------------------------------------
    # Delivery
    # ------------------------------------------------------------------
    def _nabd_record(self):
        self.ensure_one()
        if self.res_model and self.res_id and self.res_model in self.env:
            return self.env[self.res_model].browse(self.res_id).exists()
        return self.browse()

    def _nabd_bot_partner(self):
        partner_id = self.env['ir.config_parameter'].sudo().get_param('nabd.bot_partner_id')
        partner = self.env['res.partner']
        if partner_id:
            try:
                partner = partner.browse(int(partner_id)).exists()
            except (TypeError, ValueError):
                partner = partner.browse()
        return partner or self.env.ref('nabd_bot.partner_nabd_bot', raise_if_not_found=False)

    def _nabd_get_channel(self):
        """Return the private Discuss conversation between the bot and the recipient."""
        self.ensure_one()
        bot_partner = self._nabd_bot_partner()
        partner = self.user_id.partner_id
        Channel = self.env['discuss.channel'].sudo()
        channels = Channel.search([
            ('channel_type', '=', 'chat'),
            ('channel_member_ids.partner_id', 'in', bot_partner.ids),
            ('channel_member_ids.partner_id', 'in', partner.ids),
        ])
        # only a conversation that holds exactly those two partners
        channel = channels.filtered(lambda c: len(c.channel_member_ids) == 2)[:1]
        if channel:
            return channel
        # A chat always holds exactly two partners, so the conversation is
        # created as the recipient: the bot partner plus the recipient.
        try:
            return self.env['discuss.channel'].with_user(self.user_id)._get_or_create_chat([bot_partner.id])
        except Exception:  # noqa: BLE001 - fall back to a direct creation
            _logger.warning('Nabd: falling back to a direct channel creation for %s', partner.name)
            return Channel.with_context(install_mode=True).create({
                'name': partner.name,
                'channel_type': 'chat',
                'channel_member_ids': [
                    Command.create({'partner_id': bot_partner.id, 'unpin_dt': False}),
                    Command.create({'partner_id': partner.id, 'unpin_dt': False}),
                ],
            })

    def _nabd_build_body(self):
        """Body + the buttons that are not already rendered inside the body."""
        self.ensure_one()
        parts = [str(self.body or '')]
        buttons = self.action_ids.filtered(lambda a: a.state == 'pending' and not a.inline)
        if buttons:
            links = ''.join(
                '<a href="%s" style="%s">%s</a>' % (
                    escape(action._nabd_url()),
                    BUTTON_STYLES.get(action.style, BUTTON_STYLES['primary']),
                    escape(action.label),
                )
                for action in buttons
            )
            parts.append('<div style="margin-top:10px">%s</div>' % links)
        if self.flow_id:
            parts.append(
                '<div style="margin-top:10px;font-size:11px;color:#9aa1a9">Nabd &middot; %s &middot; %s</div>'
                % (escape(self.bot_code or 'bot'), escape(self.flow_id.state))
            )
        return Markup(''.join(parts))

    def _nabd_in_quiet_hours(self, dt=None):
        start = float(self.env['ir.config_parameter'].sudo().get_param('nabd.quiet_from', 22.0) or 0.0)
        end = float(self.env['ir.config_parameter'].sudo().get_param('nabd.quiet_to', 7.0) or 0.0)
        if start == end:
            return False
        local = fields.Datetime.context_timestamp(self, dt or fields.Datetime.now())
        hour = local.hour + local.minute / 60.0
        if start < end:
            return start <= hour < end
        return hour >= start or hour < end

    def _nabd_next_allowed_time(self, dt=None):
        dt = dt or fields.Datetime.now()
        for _i in range(96):
            if not self._nabd_in_quiet_hours(dt):
                return dt
            dt += timedelta(minutes=15)
        return dt

    def _nabd_deliver(self):
        """Post the message into Discuss."""
        params = self.env['ir.config_parameter'].sudo()
        if params.get_param('nabd.enabled', 'True') in ('False', 'false', '0'):
            return False
        for message in self:
            if message.state != 'queued':
                continue
            now = fields.Datetime.now()
            allowed = message._nabd_next_allowed_time(message.scheduled_at or now)
            if allowed > (message.scheduled_at or now):
                message.write({'scheduled_at': allowed})
                continue
            if params.get_param('nabd.dry_run', 'False') in ('True', 'true', '1'):
                message.write({'state': 'sent', 'sent_at': now,
                               'error': 'Dry run: message not posted to Discuss.'})
                continue
            try:
                channel = message._nabd_get_channel()
                post = channel.message_post(
                    body=message._nabd_build_body(),
                    author_id=message._nabd_bot_partner().id,
                    message_type='comment',
                    subtype_xmlid='mail.mt_comment',
                )
                message.write({
                    'state': 'sent',
                    'sent_at': now,
                    'channel_id': channel.id,
                    'mail_message_id': post.id,
                    'error': False,
                })
            except Exception as error:  # noqa: BLE001 - a broken bot must not stop the queue
                _logger.exception('Nabd: cannot deliver message %s', message.id)
                message.write({'state': 'failed', 'error': str(error)[:2000]})
        return True

    @api.model
    def _cron_deliver_queue(self):
        """Cron: deliver every queued message whose time has come."""
        params = self.env['ir.config_parameter'].sudo()
        batch = int(params.get_param('nabd.batch_size', 50) or 50)
        messages = self.search([('state', '=', 'queued'), ('scheduled_at', '<=', fields.Datetime.now())],
                               limit=batch, order='priority desc, scheduled_at asc')
        if messages:
            _logger.info('Nabd: delivering %s message(s)', len(messages))
            messages._nabd_deliver()
        return len(messages)

    # ------------------------------------------------------------------
    # UI actions
    # ------------------------------------------------------------------
    def action_nabd_send_now(self):
        for message in self:
            if message.state in ('draft', 'queued'):
                message.write({'state': 'queued', 'scheduled_at': fields.Datetime.now()})
                message._nabd_deliver()
        return True

    def action_nabd_cancel(self):
        self.write({'state': 'cancelled'})
        self.action_ids.filtered(lambda a: a.state == 'pending').write({'state': 'cancelled'})
        return True


class NabdMessageAction(models.Model):
    """A button attached to a message. Clicking it runs ``callback_method`` on the record."""
    _name = 'nabd.message.action'
    _description = 'Nabd Message Action'
    _order = 'sequence, id'

    message_id = fields.Many2one('nabd.message', 'Message', required=True, ondelete='cascade', index=True)
    sequence = fields.Integer(default=10)
    label = fields.Char('Label', required=True)
    kind = fields.Selection([
        ('callback', 'Run a method'),
        ('url', 'Open a link'),
    ], string='Type', default='callback', required=True)
    style = fields.Selection([
        ('primary', 'Primary'),
        ('secondary', 'Secondary'),
        ('danger', 'Danger'),
    ], default='primary', required=True)
    callback_method = fields.Char('Method', help="Method called on the record, e.g. nabd_action_remind.")
    payload = fields.Text('Payload (JSON)')
    url = fields.Char('URL')
    confirm = fields.Boolean('Ask for confirmation', default=True)
    inline = fields.Boolean('Rendered inside the body', default=False,
                            help="The body already shows this action, do not add a button below it.")
    group = fields.Char('Decision group', default='',
                        help="Actions of the same group are alternatives: doing one cancels the others. "
                             "Empty means the whole message is one decision.")
    token = fields.Char('Token', default=lambda self: secrets.token_urlsafe(18), readonly=True, copy=False, index='btree_not_null')
    state = fields.Selection([
        ('pending', 'Pending'),
        ('done', 'Done'),
        ('cancelled', 'Cancelled'),
    ], default='pending', required=True, index=True)
    executed_at = fields.Datetime('Executed At', readonly=True)
    executed_by_id = fields.Many2one('res.users', 'Executed By', readonly=True)
    result_note = fields.Text('Result', readonly=True)
    res_model = fields.Char('Record Model')
    res_id = fields.Integer('Record ID')
    record_name = fields.Char('Record Name')

    def _nabd_url(self):
        self.ensure_one()
        return '/nabd/action/%s' % self.token

    def _nabd_check_access(self, user):
        self.ensure_one()
        if user.has_group('base.group_system') or user.has_group('nabd_bot.group_nabd_manager'):
            return True
        if self.message_id.user_id == user:
            return True
        raise AccessError(_("This action is not addressed to you."))

    def nabd_execute(self, user=None):
        """Run the action and return ``{'title', 'body', 'level'}`` for the result page.

        The callback always runs with the rights of ``user`` (the person who
        clicked), never with the rights of the bot.
        """
        self.ensure_one()
        user = user or self.env.user
        env = self.env(user=user)
        message = self.message_id
        if self.state == 'done':
            raise UserError(_("This action has already been done."))
        if self.state == 'cancelled':
            raise UserError(_("This action has been cancelled."))
        record = self.browse()
        if self.res_model and self.res_id and self.res_model in env:
            record = env[self.res_model].browse(self.res_id).exists()
        if not record:
            record = message._nabd_record()
        payload = json.loads(self.payload or '{}')
        result = {}
        if self.kind == 'callback':
            method = getattr(record, self.callback_method or '', None) if record else None
            if not method:
                raise UserError(_("The record %s no longer exists or has no method %s.")
                                % (self.record_name or message.record_name or '?', self.callback_method))
            result = method(action=self, **payload) or {}
        elif self.kind == 'url':
            result = {'redirect': self.url}
        now = fields.Datetime.now()
        self.sudo().write({
            'state': 'done',
            'executed_at': now,
            'executed_by_id': user.id,
            'result_note': result.get('body') or result.get('message') or '',
        })
        message.sudo().action_ids.filtered(
            lambda a: a != self and a.state == 'pending' and a.group == self.group
        ).write({'state': 'cancelled'})
        result.setdefault('title', _('Done'))
        result.setdefault('level', 'success')
        result.setdefault('action', self)
        return result
