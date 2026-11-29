from datetime import timedelta
from itertools import count

from odoo import fields
from odoo.exceptions import UserError
from odoo.tests import tagged, TransactionCase


@tagged('post_install', '-at_install')
class TestAgreementGdpr(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.dpa_type = cls.env.ref('agreement_gdpr.agreement_type_dpa')
        cls.scc_type = cls.env.ref('agreement_gdpr.agreement_type_scc')
        cls.confidentiality_type = cls.env.ref(
            'agreement_gdpr.agreement_type_confidentiality')
        cls.partner = cls.env['res.partner'].create({'name': 'Processor AB'})
        cls.category = cls.env['gdpr.category'].create({'name': 'Customers'})
        cls.lawsection = cls.env.ref('gdpr_inventory.lawfullness_contract')
        cls.recipient_category = cls.env['gdpr.recipient_category'].create({
            'name': 'IT suppliers',
        })
        cls.agreement_code = count(1)

    def _create_inventory(self, **vals):
        values = {
            'name': 'Customer records',
            'category': self.category.id,
            'lawsection_id': self.lawsection.id,
            'purpose_limitation': 'Order fulfilment',
            'user_id': self.env.user.id,
        }
        values.update(vals)
        return self.env['gdpr.inventory'].create(values)

    def _create_agreement(self, agreement_type=None, end_date=None, **vals):
        values = {
            'code': 'AGR-%s' % next(self.agreement_code),
            'name': 'Processing agreement',
            'partner_id': self.partner.id,
            'agreement_type_id': (agreement_type or self.dpa_type).id,
            'end_date': end_date,
        }
        values.update(vals)
        return self.env['agreement'].create(values)

    def test_agreement_types_exist(self):
        self.assertEqual(self.dpa_type.domain, 'purchase')
        self.assertEqual(self.scc_type.domain, 'purchase')
        self.assertEqual(self.confidentiality_type.domain, 'purchase')
        self.assertIn('Article 28', self.dpa_type.name)
        self.assertIn('Article 46', self.scc_type.name)
        self.assertIn(
            'Article 26',
            self.env.ref('agreement_gdpr.agreement_type_joint_controller').name)

    def test_link_is_bidirectional(self):
        inventory = self._create_inventory()
        agreement = self._create_agreement()
        inventory.agreement_ids = [(6, 0, agreement.ids)]
        self.assertEqual(agreement.gdpr_inventory_ids, inventory)
        self.assertEqual(inventory.agreement_ids, agreement)

    def test_one_agreement_covers_two_inventories(self):
        agreement = self._create_agreement()
        first = self._create_inventory(name='First')
        second = self._create_inventory(name='Second')
        (first | second).write({'agreement_ids': [(6, 0, agreement.ids)]})
        self.assertEqual(len(agreement.gdpr_inventory_ids), 2)
        self.assertEqual(
            self.env['agreement'].search_count(
                [('gdpr_inventory_ids', 'in', (first | second).ids)]), 1)
        self.assertEqual(first.agreement_state, 'ok')
        self.assertEqual(second.agreement_state, 'ok')

    def test_processor_without_agreement_warns_and_activates(self):
        inventory = self._create_inventory(role='processor')
        self.assertEqual(inventory.agreement_state, 'missing')
        self.assertIn('Article 28', inventory.agreement_warning)
        inventory.write({'state': 'active'})
        self.assertEqual(inventory.state, 'active')

    def test_recipient_category_without_agreement_warns(self):
        inventory = self._create_inventory(
            recipient_category_ids=[(6, 0, self.recipient_category.ids)])
        self.assertEqual(inventory.agreement_state, 'missing')
        self.assertIn('IT suppliers', inventory.agreement_warning)

    def test_controller_without_recipients_is_silent(self):
        inventory = self._create_inventory()
        self.assertEqual(inventory.agreement_state, 'missing')
        self.assertFalse(inventory.agreement_warning)

    def test_expired_agreement_blocks_activation(self):
        agreement = self._create_agreement(
            end_date=fields.Date.today() - timedelta(days=1))
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.assertEqual(inventory.agreement_state, 'expired')
        with self.assertRaises(UserError):
            inventory.write({'state': 'active'})
        self.assertEqual(inventory.state, 'draft')

    def test_expiring_agreement_is_flagged(self):
        agreement = self._create_agreement(
            end_date=fields.Date.today() + timedelta(days=10))
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.assertEqual(inventory.agreement_state, 'expiring')
        self.assertIn(agreement.display_name, inventory.agreement_warning)

    def test_agreement_without_end_date_never_expires(self):
        agreement = self._create_agreement()
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.assertEqual(inventory.agreement_state, 'ok')
        self.assertFalse(inventory.agreement_warning)
        inventory.write({'state': 'active'})
        self.assertEqual(inventory.state, 'active')

    def test_confidentiality_undertaking_is_not_coverage(self):
        agreement = self._create_agreement(
            agreement_type=self.confidentiality_type)
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.assertEqual(inventory.agreement_state, 'missing')
        self.assertIn('Article 28', inventory.agreement_warning)

    def test_renewal_lifts_the_block(self):
        expired = self._create_agreement(
            end_date=fields.Date.today() - timedelta(days=1))
        renewal = self._create_agreement(
            code='AGR-RENEWAL',
            end_date=fields.Date.today() + timedelta(days=365))
        inventory = self._create_inventory(
            role='processor',
            agreement_ids=[(6, 0, (expired | renewal).ids)])
        self.assertEqual(inventory.agreement_state, 'ok')
        inventory.write({'state': 'active'})
        self.assertEqual(inventory.state, 'active')

    def test_cron_recomputes_stale_state_and_notifies_once(self):
        agreement = self._create_agreement(
            end_date=fields.Date.today() + timedelta(days=40))
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.assertEqual(inventory.agreement_state, 'ok')
        # Time passes: the end date is now inside the warning window. The
        # stored compute cannot see that, so the cron must recompute.
        agreement.end_date = fields.Date.today() + timedelta(days=5)
        self.env['gdpr.inventory']._cron_agreement_expiry_notify()
        self.assertEqual(inventory.agreement_state, 'expiring')
        self.assertEqual(inventory.agreement_notified_state, 'expiring')
        messages = len(inventory.message_ids)
        self.env['gdpr.inventory']._cron_agreement_expiry_notify()
        self.assertEqual(len(inventory.message_ids), messages)

    def test_cron_notifies_again_after_a_renewal_lapses(self):
        agreement = self._create_agreement(
            end_date=fields.Date.today() + timedelta(days=5))
        inventory = self._create_inventory(
            role='processor', agreement_ids=[(6, 0, agreement.ids)])
        self.env['gdpr.inventory']._cron_agreement_expiry_notify()
        self.assertEqual(inventory.agreement_notified_state, 'expiring')
        agreement.end_date = fields.Date.today() + timedelta(days=365)
        self.env['gdpr.inventory']._cron_agreement_expiry_notify()
        self.assertFalse(inventory.agreement_notified_state)
        agreement.end_date = fields.Date.today() + timedelta(days=5)
        messages = len(inventory.message_ids)
        self.env['gdpr.inventory']._cron_agreement_expiry_notify()
        self.assertEqual(inventory.agreement_notified_state, 'expiring')
        self.assertEqual(len(inventory.message_ids), messages + 1)
