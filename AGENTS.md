# Agent instructions

## Project rules

- Read `README.md`, `SPRINTS.md`, `BACKLOG.md`, `CONTRIBUTING.md`, `RELEASES.md`, and `SECURITY.md` before changing scope.
- Follow `https://github.com/drakeg/madmallard-repository-standards`; preserve product-specific security and portability requirements.
- Use a feature branch and a reviewable pull request. Associate work with the current sprint/backlog and record tests, risks, rollback, portability evidence, and gaps.
- Use test-first development for behavior changes. Run the focused failing test, implement the smallest fix, run the focused test and complete suite, then inspect the final diff.
- Never use real customer messages, credentials, attachments, recipients, or personal data in fixtures, screenshots, logs, CI, or Git. Only use fictional `.example` / `.invalid` data.
- Mailpit is a capture sink, not a relay. Keep its services internal and SMTP/API host validation strict. Never follow links in assessed messages.
- Browser preview content is untrusted: scripts stay disabled, service workers are blocked, all network requests are denied, file access is blocked, content/time/viewport limits stay enforced, and user HTML must never share application authentication origin.
- Browser screenshots must be labeled Chromium/browser rendering, not email-client rendering. Never claim deliverability, inbox placement, or legal compliance.
- Keep ordinary customer preferences in the application database once the GUI exists; environment variables are for infrastructure bootstrap and secrets.
- Keep Mad Mallard attribution out of product headers and mastheads; use a modest factual footer or About/legal panel. Customer branding owns product identity.
- Do not provision hosted services, deploy publicly, or spend money without the owner's authorization. A hosted Supabase project requires explicit notice and approval.

## Sprint 1 verification

```bash
uv sync --all-groups
uv run playwright install chromium
uv run --all-groups pytest -q
uv run python scripts/audit.py --check --format text
uv run python scripts/badges.py --mode check
```

Run the Mailpit integration test when a local isolated Mailpit service is available:

```bash
MAILPIT_TEST_API=http://127.0.0.1:18025 \
MAILPIT_TEST_SMTP_HOST=127.0.0.1 \
MAILPIT_TEST_SMTP_PORT=11025 uv run --all-groups pytest -q -m integration
```

Do not claim Docker or deployment compatibility until the actual image/Compose configuration has been exercised on a Docker-capable host.
