# -*- coding: utf-8 -*-
import html
import logging

from odoo import http, _
from odoo.exceptions import AccessError, UserError
from odoo.http import request

_logger = logging.getLogger(__name__)

PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>%(title)s</title>
<style>
  body { margin:0; padding:40px 16px; background:#f6f7f9; font-family:-apple-system,BlinkMacSystemFont,
         "Segoe UI",Roboto,Helvetica,Arial,sans-serif; color:#1f2933; }
  .card { max-width:640px; margin:0 auto; background:#ffffff; border-radius:10px;
          box-shadow:0 1px 3px rgba(16,24,40,.1), 0 1px 2px rgba(16,24,40,.06); overflow:hidden; }
  .head { background:%(head_color)s; color:#ffffff; padding:18px 24px; font-weight:600; font-size:15px;
          letter-spacing:.02em; }
  .body { padding:24px; font-size:14px; line-height:1.55; }
  .body h1 { font-size:19px; margin:0 0 12px; }
  .body table { width:100%%; border-collapse:collapse; margin:12px 0; font-size:13px; }
  .body th, .body td { text-align:left; padding:7px 8px; border-bottom:1px solid #eceff1; }
  .body th { color:#616e7c; font-weight:600; background:#fafbfc; }
  .actions { margin-top:22px; }
  .btn { display:inline-block; padding:9px 18px; border-radius:5px; text-decoration:none;
         font-weight:600; font-size:14px; border:0; cursor:pointer; }
  .btn-primary { background:#875a7b; color:#ffffff; }
  .btn-secondary { background:#eceff1; color:#374151; }
  .foot { padding:14px 24px; border-top:1px solid #eceff1; font-size:12px; color:#7b8794; }
  .note { background:#f8fafc; border-left:3px solid #cbd2d9; padding:10px 14px; margin:14px 0;
          font-size:13px; color:#52606d; }
</style>
</head>
<body>
<div class="card">
  <div class="head">%(head_title)s</div>
  <div class="body">%(body)s</div>
  <div class="foot">Nabd &middot; %(foot)s</div>
</div>
</body>
</html>
"""

HEAD_COLORS = {'success': '#875a7b', 'error': '#c0392b', 'info': '#52606d', 'warning': '#b7791f'}


class NabdActionController(http.Controller):

    # ------------------------------------------------------------------
    def _page(self, title, body, level='info', foot='Odoo bot'):
        content = PAGE % {
            'title': html.escape(title),
            'head_color': HEAD_COLORS.get(level, HEAD_COLORS['info']),
            'head_title': html.escape(title),
            'body': body,
            'foot': html.escape(foot),
        }
        return request.make_response(content, headers=[('Content-Type', 'text/html; charset=utf-8')])

    def _discuss_link(self):
        return '<a class="btn btn-secondary" href="/odoo/discuss">Back to Discuss</a>'

    # ------------------------------------------------------------------
    @http.route(['/nabd/action/<string:token>'], type='http', auth='user', methods=['GET', 'POST'],
                website=False, csrf=True)
    def nabd_action(self, token, **kwargs):
        Action = request.env['nabd.message.action'].sudo()
        action = Action.search([('token', '=', token)], limit=1)
        if not action:
            return self._page(_('Action not found'),
                              '<h1>Action not found</h1><p>This button is unknown or has been removed.</p>',
                              level='error')

        try:
            action._nabd_check_access(request.env.user)
        except AccessError:
            return self._page(_('Not allowed'),
                              '<h1>Not allowed</h1><p>This action is addressed to %s.</p>'
                              % html.escape(action.message_id.user_id.name or ''),
                              level='error')

        message = action.message_id
        if action.state != 'pending':
            state = dict(action._fields['state'].selection).get(action.state, action.state)
            return self._page(
                _('Already handled'),
                '<h1>Already %s</h1><p>%s</p>%s' % (
                    html.escape(state.lower()),
                    html.escape(action.result_note or ''),
                    '<p>Nothing else to do.</p>'),
                level='info')

        if request.httprequest.method == 'GET' and action.kind == 'url' and not action.confirm:
            return request.redirect(action.url or '/odoo/discuss')

        if request.httprequest.method == 'GET' and action.confirm:
            return self._page(
                _('Confirm'),
                self._confirm_body(action),
                level='warning')

        return self._execute(action)

    # ------------------------------------------------------------------
    def _confirm_body(self, action):
        message = action.message_id
        rows = ''
        if action.record_name:
            rows += '<tr><th>Record</th><td>%s</td></tr>' % html.escape(action.record_name)
        rows += '<tr><th>Request</th><td>%s</td></tr>' % html.escape(message.name or '')
        rows += '<tr><th>Bot</th><td>%s</td></tr>' % html.escape(message.bot_code or '')
        return (
            '<h1>%s</h1>'
            '<p>You are about to run this action as <b>%s</b>.</p>'
            '<table>%s</table>'
            '<form method="post" class="actions">'
            '<input type="hidden" name="csrf_token" value="%s"/>'
            '<button type="submit" class="btn btn-primary">%s</button> '
            '<a class="btn btn-secondary" href="/odoo/discuss">Cancel</a>'
            '</form>'
        ) % (
            html.escape(action.label),
            html.escape(request.env.user.name or ''),
            rows,
            request.csrf_token(),
            html.escape(action.label),
        )

    def _execute(self, action):
        try:
            result = action.sudo().nabd_execute(user=request.env.user)
        except (UserError, AccessError) as error:
            return self._page(_('Action failed'),
                              '<h1>Action failed</h1><p>%s</p>%s' % (
                                  html.escape(str(error)), self._discuss_link()),
                              level='error')
        except Exception as error:  # noqa: BLE001
            _logger.exception('Nabd: action %s failed', action.id)
            return self._page(_('Action failed'),
                              '<h1>Action failed</h1><p>%s</p>%s' % (
                                  html.escape(str(error)), self._discuss_link()),
                              level='error')
        body = result.get('body') or result.get('message') or ''
        return self._page(
            result.get('title') or _('Done'),
            '<h1>%s</h1><div>%s</div><div class="actions">%s</div>' % (
                html.escape(result.get('title') or _('Done')),
                body if result.get('html') else '<p>%s</p>' % html.escape(body),
                self._discuss_link()),
            level=result.get('level') or 'success')
