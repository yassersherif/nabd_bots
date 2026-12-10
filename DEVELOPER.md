# دليل المطوّر: العمل على وحدات بوتات نبض (أودو 19)

هذا الدليل موجّه لمن سيكمل العمل على الحزمة: يشرح تنظيم الملفات، كيف يعمل المحرك من الداخل، كيف تُبنى وحدة جديدة فوقه، وأين تُوضع القوالب والأزرار، والقواعد التي يجب الحفاظ عليها.

---

## 1. القواعد الثابتة

| القاعدة | التفصيل |
|---|---|
| أودو 19 فقط | استخدم واجهات 19: `fields.Many2one('res.company')` وليس `'company'`، `res.users.group_ids` وليس `groups_id`، وفي مجموعات الصلاحيات `privilege_id` بدل `category_id`، وفي `crm.lead` استخدم `company_id.currency_id` (لا يوجد `company_currency_id`). |
| Community فقط | لا تعتمد على أي وحدة Enterprise (`approvals`, `documents`, `sign`, `account_accountant`). |
| `author` في المانيفست | القيمة بالحرف: `"yasser sherif"`. |
| بادئة الاسم | لا تُستخدم البادئة `fi_` إطلاقاً، ولا يُعاد استخدام اسم `wow` أو أي xmlid منه. البادئة المعتمدة `nabd_`. |
| اللغة | كل التسميات داخل الكود والشاشات بالإنجليزية، وكل ملفات التوثيق بالعربية. |
| لا تعديل على المحرك العام | لا تُغيّر `server.SLEEP_INTERVAL` ولا تلمس `ir.cron` العام. كل شيء يعمل بمهام مجدولة عادية (أقل مدة دقيقة). |

---

## 2. تنظيم الملفات

### `nabd_bot` (المحرك)

```
nabd_bot/
├── __manifest__.py            # depends: base, mail ; application: True
├── __init__.py
├── controllers/
│   ├── __init__.py
│   └── main.py                # صفحة الإجراء /nabd/action/<token> (GET تأكيد، POST تنفيذ)
├── data/nabd_data.xml         # شريك البوت + مهمتا cron
├── models/
│   ├── nabd_message.py        # nabd.message + nabd.message.action  (الطابور والأزرار)
│   ├── nabd_flow.py           # nabd.flow  (آلة الحالة)
│   ├── nabd_bot.py            # nabd.bot   (سجل البوتات + التوزيع + مساعدات مشتركة)
│   └── res_config_settings.py # الإعدادات العامة
├── security/                  # privilege_nabd + group_nabd_manager + صلاحيات الموديلات
├── views/
│   ├── nabd_views.xml         # القوائم: Messages / Flows / Bots / Configuration
│   └── res_config_settings_views.xml
└── static/description/icon.png
```

### الوحدات الفرعية (النمط واحد)

```
nabd_<feature>_bot/
├── __manifest__.py            # depends: ['nabd_bot', '<الوحدة الأصلية>']
├── models/
│   ├── nabd_bot.py            # _inherit = 'nabd.bot'  ← هنا يُكتب _nabd_run_<code>
│   ├── <model>.py             # توسعة الموديل الأصلي (أزراره ووظائفه)
│   ├── <log>.py               # موديل سجل خاص بالبوت (اختياري)
│   └── res_config_settings.py # إعدادات الوحدة
├── data/nabd_<feature>_data.xml   # record في nabd.bot + قوالب البريد (noupdate="1")
├── views/
│   ├── nabd_<feature>_templates.xml   # قوالب QWeb لنص الرسالة
│   ├── nabd_<feature>_views.xml       # القوائم والسجلات
│   └── res_config_settings_views.xml  # قسم الإعدادات (block داخل app="nabd_bot")
└── security/ir.model.access.csv       # فقط إن أضفت موديلاً جديداً
```

---

## 3. كيف يعمل المحرك

### 3.1 دورة حياة الرسالة (`nabd.message`)

```
draft ──nabd_queue()──▶ queued ──_nabd_deliver()──▶ sent
                            └──────────────────────▶ failed  (الخطأ محفوظ في error)
```

- `_cron_deliver_queue()` (كل دقيقة) تأخذ الرسائل `queued` التي `scheduled_at <= now` بحد أقصى `nabd.batch_size`، وتنادي `_nabd_deliver()`.
- `_nabd_deliver()` تتحقق من: المفتاح العام `nabd.enabled`، ثم ساعات الهدوء (`_nabd_next_allowed_time`) فتؤجّل `scheduled_at`، ثم `nabd.dry_run` فتعلّم الرسالة `sent` دون نشر.
- التسليم نفسه: `_nabd_get_channel()` تُرجع محادثة خاصة (chat) بين **شريك البوت** والمستخدم المستلم، ثم `channel.message_post(body=..., author_id=شريك البوت)`. لذلك تظهر الرسالة كرسالة مباشرة من "Nabd Bot" وليس من موظف.
- خطأ في رسالة واحدة لا يوقف الطابور: تُسجَّل `failed` وتُكمل الحلقة.

### 3.2 بناء نص الرسالة

النص HTML عادي (يُمرَّر على `html_sanitize` في `message_post`)، لذلك:

- استخدم `style` المضمّن، ولا تعتمد على `class` (يُحذف).
- الأزرار داخل النص تُكتب كروابط `<a href="..." style="...">`.
- الأفضل: قالب QWeb في `views/*_templates.xml` وتمريره عبر `nabd_render(template, values)` أو `template=` في `nabd_send`.

### 3.3 الأزرار (`nabd.message.action`)

كل زر سجل مستقل فيه: `label`, `kind` (`callback` أو `url`), `style`, `callback_method`, `payload` (JSON), `confirm`, `group`, `token`, `state`.

- الزر يُنشأ بـ`nabd_add_action(...)`، ويظهر في أسفل الرسالة، إلا إذا كان `inline=True` (حين يكون مرسوماً داخل النص نفسه، كما في ملخّص الفواتير).
- الرابط: `/nabd/action/<token>`. GET يعرض صفحة تأكيد (السجل، اسم الطلب، البوت، من سيُنفّذ)، POST ينفّذ.
- التنفيذ: `action.nabd_execute(user=request.env.user)`:
  1. يتحقق أن الضاغط هو صاحب الرسالة أو مدير نبض (`_nabd_check_access`).
  2. يبني `env(user=user)` وينادي `callback_method` على السجل (`payload` تُمرَّر كوسائط، ويُمرَّر `action=self`).
  3. يعلّم الزر `done`، ويُلغي بقية أزرار نفس الـ`group` (لذلك "موافقة" تُلغي "رفض").
- الطريقة تُرجع dict بالشكل: `{'title': ..., 'body': ..., 'level': 'success'|'error'|'info'}` وتُعرض في صفحة النتيجة. `body` نص عادي إلا إذا مرّرت `'html': True`.
- **مهم**: إجراء المستخدم يُنفّذ بصلاحياته هو، لكن كل كتابة على بنية البوت (سجل، flow، أزرار، رسائل) تتم بـ`sudo()`. إن كتبت موديلاً جديداً فاستخدم `self.env['...'].sudo()` داخل الإجراء وإلا ظهر AccessError لمستخدم عادي.

### 3.4 آلة الحالة (`nabd.flow`)

سجل واحد لكل (نوع العملية، السجل، المستخدم) بفضل قيد `unique(flow_type, res_model, res_id, user_id)`.

```python
flow = self.env['nabd.flow']._nabd_get_or_create(
    'lead.followup', user=user, record=lead, vals={'state': 'nudged'})
flow.nabd_transition('nudged', next_step_at=False, data={'last_nudge': str(now)})
```

- `state`: نص حر يحدده موديلك (`new`, `nudged`, `waiting`, `done` ...).
- `next_step_at`: متى تصبح العملية مستحقة مرة أخرى (تذكير، خطوة اليوم التالي).
- `data` (Json): أي بيانات إضافية تحتاجها (عدد التذكيرات، آخر إجراء ...).
- `nabd_reset()` تعيد الحالة إلى `new`.

### 3.5 البوتات والمهام المجدولة

`nabd.bot` سجل ببيانات: `code` (فريد)، `schedule_type` (`daily` أو `interval`)، `interval_minutes`، `daily_hour`، `last_run_at`، `run_count`، `last_run_note`.

- `_cron_tick()` (كل 5 دقائق) تلف على البوتات المفعّلة، وتنادي `_nabd_is_due()`، ثم `_nabd_run()`.
- `_nabd_run()` توزّع على الدالة `_nabd_run_<code>` (النقطة تُستبدل بشرطة سفلية). أي كود جديد = دالة بهذا الاسم في `models/nabd_bot.py` في وحدتك.
- `_nabd_mark_run(note)` تحفظ وقت التشغيل والنتيجة. الـ cron يناديها تلقائياً، وكذلك زر "Run the bot now".
- مساعدات جاهزة: `_nabd_param(key, default, cast)`، `_nabd_param_m2o(key, model)`، `_nabd_notify(user, subject, **kwargs)` (تنشئ الرسالة بصلاحيات البوت تلقائياً)، `_nabd_record_url(record)` (رابط فتح السجل).

---

## 4. بناء وحدة جديدة خطوة بخطوة

المثال: بوت `nabd_quote_bot` ينبّه مندوب المبيعات عندما يبقى عرض سعر في حالة مسودة/مرسل أكثر من 7 أيام.

### الخطوة 1: المجلد والمانيفست

```
nabd_quote_bot/
├── __manifest__.py
├── __init__.py
├── models/__init__.py
├── models/nabd_bot.py
├── models/sale_order.py
├── models/res_config_settings.py
├── data/nabd_quote_data.xml
├── views/nabd_quote_templates.xml
├── views/res_config_settings_views.xml
└── README.md
```

```python
# nabd_quote_bot/__manifest__.py
{
    'name': 'Nabd Quote Bot',
    'version': '19.0.1.0.0',
    'category': 'Sales/Sales',
    'summary': 'Nudges the salesperson when a quotation stays idle',
    'author': 'yasser sherif',
    'license': 'LGPL-3',
    'depends': ['nabd_bot', 'sale'],
    'data': [
        'data/nabd_quote_data.xml',
        'views/nabd_quote_templates.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
}
```

```python
# nabd_quote_bot/__init__.py
from . import models
# nabd_quote_bot/models/__init__.py
from . import nabd_bot
from . import sale_order
from . import res_config_settings
```

### الخطوة 2: سجل البوت (المهمة المجدولة)

```xml
<!-- data/nabd_quote_data.xml -->
<odoo>
    <data noupdate="1">
        <record id="bot_quote" model="nabd.bot">
            <field name="name">Quote follow-up</field>
            <field name="code">quote</field>
            <field name="sequence">30</field>
            <field name="schedule_type">interval</field>
            <field name="interval_minutes">720</field>
            <field name="description">Nudges the salesperson when a quotation has been idle for several days.</field>
        </record>
    </data>
</odoo>
```

`code = quote` تعني أن الدالة المطلوبة اسمها `_nabd_run_quote`.

### الخطوة 3: تنفيذ البوت

```python
# models/nabd_bot.py
from datetime import timedelta

from odoo import fields, models, _


class NabdBot(models.Model):
    _inherit = 'nabd.bot'

    def _nabd_run_quote(self):
        if not self._nabd_param('nabd_quote.enabled', True, bool):
            return _('Disabled in the settings.')
        days = self._nabd_param('nabd_quote.days', 7, int)
        now = fields.Datetime.now()
        limit_date = now - timedelta(days=days)
        orders = self.env['sale.order'].search([
            ('state', 'in', ['draft', 'sent']),
            ('user_id', '!=', False),
            ('write_date', '<=', limit_date),
            ('nabd_quote_nudge', '=', False),
        ], limit=20, order='date_order asc')

        for order in orders:
            flow = self.env['nabd.flow']._nabd_get_or_create(
                'sale.quote', user=order.user_id, record=order, vals={'state': 'nudged'})
            flow.nabd_transition('nudged', next_step_at=False)
            self._nabd_notify(
                order.user_id,
                _('Idle quotation: %s') % order.name,
                template='nabd_quote_bot.quote_body',
                template_values={'order': order, 'days': days},
                actions=[
                    {'label': _('Log follow-up'), 'method': 'nabd_action_quote_followup',
                     'record': order, 'style': 'primary'},
                    {'label': _('Open quotation'), 'kind': 'url', 'confirm': False,
                     'url': self._nabd_record_url(order), 'style': 'secondary'},
                ],
                send_now=True,
                flow=flow,
            )
            order.write({'nabd_quote_nudge': fields.Datetime.now()})

        if not orders:
            return _('No idle quotation.')
        return _('%s quotation(s) nudged.') % len(orders)
```

### الخطوة 4: الحقول والإجراء على السجل

```python
# models/sale_order.py
from datetime import timedelta

from odoo import fields, models, _


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    nabd_quote_nudge = fields.Datetime('Last Nabd Nudge', readonly=True, copy=False)

    def nabd_action_quote_followup(self, action=None, **kwargs):
        """Called by the Discuss button. Returns the result page content."""
        self.ensure_one()
        self.activity_schedule(
            'mail.mail_activity_data_todo',
            date_deadline=fields.Date.context_today(self) + timedelta(days=1),
            summary=_('Follow up on quotation %s') % self.name,
            user_id=self.user_id.id or self.env.user.id,
        )
        self.message_post(body=_('Nabd: follow-up activity planned from Discuss.'))
        return {
            'title': _('Follow-up planned'),
            'body': _('An activity is due tomorrow on %s.') % self.name,
            'level': 'success',
        }
```

قاعدة مهمة: اسم الدالة في الزر (`method`) يجب أن يكون موجوداً على السجل نفسه (`res_model`). إن لم يوجد، تظهر صفحة خطأ "The record ... has no method ...".

### الخطوة 5: قالب الرسالة

```xml
<!-- views/nabd_quote_templates.xml -->
<odoo>
    <template id="quote_body" name="Nabd quote nudge">
        <div style="font-family:Arial,Helvetica,sans-serif;font-size:13px;color:#1f2933;">
            <p>Hello <b t-out="user.name"/>,</p>
            <p><b t-out="order.name"/> has been idle for <b t-out="days"/> day(s).</p>
            <table style="width:100%;border-collapse:collapse;font-size:12px;margin:10px 0;">
                <tr><td style="padding:4px 6px;color:#616e7c;width:38%;">Customer</td>
                    <td style="padding:4px 6px;" t-out="order.partner_id.display_name"/></tr>
                <tr><td style="padding:4px 6px;color:#616e7c;">Amount</td>
                    <td style="padding:4px 6px;" t-out="'{:,.2f} {}'.format(order.amount_total, order.currency_id.name)"/></tr>
            </table>
        </div>
    </template>
</odoo>
```

قيم القالب: أي شيء تمرّره في `template_values` يصبح متاحاً بالاسم داخله، بالإضافة إلى `message`, `user`, `record`, `res.company`.

> تحذير من تجربة سابقة: لا تسمِّ متغيراً في القالب `request`، فالكلمة محجوزة في QWeb ويظهر خطأ "object is not bound". استخدم اسماً مثل `approval` أو `order`.

### الخطوة 6: الإعدادات

```python
# models/res_config_settings.py
from odoo import fields, models, _


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    nabd_quote_enabled = fields.Boolean(
        'Quote follow-up bot', config_parameter='nabd_quote.enabled', default=True)
    nabd_quote_days = fields.Integer(
        'Idle for (days)', config_parameter='nabd_quote.days', default=7)
```

وأضف القسم في `views/res_config_settings_views.xml` داخل `<app data-string="Nabd Bots" string="Nabd Bots" name="nabd_bot">` حتى يظهر مع بقية البوتات. راجع `nabd_lead_bot/views/res_config_settings_views.xml` كمرجع، وفيه أيضاً زر "Run the bot now" الذي ينادي `bot._nabd_run()` ثم `_nabd_mark_run()`.

### الخطوة 7: التثبيت والتجربة

1. أعد تشغيل أودو ثم Update Apps List، وثبّت `Nabd Quote Bot`.
2. **Nabd Bots ← Bots**: تأكد من وجود سجل `quote` وأن جدوله صحيح.
3. اضغط **Run the bot now** من الإعدادات (أسرع من انتظار الـ cron).
4. **Nabd Bots ← Messages**: يجب أن تظهر الرسالة `queued` ثم `sent` خلال دقيقة (الـ cron يعمل كل دقيقة). إن بقيت `queued` فالـ cron متوقف، وإن صارت `failed` فاقرأ `error`.
5. اضغط الزر من Discuss، أكّد، وتأكد من ظهور النشاط على أمر البيع.

---

## 5. أين تُوضع القوالب والأزرار

| الشيء | المكان |
|---|---|
| نص رسالة Discuss | `views/nabd_<feature>_templates.xml` (QWeb `template`)، تُستدعى بـ`template='nabd_<feature>_bot.<id>'` |
| قالب بريد للعميل | نفس ملف القوالب كـ`template` أيضاً، ويُستعمل عبر `mail.template` أو `_render_template` حسب الحالة (انظر `nabd_invoice_bot`) |
| تعريف الأزرار | في الكود مع `_nabd_notify(..., actions=[...])` أو `nabd_add_action(...)` |
| صفحة التأكيد والنتيجة | `nabd_bot/controllers/main.py`، واحدة لكل الأزرار، لا تحتاج تعديلاً في الوحدات الفرعية |
| أزرار داخل نص الرسالة | `inline=True` مع رسم الرابط في القالب (كما في ملخّص الفواتير) |
| زر على نموذج سجل (مثل Request approval) | `<button name="..." type="object">` في view الوحدة، مع `groups` مناسبة |

---

## 6. اختبار سريع من الـ shell

```bash
odoo shell -c odoo.conf -d <db> --no-http
```

```python
bot = env['nabd.bot']._nabd_get('quote')
note = bot._nabd_run(); bot._nabd_mark_run(note)
env['nabd.message'].search([], order='id desc', limit=5).mapped(lambda m: (m.name, m.state, m.error))
env.cr.commit()   # بدون commit لا يُحفظ شيء في وضع الـ shell
```

للتجربة بدون إزعاج المستخدمين: فعّل **Dry run** من الإعدادات، فتُعلَّم الرسائل `sent` دون نشرها.

---

## 7. أخطاء شائعة وحلولها

| العَرَض | السبب والحل |
|---|---|
| `AccessError` عند ضغط الزر | كتابة على موديل البوت بصلاحيات المستخدم. استخدم `.sudo()` لكل ما هو بنية تحتية. |
| الرسالة تبقى `queued` | الـ cron غير مفعّل، أو `scheduled_at` في المستقبل، أو **Enable Nabd bots** مغلق. |
| الأزرار لا تظهر في النص | `message_post` يحذف `class`؛ استخدم `style` مضمّناً، أو اعتمد الأزرار العادية أسفل الرسالة. |
| `The record ... has no method` | اسم الدالة في `method` غير موجود على `res_model`، أو السجل حُذف. |
| صفحة "Not allowed" | الزر موجّه لمستخدم آخر؛ `_nabd_check_access` تقبل صاحب الرسالة أو مدير نبض. |
| القائمة لا تظهر للمستخدم | أضفه إلى مجموعة *Nabd Manager*. |
| `A flow of that type already exists` | استخدم `_nabd_get_or_create` بدل `create` مباشرة، القيد يمنع التكرار. |
