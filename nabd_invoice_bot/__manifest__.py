# -*- coding: utf-8 -*-
{
    'name': 'Nabd Invoice Bot',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Daily overdue invoice digest in Discuss, with reminder and escalation buttons',
    'description': """
Nabd Invoice Bot
================

Every working day the bot collects the customer invoices that are overdue by
more than the configured number of days and posts one digest per accountant in
Discuss. Each line of the digest has two buttons:

* **Send reminder**: sends the payment reminder e-mail to the customer,
* **Escalate**: posts the invoice to the manager with a review button.

Everything the bot does is logged on the invoice (chatter) and in the bot log.
    """,
    'author': 'yasser sherif',
    'license': 'LGPL-3',
    'depends': ['nabd_bot', 'account'],
    'data': [
        'security/ir.model.access.csv',
        'data/nabd_invoice_data.xml',
        'views/nabd_invoice_templates.xml',
        'views/nabd_invoice_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
}
