# Deployment status and portability

## Sprint 1 runtime

MailProof Sprint 1 is a local Python CLI. It does not yet expose a web application port, require a database, provide authentication, or offer multi-user/customer isolation. Do not expose this CLI directly as a public service. The Compose example runs a one-shot tool container and an isolated Mailpit capture service.

| Target | Current status | Evidence/limitation |
|---|---|---|
| Local Python CLI | Verified on macOS ARM64 with Python 3.11.0, Playwright 1.66.0, and Chrome for Testing 160.0.8195.19 | 50 automated tests and local Mailpit integration pass; see current PR/CI. |
| Docker image and Compose | Defined, not runtime-verified | The current workstation's Docker daemon is unavailable. No build/start claim is made. |
| Standalone hardware | CLI installation path documented | Local CLI tests are verified; service mode is not implemented. |
| ECS / EKS / Kubernetes | Not yet supported or verified | Add a portable web/worker architecture, persistent storage, database, ingress/health/resource policies, and platform tests before claiming support. |
| Vercel | Not evaluated for a web UI | Sprint 1 is a CLI. Re-evaluate when the Sprint 2 web architecture is selected; browser worker/Mailpit may need separate portable services. |
| PostgreSQL / Neon / Supabase | Not used in Sprint 1 | Sprint 2 plans configurable PostgreSQL. No provider project has been created or tested. |

## Compose processing boundary

The `capture` network is marked internal and defaults to the private IPv4 subnet `172.30.250.0/24`; Mailpit is assigned `172.30.250.2`. Override these with `MAILPROOF_CAPTURE_SUBNET` and `MAILPROOF_MAILPIT_IP` if that subnet conflicts with the operator's networks; keep the subnet narrow and private. The Mailproof container receives the trusted CIDR, resolves the `mailpit` service name once, verifies every returned address is within that CIDR, then connects to the resolved IP rather than re-resolving the hostname. SMTP also requires a Mailpit-identifying greeting. The Mailpit HTTP and SMTP ports are exposed only to that network and are not host-published. Mailpit relay is disabled; its SMTP recipient filter accepts only `capture@mailproof.invalid`. Mailpit data is in the `mailpit-data` named volume. The `mailproof` tool container runs non-root, with read-only root filesystem, dropped Linux capabilities, no-new-privileges, constrained memory/CPU/process count, and bounded `/tmp`.

Build and use on a Docker-enabled system:

```bash
docker compose build mailproof
mkdir -p .local
MAILPROOF_UID="$(id -u)" MAILPROOF_GID="$(id -g)" \
  docker compose --profile tools run --rm mailproof \
  assess --eml /fixtures/spring-road-trip-sale.eml \
  --preview-dir /reports/spring-sale --json
```

This command intentionally exits `1` for the deliberate fixture errors; generated desktop/mobile screenshots are written under `.local/`. To capture the fictional notification in Mailpit:

```bash
docker compose --profile tools run --rm mailproof \
  mailpit-send --eml /fixtures/service-appointment-confirmed.eml
```

Stop services with `docker compose down`. `docker compose down -v` deletes the Mailpit volume and captured data. Do not publish Mailpit ports or attach unrelated containers to the internal capture network. The current Compose file is a development demonstration, not a production authentication/workspace deployment.

## Next deployment gate

Sprint 2 must add PostgreSQL-backed accounts and settings, migrations, private storage, server-side RBAC, secure first-owner bootstrap and recovery, persistent backup/restore guidance, configurable application bind/port/base URL, and health/readiness checks before any interactive web app deployment. Use customer-controlled branding; Mad Mallard attribution belongs only in a modest factual footer/About/legal panel. Infrastructure secrets belong in environment/secret stores, not browser settings or logs.

For ECS/EKS/Kubernetes and standalone installs, document operator-managed secrets, storage classes/volumes, ingress/TLS, resource limits, upgrades/rollback, backup/restore, image architecture/digest, network isolation and database connectivity, then verify the actual target before marking supported. Vercel, AWS, Neon and Supabase remain optional; no external project or paid infrastructure is provisioned by this repository.
