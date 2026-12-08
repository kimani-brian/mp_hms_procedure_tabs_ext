# -*- coding: utf-8 -*-
{
    'name': 'MobiPine HMS Procedure Department Tabs',
    'version': '19.0.1.0.0',
    'category': 'Accounting/Accounting',
    'summary': 'Split the Procedure department into Dental, Dermatology/Aesthetic, '
               'General and Optical procedures',
    'description': """
Splits the single Procedure department of the HMS Department report into four
departments, without editing mp_finance_insights_ext or mp_hms_dept_report_ext:

* Dental Procedure
* Dermatology / Aesthetic Procedure
* General Procedures (the existing Procedure department, renamed)
* Optical Procedures

The three specific departments are selected by product category, so a line in
All / Services / Dental, All / Services / Dermatology or All / Services / Optical
goes there before the line's HMS source type is considered. Every other procedure
line stays in General Procedures through its 'procedure' source type.

Only service categories are mapped. All / Products / Dental is deliberately left
alone: dental consumables sold through the pharmacy stay in Pharmacy.

Uninstalling restores the department's original name and removes the added
departments. It does not touch any invoice or accounting data.
""",
    'depends': [
        'mp_finance_insights_ext',
        'mp_hms_dept_report_ext',
    ],
    'data': [
        'data/procedure_departments.xml',
    ],
    'post_init_hook': 'post_init_hook',
    'uninstall_hook': 'uninstall_hook',
    'author': 'MobiPine Limited',
    'website': 'https://mobipine.com',
    'license': 'LGPL-3',
    'installable': True,
    'application': False,
    'auto_install': False,
}
