# -*- coding: utf-8 -*-
{
    'name': 'Nabd Onboarding Bot',
    'version': '19.0.1.0.0',
    'category': 'Human Resources/Employees',
    'summary': 'Day-by-day onboarding tasks delivered in Discuss, with confirmation and reminders',
    'description': """
Nabd Onboarding Bot
===================

When an employee is created (or when an onboarding is started by hand), the bot
takes the onboarding plan, turns it into one step per day and delivers each
step to the new employee in Discuss on its day.

Every message has a **Confirm** button. The step is marked as done when the
employee confirms it, and the bot sends a reminder if a step stays unconfirmed
for too long. The HR contact is warned when the onboarding is complete.
    """,
    'author': 'yasser sherif',
    'license': 'LGPL-3',
    'depends': ['nabd_bot', 'hr'],
    'data': [
        'security/ir.model.access.csv',
        'data/nabd_onboarding_data.xml',
        'views/nabd_onboarding_templates.xml',
        'views/nabd_onboarding_views.xml',
        'views/res_config_settings_views.xml',
    ],
    'installable': True,
    'application': False,
}
