# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

from odoo import models


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _ai_privacy_search_names(self, names):
        """Leave out the contacts that Odoo creates for its agents.

        They are nobody, and words like "agent" are all over its instructions.
        """
        partners = super()._ai_privacy_search_names(names)
        agents = self.env["ai.agent"].sudo().with_context(active_test=False)
        agents = agents.search([("partner_id", "in", partners.ids)])
        return partners - agents.partner_id.filtered(
            lambda partner: not (partner.email or partner.phone or partner.user_ids)
        )
