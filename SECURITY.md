# Security

## Message data and local processing

MailProof accepts message content as untrusted input. The Sprint 1 CLI runs on the operator's machine and does not provide account isolation or private persistent storage. Do not use it with real customer messages on a shared or unmanaged machine. Do not place customer messages, attachments, output reports, browser screenshots, credentials, or infrastructure settings in Git or CI.

Message files are limited to 2 MiB by the CLI. EML attachments are ignored for content extraction. Browser previews cap HTML input, viewport dimensions/count, and operation time; Chromium's sandbox is explicitly enabled, JavaScript is disabled, service workers are blocked, browser requests are aborted, and `file:` assets are not loaded. Browser rendering is not a complete operating-system sandbox. Use the container processing boundary for untrusted messages when Docker is available, and do not expose the preview service publicly. The interactive worker isolation and resource limits remain a Sprint 2/3 acceptance item.

## Link and SMTP safety

- Link destinations are parsed only; MailProof never visits, redirects to, or activates links.
- Mailpit integration accepts only `localhost`, loopback addresses, and the exact Docker service name `mailpit`.
- SMTP envelope sender/recipient are fixed to local test identities; Compose restricts recipients to `capture@mailproof.invalid`.
- SMTP relay, forwarding, external link checking, and direct Mailpit host port publication are disabled/not configured.

## Reporting

Report security issues privately through GitHub's repository security reporting facility when available. Do not open a public issue containing exploit details, customer data, credentials, or message contents. For other reports, open a GitHub issue without sensitive data.

The project is an alpha QA tool. It does not establish legal compliance, inbox placement, deliverability, or email-client correctness.
