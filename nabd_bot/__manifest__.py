# -*- coding: utf-8 -*-
{
    'name': 'Nabd Bot Engine',
    'version': '19.0.1.0.0',
    'category': 'Productivity/Discuss',
    'summary': 'Base engine for scheduled and interactive Discuss bots',
    'description': """
Nabd Bot Engine
===============

Base engine used by every Nabd feature module:

* queue of messages (``nabd.message``) delivered into Discuss by a cron,
* action buttons attached to a message (``nabd.message.action``) with a
  confirmation page and a controller that runs the callback,
* a per-user / per-record state machine (``nabd.flow``),
* a bot registry (``nabd.bot``) with its own tick cron,
* global settings: on/off, quiet hours, batch size, dry run.
    """,
    'author': 'yasser sherif',
    'website': '',
    'license': 'LGPL-3',
    'depends': ['base', 'mail'],
    'data': [
        'security/nabd_security.xml',
        'security/ir.model.access.csv',
        'data/nabd_data.xml',
        'views/nabd_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': True,
}
