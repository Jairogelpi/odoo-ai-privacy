# AI Privacy Guard for Odoo

[![CI](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/ci.yml/badge.svg?branch=20.0)](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/ci.yml)
[![Security](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/security.yml/badge.svg?branch=20.0)](https://github.com/Jairogelpi/odoo-ai-privacy/actions/workflows/security.yml)
[![Odoo 19.0 | 20.0](https://img.shields.io/badge/Odoo-19.0%20%7C%2020.0-714B67)](https://www.odoo.com)
[![License: AGPL-3](https://img.shields.io/badge/license-AGPL--3-blue)](LICENSE)

**Use any AI with the data of your ERP, without handing over your customers' personal data.**
The AI provider only receives tokens. The user reads the answer with the real names.

[Versión en español](README.es.md) · [Architecture](docs/ARCHITECTURE.md) · [Threat model](docs/THREAT_MODEL.md) · [Benchmark](benchmark) · [Changelog](CHANGELOG.md)

![A question answered with the real names, while the AI only received tokens](docs/images/ask.png)

## The problem

Asking an AI about a customer, an order or an email sends that record to a third party:
names, tax numbers, salaries, amounts. Hiding a few fields is not enough, because people
write the same data in notes and emails.

This module protects both. You choose what to protect once, field by field, and the engine
also looks for those values inside the text:

| Text in Odoo | What the AI receives |
|---|---|
| An email: `hola Jairo, tenemos un presupuesto de 2.000` | `hola [CLIENTE_01_B], tenemos un presupuesto de 2.000` |
| The same text in the notes of an order of 2,000 whose total is protected | `hola [CLIENTE_01_B], tenemos un presupuesto de 3748.04` |

The amount is multiplied by a secret factor, different in each session, so that the AI can
still compare figures. When it answers about `[CLIENTE_01_B]`, the user reads "Jairo".

## How it works

```mermaid
flowchart LR
    U([User]) -->|question| E
    subgraph Odoo["Your servers"]
        R[(Record)] --> E["Privacy engine<br/>policies · rules · access rights"]
        E <-->|texts| N["NER model<br/>no Internet access"]
        E <--> S[("Encrypted session<br/>token ↔ value")]
        E --> A[(Audit log<br/>no values)]
    end
    E -->|"Call [PERSON_01] at [PHONE_01]"| L[[AI provider]]
    L -->|"[PERSON_01] wants a discount"| E
    E -->|"Aitziber wants a discount"| U
```

1. **Policies** decide what happens to each field: allow, block, redact, pseudonymize, scale
   or generalize. Recommended ones for contacts, emails, HR, invoicing, CRM and others are
   loaded with one click.
2. **Free text** is searched for the values protected in the record, its relations, its
   recipients and the document it is about. Rules, and an optional self-hosted model, also
   find people who are not registered in Odoo.
3. **The answer** is restored, but only with what the user who asks is allowed to read.

## Engineering decisions

What I consider most interesting to review:

| Decision | Why | Where |
|---|---|---|
| Deterministic first, model second | Known values are found by rules, always the same way. The model only adds to them, so a bad prediction cannot uncover a protected field | [`text_scrubber.py`](ai_privacy_guard/tools/text_scrubber.py) |
| It fails closed | An unknown field, a model without policy or a detector that does not answer stops the request | [`ai_privacy_engine.py`](ai_privacy_guard/models/ai_privacy_engine.py) |
| Rules follow the data | `related`, inherited and computed fields inherit the protection of their source, so they are not a way around it | [`policy_resolver.py`](ai_privacy_guard/tools/policy_resolver.py) |
| Text cannot forge tokens | Whatever looks like a token in an email is neutralized before it is sent | [`token_vault.py`](ai_privacy_guard/tools/token_vault.py) |
| Stolen database, unreadable sessions | They are encrypted with a key derived from the session key, of which only a hash is stored | [`ai_privacy_session.py`](ai_privacy_guard/models/ai_privacy_session.py) |
| Blocked fields cannot be searched by the AI | The records found would reveal the value, even if it is never sent | [`ai_privacy_guard_ai`](ai_privacy_guard_ai/models/ai_privacy_engine.py) |

## Modules

| Module | What it does | Needs |
|---|---|---|
| [`ai_privacy_guard`](ai_privacy_guard) | Policies, engine, encrypted sessions, audit log and live preview | Odoo Community |
| [`ai_privacy_guard_ner`](ai_privacy_guard_ner) | Finds unregistered people with a self-hosted model (GLiNER, or any service compatible with Presidio) | Some 4 GB of memory |
| [`ai_privacy_guard_assistant`](ai_privacy_guard_assistant) | "Ask the AI" about any record | Any provider with the chat API of OpenAI, or Ollama |
| [`ai_privacy_guard_ai`](ai_privacy_guard_ai) | Protects the native AI of Odoo: agents, chatter, AI fields, tools that read and write, embeddings and the MCP server. Adds custom models | Odoo Enterprise |

## Results

| Personal data of people who are *not* registered in Odoo | |
|---|---|
| Hidden, in 85 texts the code had never seen (375 values) | **98.4 %** |
| Ordinary words altered by mistake | 2.8 % |

Measured in version 1.5.0 **with the NER module**. The rules alone find identifiers (tax
numbers, phones, cards...) but miss most unregistered names. The texts are synthetic. The method,
the scripts and the known limits are in [`benchmark`](benchmark).

## Try it

With Docker, and demo data:

```bash
git clone -b 20.0 https://github.com/Jairogelpi/odoo-ai-privacy.git
cd odoo-ai-privacy
docker compose -f docker-compose.dev.yml up
```

Open <http://localhost:8069> (`admin` / `admin`) and go to **AI Privacy → Live Preview** to
see any record next to what would be sent:

![Live Preview: real data next to what is sent](docs/images/preview.png)

From your own module:

```python
engine = env["ai.privacy.engine"]
result = engine.sanitize_records(partners, ["name", "email", "comment"])
reply = your_llm(result["records"])
answer = engine.restore_response(reply, result["session_key"])
```

## Quality

* **Tests**: 150+, in Python and JavaScript (in headless Chrome), with fuzzing, hostile
  inputs and time limits. Run them with
  `docker compose -f docker-compose.test.yml run --rm odoo`.
* **CI**: lint, tests of the core alone and with the Community modules, upgrade from the
  previous release, detection benchmark, secret scan, CodeQL and Trivy.
* **The Enterprise bridge** has its own tests. They are not part of the CI, as they need a
  licensed copy of Odoo Enterprise.

## Limits

* No detector finds everything: **block** the fields where a leak is not acceptable.
* An amount is only replaced in the texts of a record, if a rule protects it there or in a
  related record. What the user types in a question is sent with its amounts as they are.
* Pseudonymized data is still personal data (GDPR, Recital 26). This is a technical safeguard
  (Articles 25 and 32), not anonymization, and does not guarantee compliance by itself.
* The project is in alpha and has had no external audit.

## Versions

| Odoo | Branch | Notes |
|---|---|---|
| 20.0 | [`20.0`](https://github.com/Jairogelpi/odoo-ai-privacy/tree/20.0) | Adds the write tools and the MCP server of Odoo 20 |
| 19.0 | [`19.0`](https://github.com/Jairogelpi/odoo-ai-privacy/tree/19.0) | Same engine, policies and assistant |

Contributions are welcome: see [CONTRIBUTING](CONTRIBUTING.md). Report vulnerabilities in
private, as explained in [SECURITY](SECURITY.md).

## Author

Designed and developed by [Jairo Gelpi](https://github.com/Jairogelpi).
Licensed under [AGPL-3.0 or later](LICENSE).
