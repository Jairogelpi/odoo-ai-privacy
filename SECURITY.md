# Security policy

Only the latest release of each branch (`19.0` and `20.0`) is supported.

**Report vulnerabilities in private**, with the
[GitHub form](https://github.com/Jairogelpi/odoo-ai-privacy/security/advisories/new), and
never with real personal data. Please include a made-up text or record that reproduces it.

These are vulnerabilities:

- A field protected by a policy reaches the outbound payload.
- A token is restored for a user who cannot read the original value.
- A session, or the question of somebody else, can be read.
- A text makes the engine invent, forge or leak tokens, or takes disproportionate time.

A value in free text that the detection misses is a known limit (see the
[benchmark](benchmark)). It can be reported as an ordinary issue, with made-up data.
