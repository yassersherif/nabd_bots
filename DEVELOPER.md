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
