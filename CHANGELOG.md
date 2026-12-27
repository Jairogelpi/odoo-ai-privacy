# Changelog

Versions are those of `ai_privacy_guard`.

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
