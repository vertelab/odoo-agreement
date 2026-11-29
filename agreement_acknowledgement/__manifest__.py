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

{
    'name': 'Agreement: Acknowledgement',
    'version': '1.0',
    # Version ledger: 18.0 = Odoo version. 1 = Major. Non regressionable code.
    # 0 = Minor. 1 = Bug fixes
    'summary': 'Who in the organisation has read the agreement now in force.',
    'category': 'Agreement',
    'description': '''
Agreement Acknowledgement
=========================

    A valid agreement that nobody has read is compliance on paper. Article
    28.3 requires the processor to act on documented instructions, and Article
    32 requires that the people performing the processing have appropriate
    competence. An organisation whose data processing agreement is current but
    whose staff do not know its limits is documented, not compliant.

    This module makes an agreement an acknowledgeable document. It depends on
    agreement_legal because the base agreement model has no version — only
    start and end dates. Without agreement_legal there is nothing to
    acknowledge against but "the agreement" as an abstraction, which is the
    meaningless tick this whole model was built to replace.

    The version marker is the business version, not the revision:

        version    'v2'      compared
        revision   'v2.7'    stored as a trace, never compared

    agreement_legal bumps revision on every write, including a typo fix in a
    description. Comparing on it would make every acknowledgement stale the
    moment someone corrected a comma.

    Deliberately NOT included: any approval workflow. This module records that
    a person has read the agreement, never that the organisation has accepted
    it. Approval belongs to base_tier_validation, which is already used in
    four repos. Mixing the two produces half a workflow engine inside a
    document ledger.

    Features:

        - agreement implements document.acknowledgement.source
        - Acknowledgement block on the agreement form
        - Coverage: who is missing, who is stale, who is current
        - Outstanding count per employee
    ''',
    'author': 'Vertel Sverige AB',
    'website': 'https://vertel.se/apps/odoo-agreement/agreement_acknowledgement',
    'license': 'AGPL-3',
    'depends': [
        'agreement_legal',
        'document_ack',
    ],
    'data': [
        'views/agreement_views.xml',
    ],
    'application': False,
    'installable': True,
    'auto_install': False,
}
