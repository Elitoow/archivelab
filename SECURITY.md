# Security Policy

## Supported scope

The current experimental release supports a single local user running ArchiveLab on their own computer. The HTTP server binds to IPv4 loopback (`127.0.0.1`) by default. Remote hosting, multi-user access, authentication, and exposing the server to a LAN or the public internet are not supported.

## Reporting a vulnerability

Do not publish exploit details or sensitive documents in a public issue. Once the public repository is available, use GitHub's private vulnerability reporting for `Elitoow/archivelab` when it is enabled. If private reporting is unavailable, open a minimal issue asking for a private contact channel without including exploit details. This repository does not publish a personal email address.

Include the affected version, operating system, Python version, concise reproduction steps, and impact. Use only synthetic or disposable documents in reproduction steps.

## Security boundaries

- The server must remain loopback-only unless a future version adds and documents an explicit secure deployment mode.
- Collection paths are resolved inside the selected collection root; traversal paths are rejected.
- SQLite search queries are parameterized and FTS input is tokenized.
- PDFs are served as data and are not executed by ArchiveLab. Open them only in a trusted browser.
- The application has no accounts, telemetry, remote APIs, or external runtime services.
- Imported documents and generated catalog/index files are the user's responsibility and should not be committed to a public repository.

Report unsupported network exposure or a path escape as a security issue, even if the reporter has not confirmed data access.
