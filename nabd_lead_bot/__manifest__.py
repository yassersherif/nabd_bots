# -*- coding: utf-8 -*-
{
    'name': 'Nabd Lead Bot',
    'version': '19.0.1.0.0',
    'category': 'Sales/CRM',
    'summary': 'Nudges the salesperson in Discuss when an opportunity goes quiet',
    'description': """
Nabd Lead Bot
=============

The bot watches the opportunities of every salesperson. When a lead has had no
stage change and no pending activity for N days, the salesperson receives a
Discuss message with the lead, a suggested follow-up text and two buttons:

* **Log follow-up**: creates an activity on the lead, due tomorrow,
* **Snooze 3 days**: the bot leaves the lead alone for a few days.

Every nudge is stored on the lead and in a ``nabd.flow`` so the same lead is not
nudged twice.
    """,
    'author': 'yasser sherif',
    'license': 'LGPL-3',
    'depends': ['nabd_bot', 'crm'],
    'data': [
        'security/ir.model.access.csv',
        'data/nabd_lead_data.xml',
        'views/nabd_lead_templates.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
}
