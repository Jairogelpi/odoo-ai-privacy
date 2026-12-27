# Changelog

Versions are those of `ai_privacy_guard`.

## [20.0.1.7.1] - 2026-12-27

`ai_privacy_guard_ai` 20.0.1.2.1 is the first version tested with Odoo 20 Enterprise: its
own suite, and the one of the `ai`, `ai_mcp` and `ai_fields` modules of Odoo.

### Fixed

- `ai_privacy_guard_ai`: the files attached to a chat, and their names, were sent to the
  provider even when files were blocked.
- `ai_privacy_guard_ai`: with several workers, the answers of the chat and the calls of the
  MCP server could reach a process that did not know the tokens, and were not restored.
- `ai_privacy_guard_ai`: the users who are not administrators got an error of access instead
  of the answer of the AI.
- `ai_privacy_guard_ai`: the chat of Odoo failed without a policy for the users, as it reads
  who is asking. Only their identifier is sent then.
- `ai_privacy_guard_ai`: the errors of the tools could include the names that had just been
  restored.
- `ai_privacy_guard_ai`: "agent" was taken for a name, as Odoo creates a contact for each of
  its agents. The instructions of Odoo reached the AI altered.
- Names inside the name of a file, such as `Offer_John_Smith.PDF`, were not recognized.
- "Administrator", "user" and "internal" are no longer taken for names.
- The button "Load recommended policies" of the list of policies failed with an error.
- The masked fields of an audit entry ran out of the form when there were many.
- `ai_privacy_guard_ai`: when Odoo itself does not let the AI read a model, its own message
  is shown.
- `ai_privacy_guard_ai`: 60 texts were not translated into Spanish.

### Changed

- `ai_privacy_guard_ai`: the key of the session of a conversation is derived from the secret
  of the database, so that every process has it. See the [threat model](docs/THREAT_MODEL.md).

### Known limits

- `ai_privacy_guard_ai`: the voice of a dictation goes from the browser to the provider, and
  cannot be checked. Do not enable it if it may contain personal data.
- `ai_privacy_guard_ai`: the amounts of the accounting reports that Odoo gives to its AI are
  sent as they are.
- `ai_privacy_guard_ai`: it has not been tested on Odoo.sh.

## [20.0.1.7.0] - 2026-12-27

### Added

- Emails and notes: the recipients, the document they are about, its contacts and who
  is greeted ("hola Jairo,") are recognized, even by the given name alone.
- The amounts and dates that a rule protects are also replaced where a text repeats them.
- Recommended policies for emails and notes, meetings, tasks and applicants.
- Spanish translation of the recommended policies.

### Fixed

- A single field that the user could not compute, such as the invoicing totals of a
  contact, refused the whole record.
- `ai_privacy_guard_ai`: the AI could guess a blocked field by filtering, sorting or
  grouping by it. It is now refused.
- `ai_privacy_guard_ai` 20.0.1.2.0: a text that looks like a token, written in an email, was
  sent as if it had been issued.
- `ai_privacy_guard_ai`: a conversation that outlived its session, or shared by two users,
  ended in an error.

### Known limits

- The changes of this version to `ai_privacy_guard_ai` have been tested with a stand-in of
  the `ai` module, not with Odoo Enterprise: try them on a test database first.
- The amounts that a user types in a question are sent as they are.

## [20.0.1.1.0] - 2026-12-02

### Added

- Port to Odoo 20 (Owl 3, `ir.access`).
- **Load Recommended Policies**, in the list of policies.
- `ai_privacy_guard_ai`: protection of the sessions, the tools that write, the AI fields
  with files and the MCP server of Odoo 20.

## [19.0.1.5.0] - 2026-11-30

### Added

- Detection of plates, social security numbers, passports, IP addresses, old dates,
  credentials and health data, and of VAT numbers with dots.
- A name that is detected once is found everywhere, even in part.
- Card views for mobile devices.
- Benchmark of the detection.

### Fixed

- An IBAN or a card next to other words or numbers could go unnoticed.
- Surnames left out by the model were sent.
- The labels of the Live Preview were not translated.

### Changed

- `ai_privacy_guard_ner` 19.0.1.1.0: the default minimum score is 0.2. Installations that
  saved another one keep it.

## [19.0.1.4.1] - 2026-11-29

### Added

- `ai_privacy_guard_ner`: entity recognition with a self-hosted model.
- `ai_privacy_guard_assistant`: ask an AI about a record and read the decoded answer.

### Fixed

- Details of the interface.
