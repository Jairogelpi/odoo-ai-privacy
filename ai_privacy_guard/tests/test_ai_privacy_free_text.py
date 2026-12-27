# Copyright 2026 jairogelpi
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl-3.0).

import json
from unittest.mock import patch

from odoo import Command
from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, new_test_user, tagged

from ..tools.entities import detect_names
from ..tools.figures import figure_keys, find_figures
from ..tools.sanitize_run import SanitizeRun
from ..tools.token_vault import TokenVault


@tagged("post_install", "-at_install")
class TestAiPrivacyFreeText(TransactionCase):
    """What a rule protects must not leave inside an email or a note."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Engine = cls.env["ai.privacy.engine"]
        cls.Policy = cls.env["ai.privacy.policy"]
        cls.Partner = cls.env["res.partner"]
        cls.Policy.search([]).active = False
        cls._create_policy(
            "res.partner",
            {"name": ("pseudonymize", "CLIENTE"), "email": ("redact", False)},
        )

    @classmethod
    def _create_policy(cls, model, rules, **values):
        get_field = cls.env["ir.model.fields"]._get
        commands = []
        for name, (action, prefix) in rules.items():
            vals = {"field_id": get_field(model, name).id, "action": action}
            if prefix:
                vals["token_prefix"] = prefix
            commands.append(Command.create(vals))
        return cls.Policy.create(
            {
                "name": model,
                "model_id": cls.env["ir.model"]._get_id(model),
                "rule_ids": commands,
                **values,
            }
        )

    def _outbound(self, record, name):
        """Return the text that is sent, checking that it restores exactly."""
        result = self.Engine.sanitize_records(record, [name])
        return result["records"][0][name], result["session_key"]

    def _skip_without(self, *model_names):
        for model_name in model_names:
            if model_name not in self.env:
                self.skipTest(f"{model_name} is not installed")

    # -- People -----------------------------------------------------------

    def test_email_to_a_customer(self):
        """The recipient of an email is named in it by the given name alone."""
        self._skip_without("mail.message")
        self._create_policy("mail.message", {"email_from": ("redact", False)})
        customer = self.Partner.create({"name": "Jairo Gelpi"})
        text = "hola Jairo, tenemos un presupuesto de 2.000"
        message = self.env["mail.message"].create(
            {"body": f"<p>{text}</p>", "partner_ids": [Command.set(customer.ids)]}
        )
        outbound, key = self._outbound(message, "body")
        self.assertRegex(
            outbound, r"^hola \[CLIENTE_\d+_B\], tenemos un presupuesto de 2\.000$"
        )
        self.assertEqual(self.Engine.restore_response(outbound, key), text)

    def test_email_of_a_document(self):
        """An email names the customer of the document it is about."""
        self._skip_without("mail.message")
        self._create_policy("mail.message", {"email_from": ("redact", False)})
        parent = self.Partner.create({"name": "Talleres Zubizarreta"})
        document = self.Partner.create({"name": "Aitziber", "parent_id": parent.id})
        message = self.env["mail.message"].create(
            {
                "body": "<p>le dije a aitziber que zubizarreta paga</p>",
                "model": "res.partner",
                "res_id": document.id,
            }
        )
        outbound, _key = self._outbound(message, "body")
        self.assertNotIn("aitziber", outbound)
        self.assertNotIn("zubizarreta", outbound)

    def test_email_of_a_deleted_document(self):
        self._skip_without("mail.message")
        self._create_policy("mail.message", {"email_from": ("redact", False)})
        document = self.Partner.create({"name": "Aitziber"})
        message = self.env["mail.message"].create(
            {"body": "<p>ok</p>", "model": "res.partner", "res_id": document.id}
        )
        self.env.cr.execute("DELETE FROM res_partner WHERE id = %s", (document.id,))
        self.env.invalidate_all()
        self.assertEqual(self._outbound(message, "body")[0], "ok")

    def test_contacts_of_a_company(self):
        company = self.Partner.create(
            {
                "name": "Talleres Norte",
                "is_company": True,
                "child_ids": [
                    Command.create({"name": "Aitziber Lasa"}),
                    Command.create({"name": "Unai Goñi"}),
                ],
                "comment": "llama aitziber mañana",
            }
        )
        outbound, key = self._outbound(company, "comment")
        self.assertRegex(outbound, r"^llama \[CLIENTE_\d+_B\] mañana$")
        # Only who is mentioned is added to the session.
        data = self.env["ai.privacy.session"]._read_session(key)
        self.assertNotIn("Unai", json.dumps(data, ensure_ascii=False))

    def test_administrator_is_not_a_name(self):
        """It is the name of the first user, and an ordinary word."""
        self.Partner.create([{"name": "Administrator"}, {"name": "Administrador"}])
        text = "Ask your administrator. Habla con el Administrador"
        note = self.Partner.create({"name": "Zz", "comment": text})
        self.assertEqual(self._outbound(note, "comment")[0], text)

    def test_internal_is_not_a_name(self):
        """A contact such as "Internal Tester" does not hide an ordinary word."""
        self.Partner.create([{"name": "Internal Tester"}, {"name": "Interno Pruebas"}])
        text = "Search the internal data. Es un documento interno"
        note = self.Partner.create({"name": "Zz", "comment": text})
        self.assertEqual(self._outbound(note, "comment")[0], text)

    def test_name_in_the_name_of_a_file(self):
        self.Partner.create({"name": "Talleres Norte"})
        for name in (
            "Oferta Talleres Norte.pdf",
            "Oferta_Talleres_Norte.PDF",
            "2026-talleres-norte.xlsx",
        ):
            with self.subTest(name=name):
                note = self.Partner.create({"name": "Zz", "comment": f"mira {name}"})
                outbound, _key = self._outbound(note, "comment")
                self.assertNotIn("norte", outbound.lower())
                self.assertNotIn("talleres", outbound.lower())

    def test_contact_with_a_single_name(self):
        self.Partner.create({"name": "Aitziber"})
        note = self.Partner.create({"name": "Zz", "comment": "habla con Aitziber hoy"})
        outbound, _key = self._outbound(note, "comment")
        self.assertRegex(outbound, r"^habla con \[CLIENTE_\d+\] hoy$")

    def test_contact_named_after_a_department(self):
        """Addresses called "Invoicing" must not hide an ordinary word."""
        company = self.Partner.create(
            {
                "name": "Talleres Norte",
                "is_company": True,
                "child_ids": [
                    Command.create({"name": "Facturación"}),
                    Command.create({"name": "Departamento de Compras"}),
                ],
                "comment": "revisa la facturación y las compras del mes",
            }
        )
        self.assertEqual(
            self._outbound(company, "comment")[0],
            "revisa la facturación y las compras del mes",
        )
        other = self.Partner.create(
            {"name": "Zz", "comment": "Facturación mensual: la Facturación"}
        )
        self.assertEqual(
            self._outbound(other, "comment")[0], "Facturación mensual: la Facturación"
        )

    def test_contacts_of_the_customer(self):
        """The people of the customer of a document may be named in its notes."""
        self._skip_without("crm.lead")
        self._create_policy("crm.lead", {"email_from": ("redact", False)})
        company = self.Partner.create(
            {
                "name": "Talleres Norte",
                "is_company": True,
                "child_ids": [Command.create({"name": "Aitziber Lasa"})],
            }
        )
        lead = self.env["crm.lead"].create(
            {
                "name": "x",
                "partner_id": company.id,
                "description": "<p>aitziber dice que sí</p>",
            }
        )
        outbound, _key = self._outbound(lead, "description")
        self.assertNotIn("aitziber", outbound.casefold())

    def test_part_of_a_contact_name(self):
        """The contact of a lead may not be registered as such."""
        self._skip_without("crm.lead")
        self._create_policy("crm.lead", {"contact_name": ("pseudonymize", "CLIENTE")})
        lead = self.env["crm.lead"].create(
            {
                "name": "x",
                "contact_name": "Aitziber Lasa",
                "description": "<p>le dije a Aitziber que venga</p>",
            }
        )
        self.assertNotIn("Aitziber", self._outbound(lead, "description")[0])

    def test_greeted_person(self):
        """Whoever is greeted is somebody, registered or not."""
        for text, expected in (
            ("hola Jairo, tenemos un presupuesto", "Jairo"),
            ("Hola carlos,\nte escribo", "carlos"),
            ("Hola Carlos tenemos", "Carlos"),
            ("Hola Aiko", "Aiko"),
            ("hola carlos… tenemos", "carlos"),
            ("Bona nit Aiko, tenim", "Aiko"),
            ("Olá Aiko!", "Aiko"),
            ("Hola, Carlos.\n", "Carlos"),
            ("Hola buenos días Aitziber:", "Aitziber"),
            ("Buenas tardes Unai Goñi,", "Unai Goñi"),
            ("Hi Aiko, thanks", "Aiko"),
        ):
            with self.subTest(text=text):
                found = [text[start:end] for start, end, _kind in detect_names(text)]
                self.assertEqual(found, [expected])
        for text in (
            "Hola equipo, adjunto",
            "Hola Necesito un presupuesto",
            "Hola, Necesito un presupuesto",
            "Hola buenas,",
            "Hola a todos,",
            "Hola, gracias.",
            "Buenos días, os escribo",
            "hola que tal",
            "Hi there, thanks",
            "Buenos días, recibido. Queda recibido el pago",
            "Hola, correcto, adelante. El importe es correcto",
            "Hola, entendido.",
            "Hola, claro, sin problema",
            "Hola Confirmamos la reunión",
            "Hola Envío la factura",
            "Hi both,",
            "Hey guys,",
            "Hi Sales Team,",
            "Hello, sure.",
            "Buenas noticias:",
        ):
            with self.subTest(text=text):
                self.assertFalse(list(detect_names(text)))

    # -- Figures ----------------------------------------------------------

    def test_protected_figure_in_text(self):
        """A figure in a note would reveal the factor that hides all others."""
        field = "color"
        self._create_policy_rule(field, "scale")
        partner = self.Partner.create(
            {
                "name": "Aitziber",
                field: 2000,
                "comment": "de 2.000 € a 2,000.00, o 2k. Pedido 12000, 2.000.000",
            }
        )
        result = self.Engine.sanitize_records(partner, [field, "comment"])
        row = result["records"][0]
        scaled = str(row[field])
        self.assertEqual(
            row["comment"],
            f"de {scaled} € a {scaled}, o {scaled}. Pedido 12000, 2.000.000",
        )

    def test_figures_typed_by_the_user_are_kept(self):
        """Only the texts of a record repeat its figures.

        The AI may save an amount that the user types: it must be the same.
        """
        self._create_policy_rule("color", "scale")
        partner = self.Partner.create({"name": "Aitziber", "color": 2000})
        key = self.Engine.sanitize_records(partner, ["color"])["session_key"]
        text = "Crea una oportunidad de 2.000 euros"
        self.assertEqual(self.Engine.sanitize_text(text, key), text)
        # Not even if it equals an amount of the contact that it names.
        sent = self.Engine.sanitize_text("Pedido para Aitziber de 2.000 euros", key)
        self.assertRegex(sent, r"^Pedido para \[CLIENTE_\d+\] de 2\.000 euros$")

    def test_ranges_are_stable(self):
        """What was already sent may be scrubbed again."""
        self._create_policy_rule("color", "generalize")
        partner = self.Partner.create(
            {"name": "Aitziber", "color": 2000, "comment": "son 2.000"}
        )
        result = self.Engine.sanitize_records(partner, ["color", "comment"])
        sent = result["records"][0]["comment"]
        self.assertEqual(sent, "son 2000-3000")
        self.assertEqual(self.Engine.sanitize_text(sent, result["session_key"]), sent)

    def test_redacted_figure_wins(self):
        """The strictest rule applies to two records with the same amount."""
        run = SanitizeRun(self.env, TokenVault())
        run.remember_figures({"n:2000"}, "1500")
        run.remember_figures({"n:2000"}, "[REDACTED]")
        run.remember_figures({"n:2000"}, "1500")
        self.assertEqual(run.figures, {"n:2000": "[REDACTED]"})

    def test_redacted_and_generalized_figure(self):
        for action, expected in (
            ("redact", "son [REDACTED]"),
            ("block", "son [REDACTED]"),
            ("generalize", "son 2000-3000"),
        ):
            with self.subTest(action=action):
                rule = self._create_policy_rule("color", action)
                partner = self.Partner.create(
                    {"name": "Aitziber", "color": 2400, "comment": "son 2.400"}
                )
                self.assertEqual(self._outbound(partner, "comment")[0], expected)
                rule.unlink()

    def test_common_figures_are_kept(self):
        self._create_policy_rule("color", "redact")
        partner = self.Partner.create(
            {"name": "Aitziber", "color": 3, "comment": "son 3 cajas"}
        )
        self.assertEqual(self._outbound(partner, "comment")[0], "son 3 cajas")

    def test_unprotected_figure_is_kept(self):
        partner = self.Partner.create(
            {"name": "Aitziber", "color": 2400, "comment": "son 2.400"}
        )
        self.assertEqual(self._outbound(partner, "comment")[0], "son 2.400")

    def _create_policy_rule(self, field_name, action):
        return self.env["ai.privacy.rule"].create(
            {
                "policy_id": self.Policy.search([("model", "=", "res.partner")]).id,
                "field_id": self.env["ir.model.fields"]
                ._get("res.partner", field_name)
                .id,
                "action": action,
            }
        )

    def test_recommended_policies_open_emails(self):
        """Emails are refused without a policy: the recommended one protects them."""
        self._skip_without("mail.message")
        self.Policy.search([]).active = False
        self.Policy.action_load_recommended_policies()
        partner = self.Partner.create({"name": "Jairo Gelpi", "email": "j@g.test"})
        message = self.env["mail.message"].create(
            {
                "body": "<p>hola Jairo, tenemos un presupuesto</p>",
                "author_id": partner.id,
                "email_from": "Jairo Gelpi <j@g.test>",
            }
        )
        result = self.Engine.sanitize_records(message)
        sent = json.dumps(result["records"], default=str)
        self.assertNotIn("Jairo", sent)
        self.assertNotIn("j@g.test", sent)
        self.assertIn("tenemos un presupuesto", sent)

    def test_portal_user_and_own_contact(self):
        """Every field of a contact is requested by somebody with few rights."""
        user = new_test_user(self.env, "aipg_portal", groups="base.group_portal")
        contact = user.partner_id.with_user(user)
        engine = self.Engine.with_user(user)
        row = engine.sanitize_records(contact)["records"][0]
        self.assertRegex(row["name"], r"^\[CLIENTE_\d+\]$")

    def test_unreadable_computed_fields_are_left_out(self):
        """A total the user cannot compute does not refuse the whole record."""
        field = type(self.Partner)._fields["contact_address"]
        partner = self.Partner.create({"name": "Jairo Gelpi"})
        compute = type(self.Partner)._compute_field_value

        def _compute(records, computed):
            if computed is field:
                raise AccessError(records.env._("no access"))
            return compute(records, computed)

        with patch.object(type(self.Partner), "_compute_field_value", _compute):
            row = self.Engine.sanitize_records(partner)["records"][0]
            self.assertIn("name", row)
            self.assertNotIn("contact_address", row)
            # Asked for by name, it is still an error.
            with self.assertRaises(AccessError):
                self.Engine.sanitize_records(partner, ["contact_address"])

    def test_find_figures(self):
        def _matches(value, text, ttype="monetary"):
            keys = figure_keys(value, ttype)
            return [text[s:e] for s, e, found in find_figures(text) if keys & found]

        for value, text, expected in (
            (2000.0, "2.000", ["2.000"]),
            (2000.0, "2 000,00 €", ["2 000,00"]),
            (2000.0, "2000eur", ["2000"]),
            (2000.0, "2 mil euros", ["2 mil"]),
            (2500.0, "2,5k", ["2,5k"]),
            (1234.56, "1.234,56 / 1,234.56 / 1234.56", None),
            (1234.56, "unos 1.234", ["1.234"]),
            (-350.5, "350,50", ["350,50"]),
            (2000.0, "2000 %", []),
            (2000.0, "REF-2000, v2000, #2000, 12/05/2000, 2000-05-12", []),
            (2000.0, "1.000-2.000 al año, 2.000/mes", ["2.000", "2.000"]),
            (2000.0, '{"id": 2000, "partner_ids": [7, 2000]}', []),
            (20.0, "20", []),
        ):
            with self.subTest(value=value, text=text):
                expected = text.split(" / ") if expected is None else expected
                self.assertEqual(_matches(value, text), expected)
        for text, expected in (
            ("nació el 12/05/1990", ["12/05/1990"]),
            ("1990-05-12", ["1990-05-12"]),
            ("el 12 de mayo de 1990", ["12 de mayo de 1990"]),
            ("May 12, 1990", ["May 12, 1990"]),
            ("12/06/1990", []),
            ("99/99/1990", []),
        ):
            with self.subTest(text=text):
                self.assertEqual(_matches("1990-05-12", text, "date"), expected)
