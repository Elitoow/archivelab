# Architecture

ArchiveLab is a local web application with no client or server dependency on a remote service.

## Components

1. `archivelab/server.py` serves the UI, JSON API, reading-state endpoint, and catalog-referenced PDFs. It requires the configured host to equal `127.0.0.1`; any other bind address is rejected.
2. `archivelab/static/` contains plain HTML, CSS, and JavaScript. It reads catalog and search responses from the local server; no CDN or JavaScript framework is used.
3. `scripts/rebuild_index.py` uses `pypdf` to extract text from each PDF page and creates a catalog JSON plus SQLite FTS5 database inside the selected collection root.
4. `collection/demo/` contains the synthetic PDFs, sidecar metadata, generated catalog, and an independently generated FTS5 database.
5. `state/` stores optional personal reading state separately from the source collection and is ignored by Git.
6. `docs/` is a separate static demonstration. Its JSON contains text extracted only from synthetic demo PDFs; it does not run the Python server or SQLite.

## Data flow

PDFs and optional metadata sidecars are read by the indexer. The indexer writes a fresh catalog and FTS5 database within the chosen collection directory. The local server resolves catalog paths beneath that root, checks the PDF SHA-256 before serving, and runs parameterized search queries against the index. The browser renders escaped metadata and text snippets. Favorites/bookmarks are stored in a separate local JSON file.

## Security boundaries

The server rejects non-loopback binding, validates request host/origin, applies path containment checks, limits mutable reading state, uses parameterized SQLite access, and restricts static-file serving to the app's asset directory. The application does not authenticate remote users and must not be exposed beyond loopback. Browser-native PDF handling may have its own browser-level behavior; ArchiveLab does not execute document scripts.

## Portability

Application and default collection paths are relative to the project root. A collection can be moved with the project or referenced by a new relative `collection_root` in `config.json`. Python 3.10+ and the pinned PDF indexer dependency are needed to rebuild an index. A built collection catalog and SQLite index can be read offline without an internet connection.

## CI and Pages

The test workflow is read-only and runs on Windows and Linux. The separate Pages workflow is manual, builds no content from user collections, uploads the synthetic-only `docs/` directory as an artifact named `github-pages`, and deploys that same artifact in a dependent job. It is deliberately not triggered by pushes.
