# Delivery plan

**Product goal:** A portable, white-label email QA workspace for campaign and application-notification messages. Continue engineering within authorized sessions; customer outreach, public deployment, and spending remain owner-controlled.

## Sprint 1 — Functional assessment engine

**Goal:** Deliver a usable assessment core with MIME/HTML parsing, initial checks, safe browser previews, fictional fixtures, and local Mailpit capture.

- [x] Create the public repository and baseline project/docs.
- [x] Parse multipart EML and standalone HTML draft inputs with bounded size.
- [x] Implement evidence-bearing findings for subject/text, placeholders, HTML language/image/link issues, footer/unsubscribe requirements, expected domains, and a pinned Can I email… compatibility snapshot.
- [x] Add Playwright desktop/mobile browser screenshots, overflow detection, blocked/missing asset indicators, JavaScript-off and network/file restrictions.
- [x] Add local Mailpit SMTP capture and API inspection with host restrictions.
- [x] Add fictional RV promotion and transactional-notification EML fixtures.
- [x] Add pytest suite and GitHub CI workflow.
- [ ] Exercise the Docker image and Compose service on a Docker-capable host.
- [ ] Verify official Mailpit container image startup and end-to-end SMTP/API flow in Compose.

**Local evidence:** Mailpit `v1.35.1` macOS ARM64 archive checksum matched the GitHub release digest. A locally started Mailpit service captured a generated `.invalid` test message; its API returned the captured message. A second local service using the Compose recipient regex accepted only `capture@mailproof.invalid` (250) and rejected `customer@example.com` (550). The locked Python 3.11 suite passed **50 tests**, including real local Mailpit integration and standards-script tests; `pip-audit` reported no known vulnerabilities. Chromium `1.66.0` / Chrome for Testing `160.0.8195.19` generated desktop/mobile screenshots; tests verified blocked network/file assets, disabled embedded scripts, missing-image indicators, and overflow. `docker compose config --quiet` passed locally, but Docker image build/run and Compose integration remain unverified because the workstation has no Docker daemon. A Docker Compose build/smoke job is included in CI; only mark those checks complete after its run passes. Container/browser SBOM and complete image-license review remain a pilot/release gate.

## Sprint 2 — Commercial web application (next)

**Goal:** Add the database-backed first usable interactive application foundation before expanding workflow features.

- Browser-first owner setup, atomically closed after first owner creation, with private/local bootstrap context and no setup token/default credentials.
- Login/logout, revocable sessions, maintained password hashing/recovery, server-enforced Owner/Administrator/Editor/Reviewer/Read-only roles, owner delegation, and audit trail.
- PostgreSQL-backed accounts/settings/history; initial local PostgreSQL plus verified operator-configurable Postgres connections. No hosted Supabase project without explicit approval.
- Workspaces isolated on the server, user/project administration, customer branding, private persistent storage, and accessible administration appearance.
- EML/HTML assessment uploads, revision/history, side-by-side preview/findings, reviewer decisions, printable branded HTML report, and spreadsheet-safe CSV.
- Run end-to-end locally in Docker Compose and verify visually at desktop, tablet, and mobile.

## Sprint 3 — Paid pilot readiness

- Harden processing boundaries, error handling, retention/deletion, backups/restore, and report comparisons.
- Add verified compatibility data coverage and reviewer workflows.
- Verify actual deployment targets and publish support evidence rather than assumptions.
- Create a clean-install three-campaign demo and record measured assessment/review times. The planned pilot price is $149; no customer validation or sales are implied until actually conducted.

## Definition of done

Each sprint records actual tests, failure repairs, deployment status, portability gaps, security/third-party notice review, and next priority. Claims about build/test/deployment/customer/client compatibility are evidence-backed only.
