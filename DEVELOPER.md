 تنظيم الملفات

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
