# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

from psycopg2 import OperationalError

from odoo import models
from odoo.exceptions import ConcurrencyError, UserError

from ..tools.message_scrubber import scrub_structured_value
from ..tools.turn_session import (
    CONTEXT_SOURCE_MCP,
    has_active_turn,
    scoped_privacy_turn,
)


class IrActionsServerPrivacy(models.Model):
    _inherit = "ir.actions.server"

    def _ai_tool_run(self, records, arguments, tools_context):
        """Protect MCP and standalone AI tool executions with Privacy Guard."""
        if has_active_turn(self.env):
            return super()._ai_tool_run(records, arguments, tools_context)

        scope_key = f"mcp:{self.env.uid}:{self.env.company.id}"
        with scoped_privacy_turn(
            self.env, scope_key, context_source=CONTEXT_SOURCE_MCP
        ) as turn:
            restored_args = turn.restore_structured(self.env, arguments)
            try:
                result = super()._ai_tool_run(records, restored_args, tools_context)
            except (ConcurrencyError, OperationalError):
                raise
            except Exception as err:
                # The MCP server answers with the text of the error.
                kind = type(err) if isinstance(err, UserError) else ValueError
                raise kind(self._ai_privacy_clean_error(turn, err)) from err
            return scrub_structured_value(self.env, turn, result)

    def _ai_privacy_clean_error(self, turn, err):
        try:
            with self.env.cr.savepoint():
                return str(turn.scrub_text(self.env, str(err)))
        except Exception:  # noqa: BLE001
            # E.g. after a failed query. It is safer to say less.
            return self.env._("The tool failed.")
