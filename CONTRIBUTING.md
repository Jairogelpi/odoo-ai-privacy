# Contributing

```bash
pip install pre-commit && pre-commit install
docker compose -f docker-compose.test.yml run --rm odoo   # all the tests
docker compose -f docker-compose.test.yml down -v
```

- Code follows the [OCA guidelines](https://github.com/OCA/odoo-community.org/blob/master/website/Contribution/CONTRIBUTING.rst),
  and commits follow [Conventional Commits](https://www.conventionalcommits.org) (`fix(scope): ...`).
- A change in what is sent needs a test that fails without it.
- In detection, also test what must *not* be detected, and that hostile text is fast.
- Run the [benchmark](benchmark) before and after touching the detection.
- Edit the fragments in `readme/`, update `i18n/`, the version and the changelog.
- Never use real personal data, not even in tests.

## Releasing

Update the versions and the changelog, merge into `20.0`, and push the tag
`v<version of ai_privacy_guard>`: they must match, or nothing is published. The workflow tests it and publishes the modules and the
NER image.
