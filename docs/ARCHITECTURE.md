# Architecture

```mermaid
sequenceDiagram
    participant C as Caller (assistant, MCP, addon)
    participant E as ai.privacy.engine
    participant P as Policies
    participant N as NER service
    participant S as ai.privacy.session
    participant L as AI provider
    C->>E: sanitize_records(records, fields)
    E->>P: policy and rule of each field, by company of the record
    E->>N: texts (batch)
    N-->>E: entities
    E->>S: tokens, encrypted
    E-->>C: payload + session_key
    C->>L: payload
    L-->>C: reply with tokens
    C->>E: restore_response(reply, session_key)
    E->>S: decrypt, check owner
    E->>E: check access to the source of each token
    E-->>C: reply with the real values
```

| Piece | Responsibility |
|---|---|
| `models/ai_privacy_engine.py` | Public API, access checks, walk of fields and relations |
| `tools/policy_resolver.py` | Which rule applies to a field, also through related and computed fields |
| `tools/token_vault.py` | Tokens and their variants. It does not know how it is stored |
| `tools/text_scrubber.py` | Replacement of values in text: exact, partial, nicknames, typos |
| `tools/figures.py` | Amounts and dates in text, in any usual format, to compare them with the protected ones |
| `tools/recommended_policies.py` | Policies loaded with one click |
| `tools/entities.py`, `tools/context_entities.py` | Rules: identifiers, names, credentials, health |
| `models/ai_privacy_session.py` | Encryption (Fernet), expiration and ownership of sessions |
| `ai_privacy_guard_ai` | Applies the engine to each entry and exit of the native AI of Odoo Enterprise |
| `ai_privacy_guard_ner` | Extends `_detect_entities_batch`; fails closed |

## Free text

What an email or a note may mention depends on what it is about. Before scrubbing a text, the
engine registers the protected values of its *context*:

1. The record itself, and the records it points to (the customer of an order).
2. The document of a message or an attachment, and its relations.
3. The people around them: recipients, attendees, followers, contacts of the company. They
   are only registered if some text names them, not to fill the session with unrelated data.

Only then are the texts scrubbed, all at once: a name found in one field is hidden in every
other. Contacts mentioned out of that context are found by their whole name.

Amounts and dates only last for that call, unlike names: they are not in the session. What
the user types must reach the AI as it is, since it may be asked to save it, and a figure
already masked must not be masked again.

## Decisions

- **Deterministic first.** Policies and known values are exact; detection only adds to them.
- **Variants of a token** (`[PARTNER_01_B]`) restore each way of writing a value to itself.
- **The same grammar** neutralizes look-alikes in outbound text and reads tokens in replies,
  so that text cannot inject a token.
- **The session key** is only known by the caller: the database stores its hash, and the
  data encrypted with a key derived from it. The exception is the native AI of Odoo, whose
  answers may reach another process: its keys are derived from the secret of the database,
  the user and the conversation.
- **The detector is self-hosted**, as it sees the original texts.
- **Errors block.** Unknown fields, models without policy and a detector that does not
  answer stop the operation by default.
