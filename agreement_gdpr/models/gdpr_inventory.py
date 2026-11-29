from datetime import timedelta

from odoo import api, fields, models, _
from odoo.exceptions import UserError

# Days before an agreement's end date at which the inventory starts warning.
# Open question 2 in design.md: 30 days.
EXPIRY_WARNING_DAYS = 30

# Agreement types that satisfy the requirement for a written contract with a
# processor. A confidentiality undertaking does not govern a processing
# activity on its own, so it is not part of this set.
PROCESSING_AGREEMENT_TYPE_XMLIDS = (
    'agreement_gdpr.agreement_type_dpa',
    'agreement_gdpr.agreement_type_scc',
    'agreement_gdpr.agreement_type_joint_controller',
)


class GdprInventory(models.Model):
    _inherit = 'gdpr.inventory'

    agreement_ids = fields.Many2many(
        comodel_name='agreement',
        relation='gdpr_inventory_agreement_rel',
        column1='gdpr_id',
        column2='agreement_id',
        string='Agreements',
        tracking=True,
        help="The agreements that govern this processing activity, in "
             "particular the data processing agreement required by "
             "Article 28.",
    )
    agreement_state = fields.Selection(
        selection=[
            ('ok', 'Valid'),
            ('missing', 'Missing'),
            ('expiring', 'Expiring'),
            ('expired', 'Expired'),
        ],
        string='Agreement Status',
        compute='_compute_agreement_state',
        compute_sudo=True,
        store=True,
        help="Valid: a valid processing agreement covers this activity. "
             "Missing: no processing agreement is linked. Expiring: the "
             "covering agreement ends within the warning window. Expired: "
             "the coverage has lapsed.",
    )
    agreement_warning = fields.Html(
        string='Agreement Warning',
        compute='_compute_agreement_state',
        compute_sudo=True,
        sanitize=False,
    )
    agreement_notified_state = fields.Selection(
        selection=[
            ('expiring', 'Expiring'),
            ('expired', 'Expired'),
        ],
        string='Notified Agreement Status',
        copy=False,
        readonly=True,
        help="The agreement status last reported to the responsible officer. "
             "The expiry cron notifies only when the status changes.",
    )

    @api.model
    def _get_processing_agreement_types(self):
        return self.env['agreement.type'].browse([
            ref.id for ref in (
                self.env.ref(xmlid, raise_if_not_found=False)
                for xmlid in PROCESSING_AGREEMENT_TYPE_XMLIDS
            ) if ref
        ])

    def _get_agreement_coverage(self):
        """Partition the linked processing agreements by validity.

        ``valid`` holds the agreements that still cover the processing; an
        expired agreement that a renewal has replaced is therefore not
        blocking. ``expired`` is only consulted when nothing valid is left.
        """
        self.ensure_one()
        today = fields.Date.context_today(self)
        warning_limit = today + timedelta(days=EXPIRY_WARNING_DAYS)
        processing = self.agreement_ids.filtered(
            lambda a: a.agreement_type_id in self._get_processing_agreement_types())
        expired = processing.filtered(
            lambda a: a.end_date and a.end_date < today)
        valid = processing - expired
        return {
            'processing': processing,
            'valid': valid,
            'expired': expired,
            'expiring': valid.filtered(
                lambda a: a.end_date and a.end_date <= warning_limit),
        }

    @api.depends(
        'role',
        'recipient_category_ids',
        'agreement_ids',
        'agreement_ids.end_date',
        'agreement_ids.agreement_type_id',
    )
    def _compute_agreement_state(self):
        for inventory in self:
            coverage = inventory._get_agreement_coverage()
            if coverage['valid']:
                inventory.agreement_state = (
                    'expiring' if coverage['expiring'] else 'ok')
            elif coverage['expired']:
                inventory.agreement_state = 'expired'
            else:
                inventory.agreement_state = 'missing'
            inventory.agreement_warning = (
                inventory._get_agreement_warning(coverage))

    def _get_agreement_warning(self, coverage):
        """Return the Html warning for this inventory, or False.

        Only the situations the specification requires are reported: an
        expired or expiring agreement, a processor without a processing
        agreement, and disclosed recipient categories without one. An
        inventory that is a controller and discloses nothing to a recipient
        needs no agreement, so it stays silent even though its
        ``agreement_state`` is ``missing``.
        """
        self.ensure_one()
        messages = []
        if coverage['expired']:
            messages.append(_(
                "The processing agreement %(names)s has expired. This "
                "inventory cannot be activated until a valid agreement is "
                "linked.",
                names=", ".join(coverage['expired'].mapped('display_name')),
            ))
        if coverage['expiring']:
            messages.append(_(
                "The processing agreement %(names)s expires within "
                "%(days)s days. Renew it before it lapses.",
                names=", ".join(coverage['expiring'].mapped('display_name')),
                days=EXPIRY_WARNING_DAYS,
            ))
        if not coverage['processing']:
            if self.role == 'processor':
                messages.append(_(
                    "This inventory records processing as a processor but no "
                    "processing agreement (Article 28) is linked.",
                ))
            if self.recipient_category_ids:
                messages.append(_(
                    "Personal data is disclosed to the recipient categories "
                    "%(categories)s but no processing agreement is linked.",
                    categories=", ".join(
                        self.recipient_category_ids.mapped('name')),
                ))
        return "<br/>".join(messages) or False

    def _check_agreement_not_expired(self):
        """Refuse activation when the linked processing agreements have lapsed.

        A missing agreement never raises — see design.md D1.
        """
        for inventory in self:
            coverage = inventory._get_agreement_coverage()
            if coverage['valid'] or not coverage['expired']:
                continue
            raise UserError(_(
                "Cannot activate %(inventory)s: the processing agreement "
                "%(agreements)s has expired. Link a valid agreement first.",
                inventory=inventory.name,
                agreements=", ".join(
                    coverage['expired'].mapped('display_name')),
            ))

    def write(self, vals):
        # gdpr.inventory sets state directly — there is no action_activate —
        # so the guard lives here. It fires only on an explicit transition to
        # 'active', and only for an expired agreement. A missing agreement
        # warns, it never blocks (design.md D1, open question 1).
        if vals.get('state') == 'active':
            self.filtered(
                lambda inventory: inventory.state != 'active'
            )._check_agreement_not_expired()
        return super().write(vals)

    @api.model
    def _cron_agreement_expiry_notify(self):
        """Refresh the agreement state and notify the responsible officer.

        ``agreement_state`` is stored but depends on today's date, so it goes
        stale as agreements approach their end date. The cron recomputes it
        before reading, and only notifies on a change of state so the officer
        is not mailed every day for the same lapse.
        """
        inventories = self.search([
            ('agreement_ids', '!=', False),
        ])
        inventories._compute_agreement_state()
        for inventory in inventories:
            state = inventory.agreement_state
            if state not in ('expiring', 'expired'):
                # Renewal lifts the lapse; forget the notice so a later lapse
                # is reported again.
                if inventory.agreement_notified_state:
                    inventory.agreement_notified_state = False
                continue
            if not inventory.user_id or not inventory.agreement_warning:
                continue
            if inventory.agreement_notified_state == state:
                continue
            inventory.message_post(
                body=inventory.agreement_warning,
                partner_ids=inventory.user_id.partner_id.ids,
                subtype_xmlid='mail.mt_note',
            )
            inventory.agreement_notified_state = state
