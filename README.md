# MailProof

<!-- madmallard-badges:start -->
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white) ![Docker Compose](https://img.shields.io/badge/Docker%20Compose-2496ED?logo=docker&logoColor=white) ![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)

[![security](https://github.com/drakeg/mailproof/actions/workflows/security.yml/badge.svg)](https://github.com/drakeg/mailproof/actions/workflows/security.yml) [![tests](https://github.com/drakeg/mailproof/actions/workflows/tests.yml/badge.svg)](https://github.com/drakeg/mailproof/actions/workflows/tests.yml) [![License](https://img.shields.io/github/license/drakeg/mailproof)](https://github.com/drakeg/mailproof/blob/HEAD/LICENSE) [![Issues](https://img.shields.io/github/issues/drakeg/mailproof)](https://github.com/drakeg/mailproof/issues) [![Pull requests](https://img.shields.io/github/issues-pr/drakeg/mailproof)](https://github.com/drakeg/mailproof/pulls)
<!-- madmallard-badges:end -->

MailProof is a local-first email quality assurance engine for campaign and transactional message drafts. Sprint 1 provides a Python CLI for EML/HTML inspection, evidence-backed checks, isolated Chromium browser previews, and a local-only Mailpit capture integration. It is not yet the authenticated commercial web application; workspace accounts and administration are planned for the next sprint.

## Sprint 1 status

- Parse MIME EML messages and standalone HTML drafts (2 MiB input limit).
- Report missing subject/plain-text content, unresolved placeholders, HTML language and image/link issues, expected footer/unsubscribe elements, unexpected link domains, and a reference-backed `display:flex` compatibility review.
- Inspect links only. MailProof never requests or activates campaign links.
- Render desktop/mobile Chromium browser screenshots with JavaScript disabled, service workers blocked, and all browser network requests denied. File-scheme assets are not loaded. Findings report blocked/missing assets and horizontal overflow.
- Send locally generated test mail only to an explicitly allowed local Mailpit host; MailProof fixes the SMTP envelope recipient to `capture@mailproof.invalid`. It rejects arbitrary SMTP/API hostnames and never offers real SMTP relay.

Sprint 1 is an engine, not an authenticated interactive product. Database-backed accounts, owner setup, workspace isolation, administration, web review workflow, branded reports, and PostgreSQL-backed history are Sprint 2 work and are not claimed as implemented here.

## Requirements

- Python 3.11–3.13.
- Chromium installed by the matching Playwright release for browser previews.
- Docker Compose is optional for running Mailpit locally; Docker Engine must be available for Compose.

## Local installation

```bash
uv sync --locked --all-groups
uv run playwright install chromium
uv run mailproof --help
```

To assess the deliberately imperfect fictional RV dealership campaign:

```bash
uv run mailproof assess \
  --eml tests/fixtures/spring-road-trip-sale.eml \
  --expected-footer 'Summit Trail RV · 100 Example Road' \
  --require-unsubscribe \
  --allow-domain summittrail.example \
  --preview-dir .local/previews/spring-sale \
  --json
```

Exit status is `1` when confirmed errors are found, `0` when no errors are found, and `2` for processing/configuration failures. Warnings and human-review findings are reported separately. Preview screenshots are labeled as Chromium browser rendering; they do not emulate Gmail, Outlook, Apple Mail, or any other email client. Custom viewports use repeated `--viewport NAME:WIDTHxHEIGHT` options.

A fictional application notification fixture is available at `tests/fixtures/service-appointment-confirmed.eml`.

## Local Mailpit capture in Compose

The container keeps Mailpit API/SMTP ports internal and shares a private network only with the one-shot MailProof CLI. Example:

```bash
mkdir -p .local
MAILPROOF_UID="$(id -u)" MAILPROOF_GID="$(id -g)" \
  docker compose --profile tools run --rm mailproof \
  mailpit-send --eml /fixtures/service-appointment-confirmed.eml
MAILPROOF_UID="$(id -u)" MAILPROOF_GID="$(id -g)" \
  docker compose --profile tools run --rm mailproof mailpit-list
```

Mailpit's SMTP and UI/API ports are not published to the host in Compose. SMTP relay is explicitly disabled, recipient delivery is restricted to `capture@mailproof.invalid`, version checking is disabled, and captured state is held in a named volume. The internal Docker network has no external route. Do not connect untrusted services to it. See `DEPLOYMENT.md` for the complete build/smoke-test commands and unverified target status.

## Checks and limitations

- Placeholder values are never generated or inferred. Campaign-specific placeholder keys can be supplied with repeated `--known-placeholder KEY` options.
- Compatibility notices come from a small, pinned Can I email… data snapshot and identify their source and test dates. It is not a complete client compatibility matrix or a promise of current behavior; see `THIRD_PARTY_NOTICES.md`.
- Browser screenshots show Chromium browser rendering only. They are not exact email-client renderings.
- Asset requests, including analytics/tracking resources, are blocked. A local browser run is not a substitute for the stricter container boundary.
- Links are structurally inspected, never followed. Link reachability is deliberately deferred.
- Checks do not establish legal compliance, deliverability, spam score, or inbox placement.
- Sprint 1 has no login, persistent assessment database, customer branding UI, customer-workspace boundary, or report export. Do not upload real customer messages to this CLI or commit them to source control.

See `SECURITY.md` for message-handling guidance, `CONTRIBUTING.md` for development, `SPRINTS.md` for actual delivery status, and `BACKLOG.md` for deferred work.

## License and attribution

MailProof is distributed under the MIT License. Third-party components and data retain their own notices; see `THIRD_PARTY_NOTICES.md`. The future customer-facing interface will put factual developer and license attribution in a modest footer only.

---

Developed by Mad Mallard Solutions · MIT License.