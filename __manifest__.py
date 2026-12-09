# -*- coding: utf-8 -*-
{
    'name'     : 'InfoSaône - Module Odoo 20 kMyMoney',
    'version'  : '20.0.0.1',
    'author'   : 'InfoSaône',
    'category' : 'InfoSaône',
    'description': """
InfoSaône - Module Odoo 20 kMyMoney
===================================
""",
    'maintainer' : 'InfoSaône',
    'website'    : 'http://www.infosaone.com',
    'depends'    : [
        'base',

        # Menus masqués (views/menu.xml)
        'mail',                         # Discussion
    ],
    'data' : [
        'security/res.groups.xml',
        'security/ir.access.csv',
        'views/res_company_view.xml',
        'views/is_kmymoney_view.xml',
        'views/is_kmymoney_report_view.xml',
        'views/is_suivi_sante_view.xml',
        'views/is_impot_view.xml',
        'report/solde_par_mois_report.xml',
        'report/solde_par_an_report.xml',
        'report/solde_par_operation_report.xml',
        'views/menu.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'is_kmymoney20/static/src/css/style.css',
        ],
    },
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
