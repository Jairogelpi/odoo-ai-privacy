# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

import hashlib
import hmac

from psycopg2.errors import UniqueViolation

from odoo import api, fields, models
from odoo.exceptions import ConcurrencyError


class AiPrivacySession(models.Model):
    _inherit = "ai.privacy.session"

    @api.model
    def _scope_session_key(self, scope_key):
        """Return the key of the session of a conversation, for the current user.

        Every process derives the same one from the secret of the database.
        """
        secret = self.env["ir.config_parameter"].sudo().get_str("database.secret")
        return hmac.new(
            (secret or "").encode(),
            f"ai_privacy_guard.scope:{self.env.uid}:{scope_key}".encode(),
            hashlib.sha256,
        ).hexdigest()

    @api.model
    def _open_scope(self, scope_key):
        """Start the session of a conversation, in place of its expired one."""
        key = self._scope_session_key(scope_key)
        digest = self._hash_key(key)
        self.sudo().search(
            [("key_digest", "=", digest), ("expire_at", "<=", fields.Datetime.now())]
        ).unlink()
        try:
            with self.env.cr.savepoint():
                self.sudo().create(
                    {
                        "key_digest": digest,
                        "user_id": self.env.uid,
                        "company_id": self.env.company.id,
                        "payload": self._encrypt_data(key, {}),
                        "expire_at": self._next_expiry(),
                    }
                )
        except UniqueViolation as err:
            # Another process opened it at the same time: Odoo tries again.
            raise ConcurrencyError("The privacy session was opened twice.") from err
        return key
