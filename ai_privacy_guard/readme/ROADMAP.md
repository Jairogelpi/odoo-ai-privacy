* **ORM "AI Agent" Interception**: optional automatic masking at `_read_format` level for dedicated AI/MCP service users.
* **Ecosystem Glue Modules**: separate optional bridges for `hr` (salaries, SSN), `account` (invoices, analytic figures), `oca/ai`, and MCP servers.
* **Free-text limits**: the detection of unregistered names is heuristic (Spanish and English). It misses unusual given names without title or surname context, and indirect descriptions of somebody. Install `ai_privacy_guard_ner` to use a language model, or block the field.
* **Two-letter names** (e.g. "Li") are not searched for in free text, as they would match common words.
* **Matching is observable**: whoever can call the engine can tell whether a text mentions the data linked to a record they can read. Data of unrelated contacts is only compared if the user can read it, but external users should still not be given direct access to a session.
* **Audit and transactions**: the audit entry is part of the transaction of the caller. Commit it before calling the provider if a later error must not undo it.
* **Contacts mentioned in texts** are looked for by their whole name, regardless of case, Latin accents and order ("Surname, Name"). Single-word names are found if related to the record (customer, recipients of an email, contacts of the company...), already in the session, or next to a cue such as a greeting or a title.
* **Amounts and dates in texts** are replaced when a rule protects them in the same record, in the records linked to it, or in the document of an email. Amounts under 100 are kept, as they would match quantities. An amount that no rule protects is sent.
* **Amounts typed by the user** in a question are sent as they are, since the AI may be asked to save them.
* **Contacts named after a department** ("Invoicing", "Purchases") are not searched for in texts, unless the record points to them: they would hide ordinary words.
