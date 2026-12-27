# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

import base64
import json
import re
import uuid
from datetime import timedelta
from unittest.mock import patch

from odoo import Command, fields
from odoo.exceptions import AccessError, UserError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..tools import turn_session
from ..tools.message_scrubber import scrub_completion_payload

SYNC_PATH = "odoo.addons.ai.models.ai_session.call_odoo_ai"
PDF = b"%PDF-1.4 Azahar Distribuciones"
PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJ"
    "RU5ErkJggg=="
)
NAME = "Azahar Distribuciones"


@tagged("post_install", "-at_install")
class TestNativeAiFlow(TransactionCase):
    """What the chat, the files and the MCP server of Odoo Enterprise do alone."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env["ai.privacy.policy"].search([]).active = False
        cls.env["ai.privacy.policy"].create(
            {
                "name": "Contacts",
                "model_id": cls.env["ir.model"]._get_id("res.partner"),
                "rule_ids": [
                    Command.create(
                        {
                            "field_id": cls.env["ir.model.fields"]
                            ._get("res.partner", "name")
                            .id,
                            "action": "pseudonymize",
                            "token_prefix": "CLIENTE",
                        }
                    )
                ],
            }
        )
        cls.partner = cls.env["res.partner"].create({"name": NAME, "city": "Sevilla"})
        cls.agent = cls.env["ai.agent"].create({"name": "Agent"})

    def _attach(self, name, raw, mimetype):
        return self.env["ir.attachment"].create(
            {"name": name, "raw": raw, "mimetype": mimetype}
        )

    def _payload_of(self, parts):
        """Return what a question with these parts sends to the provider."""
        sent = []

        def answer(_env, _route, params, **_kwargs):
            sent.append(json.dumps(params, default=str, ensure_ascii=False))
            return {
                "result": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": "ok"}],
                    "provider_metadata": {},
                }
            }

        with patch(SYNC_PATH, side_effect=answer):
            self.agent._generate_single_response(
                [{"type": "text", "text": "Resume"}, *parts]
            )
        return sent[0]

    def test_files_of_the_chat_are_not_sent(self):
        files = self._attach(
            f"Contrato {NAME}.pdf", PDF, "application/pdf"
        ) + self._attach("dni.png", PNG, "image/png")
        message = self.env["mail.message"].create(
            {"body": "Mira esto", "attachment_ids": [Command.set(files.ids)]}
        )
        payload = self._payload_of(message._convert_to_parts())
        self.assertNotIn("inline_data", payload)
        self.assertNotIn(base64.b64encode(PDF).decode(), payload)
        self.assertNotIn(NAME, payload)
        self.assertIn("Mira esto", payload)

    def test_files_can_be_allowed_but_not_their_names(self):
        self.env["ir.config_parameter"].sudo().set_bool(
            "ai_privacy_guard_ai.block_file_attachments", False
        )
        file = self._attach(f"Contrato {NAME}.pdf", PDF, "application/pdf")
        payload = self._payload_of(file._ai_read()[1])
        self.assertIn(base64.b64encode(PDF).decode(), payload)
        self.assertNotIn(NAME, payload)

    def test_images_made_by_the_ai_stay_in_the_history(self):
        image = {"type": "inline_data", "mimetype": "image/png", "data": "AAAA"}
        history = [
            {"role": "assistant", "content": [image]},
            {"role": "user", "content": [image]},
        ]
        sent, _instructions = scrub_completion_payload(
            self.env, turn_session.get_or_create_turn(self.env)[0], history, ""
        )
        self.assertEqual(sent[0]["content"], [image])
        self.assertEqual(sent[1]["content"][0]["type"], "text")

    def test_file_read_by_a_tool(self):
        """A tool may return a file inside its result."""
        file = self._attach(f"Contrato {NAME}.pdf", PDF, "application/pdf")
        result = {"type": "tool_result", "tool_call_id": "1", "tool_name": "read"}
        payload = self._payload_of([{**result, "result": file._ai_read()[1]}])
        self.assertNotIn(base64.b64encode(PDF).decode(), payload)
        self.assertNotIn(NAME, payload)

    def test_who_is_asking(self):
        """Without a policy of the users, the chat works and does not name them."""
        vals, _parts, _checksums = self.env.user._ai_read(["name", "partner_id"])
        self.assertEqual(vals, [{"id": self.env.uid}])

    def _start_chat(self):
        session = (
            self.env["ai.session"]
            .sudo()
            .create(
                {
                    "agent_id": self.agent.id,
                    "channel_id": self.agent._create_ai_chat_channel().id,
                }
            )
        )
        session._submit_agent_request(
            [{"type": "text", "text": f"¿Dónde está {NAME}?"}]
        )
        sent = json.dumps(session.request_payload, ensure_ascii=False)
        self.assertNotIn(NAME, sent)
        return session, re.search(r"\[CLIENTE_\d+\]", sent)[0]

    def test_answer_received_by_another_worker(self):
        """The provider answers by webhook, to whichever process is free.

        So nothing of the conversation may depend on the memory of a process.
        """
        session, token = self._start_chat()
        session._process_completion_result(
            {
                "result": {
                    "role": "assistant",
                    "content": [{"type": "text", "text": f"{token} está en Sevilla"}],
                    "provider_metadata": {},
                }
            }
        )
        stored = json.dumps(session._get_history()[-1], ensure_ascii=False)
        self.assertIn(f"{NAME} está en Sevilla", stored)
        self.assertNotIn(token, stored)

    def _run_mcp_tool(self, code, **arguments):
        tool = self.env["ir.actions.server"].create(
            {
                "name": "Tool",
                "ai_tool_name": f"tool_{uuid.uuid4().hex}",
                "model_id": self.env["ir.model"]._get_id("ai.tool"),
                "state": "code",
                "use_in_ai": True,
                "code": code,
            }
        )
        return tool._ai_tool_run(
            self.env["ai.tool"], arguments, {"tool_request_confirmed": True}
        )

    def _find_with_mcp(self):
        found = self._run_mcp_tool(
            "ai['result'] = record._ai_tool_search('res.partner', domain=domain, "
            "fields=['name'])",
            domain=f"[('id', '=', {self.partner.id})]",
        )
        return found["response"]["records"][0]["name"]

    def _comment_with_mcp(self, text):
        self._run_mcp_tool(
            "env['res.partner'].browse(partner_id).write({'comment': text})",
            partner_id=self.partner.id,
            text=text,
        )

    def test_mcp_calls_served_by_different_workers(self):
        """A token given by one call is understood, not written, by the next one."""
        token = self._find_with_mcp()
        self.assertRegex(token, r"^\[CLIENTE_\d+\]$")
        self._comment_with_mcp(f"Llamar a {token}")
        self.assertIn(f"Llamar a {NAME}", self.partner.comment)

    def test_mcp_session_starts_again_when_it_expires(self):
        self._find_with_mcp()
        sessions = self.env["ai.privacy.session"].sudo().search([])
        sessions.expire_at = fields.Datetime.now() - timedelta(minutes=1)
        token = self._find_with_mcp()
        self._comment_with_mcp(f"Llamar a {token}")
        self.assertIn(f"Llamar a {NAME}", self.partner.comment)

    def test_mcp_session_of_each_user(self):
        user = new_test_user(self.env, "aipg_mcp", groups="base.group_user")
        sessions = self.env["ai.privacy.session"]
        self.assertNotEqual(
            sessions._scope_session_key("session:1"),
            sessions.with_user(user)._scope_session_key("session:1"),
        )

    def test_errors_of_the_tools(self):
        """The MCP server answers with the text of the error."""
        with self.assertRaises(UserError) as error:
            self._run_mcp_tool(f"raise UserError('{NAME} está bloqueado')")
        self.assertNotIn(NAME, str(error.exception))
        self.assertIn("está bloqueado", str(error.exception))

    def test_chat_of_an_ordinary_user(self):
        """Only administrators can read the sessions, but everybody has a chat."""
        user = new_test_user(self.env, "aipg_chat", groups="base.group_user")
        session = self.env["ai.session"].create({"agent_id": self.agent.id})
        expected = session._privacy_scope_key()
        self.env.invalidate_all()
        self.assertEqual(session.with_user(user)._privacy_scope_key(), expected)

    def test_agents_are_not_people(self):
        """Odoo creates a contact for each agent: "agent" is not the name of anybody."""
        self.agent.name = "Lead Agent"
        turn, _ephemeral = turn_session.get_or_create_turn(self.env)
        text = "agent_protocol sets the tone of this agent. Ask the Lead Agent."
        self.assertEqual(turn.scrub_text(self.env, text), text)
        # Unless it is the contact of somebody.
        self.agent.partner_id.email = "lead@example.com"
        turn = turn_session.TurnState()
        self.assertNotIn("Lead Agent", turn.scrub_text(self.env, text))

    def test_errors_keep_their_type(self):
        """Odoo shows an error of access in another way than an unexpected one."""
        for code, error in (
            ("raise UserError('no')", UserError),
            ("env['ai.session'].with_user(user_id).search([])", AccessError),
            ("int('a')", ValueError),
        ):
            with self.subTest(code=code), self.assertRaises(Exception) as raised:
                self._run_mcp_tool(code, user_id=self.env.ref("base.public_user").id)
            self.assertIs(type(raised.exception), error)
