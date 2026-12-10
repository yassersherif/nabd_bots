# -*- coding: utf-8 -*-
{
    'name': 'Nabd Approval Bot',
    'version': '19.0.1.0.0',
    'category': 'Productivity/Discuss',
    'summary': 'Approve or reject a change from a Discuss message',
    'description': """
Nabd Approval Bot
=================

A generic approval request: who must approve, which record, which field, the
old and the new value, and why.

The approver receives a Discuss message with the details and two buttons,
**Approve** and **Reject**. Approving writes the new value on the record with
the rights of the approver and logs the decision on the record and in the
request. Nothing is applied before the approval.

The **Request approval** button is added on the sale order and on the purchase
order; the request can also be created from the Nabd menu for any record.
    """,
    'author': 'yasser sherif',
    'license': 'LGPL-3',
    'depends': ['nabd_bot', 'sale', 'purchase'],
    'data': [
        'security/ir.model.access.csv',
        'data/nabd_approval_data.xml',
        'views/nabd_approval_templates.xml',
        'views/nabd_approval_views.xml',
        'views/sale_order_views.xml',
        'views/purchase_order_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
}
