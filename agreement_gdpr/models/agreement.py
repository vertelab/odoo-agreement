from odoo import fields, models


class Agreement(models.Model):
    _inherit = 'agreement'

    gdpr_inventory_ids = fields.Many2many(
        comodel_name='gdpr.inventory',
        relation='gdpr_inventory_agreement_rel',
        column1='agreement_id',
        column2='gdpr_id',
        string='GDPR Inventories',
        help="The processing activities this agreement governs.",
    )
