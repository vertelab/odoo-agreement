# -*- coding: utf-8 -*-
##############################################################################
#
#    Copyright (C) 2026 Vertel Sverige AB (<https://vertel.se>).
#
#    This program is free software: you can redistribute it and/or modify
#    it under the terms of the GNU Affero General Public License as
#    published by the Free Software Foundation, either version 3 of the
#    License, or (at your option) any later version.
#
#    This program is distributed in the hope that it will be useful,
#    but WITHOUT ANY WARRANTY; without even the implied warranty of
#    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#    GNU Affero General Public License for more details.
#
#    You should have received a copy of the GNU Affero General Public License
#    along with this program.  If not, see <http://www.gnu.org/licenses/>.
#
##############################################################################

from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestAgreementAcknowledgement(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Ack = cls.env["document.acknowledgement"]
        cls.Agreement = cls.env["agreement"]
        cls.employee = cls.env["hr.employee"].create({"name": "Test Reader"})
        cls.agreement = cls.Agreement.create({
            "name": "Data Processing Agreement",
            "code": "DPA-TEST",
        })

    def test_agreement_is_a_source(self):
        source = self.env["document.acknowledgement.source"]
        self.assertTrue(source._ack_is_source("agreement"))

    def test_version_label_is_the_business_version(self):
        self.agreement.version = 2
        self.assertEqual(self.agreement._ack_version_label(), "v2")

    def test_detail_carries_the_revision(self):
        self.agreement.version = 2
        self.agreement.revision = 7
        self.assertEqual(self.agreement._ack_version_detail(), "v2.7")

    def test_acknowledgement_records_the_version(self):
        self.agreement.version = 1
        ack = self.Ack.create({
            "employee_id": self.employee.id,
            "source": "agreement,%s" % self.agreement.id,
            "state": "done",
        })
        self.assertEqual(ack.version, "v1")
        # revision is already 1 after create — which is exactly why it is
        # stored as a trace and never compared.
        self.assertTrue(ack.version_detail.startswith("v1."))
        self.assertFalse(ack.is_stale)

    def test_new_version_makes_the_acknowledgement_stale(self):
        self.agreement.version = 1
        ack = self.Ack.create({
            "employee_id": self.employee.id,
            "source": "agreement,%s" % self.agreement.id,
            "state": "done",
        })
        self.agreement.version = 2
        ack.env.invalidate_all()
        self.assertTrue(ack.is_stale)
        self.assertEqual(ack.current_version, "v2")

    def test_revision_alone_does_not_make_it_stale(self):
        """A typo fix bumps revision, not version. That must not go stale."""
        self.agreement.version = 1
        ack = self.Ack.create({
            "employee_id": self.employee.id,
            "source": "agreement,%s" % self.agreement.id,
            "state": "done",
        })
        self.agreement.revision = 5
        ack.env.invalidate_all()
        self.assertFalse(ack.is_stale)

    def test_coverage_separates_missing_from_stale(self):
        self.agreement.version = 1
        role = self.env.ref("document_ack.role_all_staff")
        self.agreement.ack_required_role_ids = [(6, 0, role.ids)]
        self.employee.ack_role_ids = [(6, 0, role.ids)]

        coverage = self.agreement._acknowledgement_coverage()
        self.assertIn(self.employee, coverage["missing"])

        self.Ack.create({
            "employee_id": self.employee.id,
            "source": "agreement,%s" % self.agreement.id,
            "state": "done",
        })
        coverage = self.agreement._acknowledgement_coverage()
        self.assertIn(self.employee, coverage["ok"])

        self.agreement.version = 2
        self.agreement.env.invalidate_all()
        coverage = self.agreement._acknowledgement_coverage()
        self.assertIn(self.employee, coverage["stale"])
