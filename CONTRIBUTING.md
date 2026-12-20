# Contributing

Contributions are welcome. MailProof is an early-stage project; open an issue with the user need, proposed scope, acceptance criteria, risk, and portability impact before a larger change.

## Workflow

1. Create a feature branch from `main` and make focused commits.
2. Add or update tests before production behavior changes.
3. Use only fictional test messages and `.example` / `.invalid` domains. Never add customer EML, attachments, credentials, or screenshots to Git or CI.
4. Run `uv sync --all-groups`, `uv run --all-groups pytest -q`, `uv run python scripts/audit.py --check --format text`, and `uv run python scripts/badges.py --mode check`.
5. For preview changes, run the Playwright tests and inspect generated screenshots. For capture changes, run the local Mailpit integration test.
6. Open a PR with sprint/backlog link, impact, verified results, security considerations, portability and license updates, migration/rollback notes, and remaining gaps.

## Done means

- Acceptance criteria are met and regression tests cover behavior and failures.
- Docs, sprint/backlog, licensing notices, and badges match actual configuration.
- The final diff was reviewed for security/correctness, including all input paths and network effects.
- CI and any advertised deployment/database target are verified; untested targets are identified as unverified.
- No secrets, real customer data, or generated browser output were committed.

See `AGENTS.md` for isolation rules and the Mad Mallard repository standards for broader portability and review expectations.
