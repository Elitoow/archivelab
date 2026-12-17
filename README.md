# ArchiveLab

**A local-first digital library for organizing, indexing, searching, and reading PDF document collections without external services.**

[Leia em português brasileiro](README.pt-BR.md) · [Architecture](docs/ARCHITECTURE.md) · [Using your collections](docs/COLLECTIONS.md)

ArchiveLab is a small, local-first application for organizing PDF collections, rebuilding a searchable page index, and browsing documents offline. This experimental candidate uses a Python standard-library HTTP server, a fresh SQLite FTS5 index, plain HTML/CSS/JavaScript, and the browser's built-in PDF viewer.

The included collection is an original synthetic demonstration. It contains fictional technical notes and project records; it is not a sample of any external private archive.

## Requirements

- Windows 10/11 (the launcher is a `.bat` file); Python 3.10 or later.
- `pypdf==7.2.0` to build or rebuild an index. The running application uses the Python standard library and SQLite FTS5.
- A current browser with a built-in PDF viewer for PDF reading.

## Run the demonstration

1. Install Python 3.10+.
2. From this directory, run `py -3 -m pip install -r requirements.txt`.
3. Run `Start_ArchiveLab.bat` (or `py -3 archivelab/server.py`).
4. Open `http://127.0.0.1:8765/` if the browser does not open automatically.

The server binds only to `127.0.0.1`. It does not expose the collection to the local network. The demo catalog and FTS5 database are included and freshly generated from the synthetic PDFs.

## Use your own collection

Place PDFs in a collection folder, grouped into any subfolders you like. Add an optional sibling sidecar named `document-name.metadata.json`; supported fields include `title`, `category`, `author`, `date`, `revision`, `keywords`, `description`, and an arbitrary `metadata` object. Then rebuild the catalog and index:

```powershell
py -3 -m pip install -r requirements.txt
py -3 scripts/rebuild_index.py --collection-root "C:\path\to\your\collection"
```

The indexer reads PDF text page by page; scanned-image OCR is not included. Keep the generated `collection.json` and `search.sqlite` inside the selected collection. Point `collection_root` in `config.json` at that folder using a relative path for portable setups. Do not put private collections in a public repository.

## Search and reading

Search supports Unicode terms, all-term matching, exact phrase search, and category filters. Results identify source document and page when the index provides a page mapping. Open a result to read its PDF in the browser. Personal favorites, bookmarks, and last-read position are stored separately under `state/` and can be cleared by deleting that local state file.

## Static preview

`docs/` is a separate, limited GitHub Pages-compatible preview built from the synthetic collection. It searches a prebuilt JSON export and links to local demo PDFs. It does not run Python, SQLite, imports, or live collection indexing. The full application requires a local Python server and native SQLite FTS5; Pages hosts static files, not this server-side runtime. A deployment workflow is manual and only intended to publish the static synthetic preview.

## Tests and captures

```powershell
py -3 -m pip install -r requirements-dev.txt
py -3 tests/run_tests.py
```

For Chromium screenshots, install the optional browser dependency and a matching Chromium, then run `py -3 tests/capture_chromium.py`. The test suite uses a disposable temporary collection and does not alter the included demo index.

## Project layout

- `archivelab/` — server, indexer, and browser application.
- `collection/demo/` — synthetic PDFs, metadata, catalog, and fresh SQLite FTS5 index.
- `scripts/` — collection index and static preview builders.
- `tests/` — automated checks and real-browser capture tooling.
- `docs/` — static, synthetic-data-only preview.
- `state/` — local user reading state (ignored by Git).

## Privacy and scope

ArchiveLab makes no external HTTP requests in the application, has no telemetry, and does not execute active content from PDFs. It is a local document browser, not a document authoring system. Verify collection provenance and licensing before importing or redistributing documents.

## Project History

- **Public release:** repository created 2026-12-06.
- **Lineage:** Original development dates are not verified; the repository creation date is the only verified date.
- **Last verified push:** 2026-12-15. Status: experimental (P0.1).
- **Development and AI assistance:** Most code was generated with AI coding assistants (including Codex, ChatGPT and Claude) under the owner's direction; some parts were written by the owner. Line-by-line authorship is not claimed. Owner's contribution: requirements, technical direction, domain knowledge, testing, quality evaluation, integration and decisions.

## License

Project code is offered under the MIT License. Third-party components retain their own licenses; see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). The synthetic demo materials are included solely to exercise the application.

## Security

See [SECURITY.md](SECURITY.md) for the supported scope and private reporting guidance.
