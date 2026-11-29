# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'website': 'https://vertel.se/apps/odoo-agreement/agreement_gdpr',
    'name': 'Agreement: GDPR Bridge',
    'summary': "Links agreements to GDPR inventories and monitors their validity.",
    'version': '18.0.1.0.0',
    'category': 'Agreement',
    'author': 'Vertel Sverige AB',
    # agreement_legal, not agreement: without it an agreement has no version
    # (only start and end dates), and a DPA that cannot say which version is
    # in force cannot be acknowledged against. See OCA agreement_legal
    # create_new_version(), which keeps the previous version as an inactive
    # copy — so _get_agreement_coverage() only ever sees current ones.
    # gdpr_inventory_ack is here so the acknowledgement coverage can be shown
    # next to the agreement status: "do you have a processing agreement" and
    # "does the person doing this know what it allows" are asked together.
    # The cost is that everyone installing the bridge also gets document_ack
    # and hr. That is accepted — an inventory without a responsible person is
    # not a thing, and the acknowledgement is the point of the bridge.
    'depends': ['agreement_legal', 'gdpr_inventory', 'gdpr_inventory_ack'],
    'description': '''
GDPR Bridge
===========

    Links the agreements that govern a processing activity to the GDPR
    inventory that records it.

    Features:

        - Agreement types for the GDPR instrument set: data processing
          agreement (Art. 28), standard contractual clauses (Art. 46),
          joint controller arrangement (Art. 26) and confidentiality
          undertaking.
        - ``agreement_ids`` on ``gdpr.inventory`` and the
          ``gdpr_inventory_ids`` inverse on ``agreement``.
        - A warning on the inventory when a processing agreement is
          missing or about to expire.
        - Activation is refused when a linked agreement has expired.
    ''',
    'data': [
        'data/agreement_type_data.xml',
        'views/gdpr_inventory_views.xml',
        'views/agreement_views.xml',
        'views/gdpr_inventory_ack_views.xml',
        'data/agreement_gdpr_cron.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
