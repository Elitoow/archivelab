from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import tempfile
from pathlib import Path
from typing import Any

SCHEMA_VERSION = 1
DEFAULT_FIELDS = [
    {"key": "author", "label": "Author"},
    {"key": "date", "label": "Date"},
    {"key": "revision", "label": "Revision"},
    {"key": "keywords", "label": "Keywords"},
    {"key": "description", "label": "Description"},
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest().upper()


def within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except (OSError, ValueError):
        return False


def read_json(path: Path, default: Any) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else default


def extract_pages(pdf_path: Path) -> list[str]:
    try:
        from pypdf import PdfReader
    except ImportError as exc:
        raise RuntimeError("Install the pinned PDF indexer dependency with pip install -r requirements.txt.") from exc
    reader = PdfReader(str(pdf_path), strict=False)
    if reader.is_encrypted:
        raise ValueError("Encrypted PDFs are not indexed; provide an unlocked copy.")
    return [" ".join((page.extract_text() or "").split()) for page in reader.pages]


def metadata_for(pdf_path: Path, root: Path) -> dict[str, Any]:
    sidecar = pdf_path.with_suffix(".metadata.json")
    raw = read_json(sidecar, {})
    if not isinstance(raw, dict):
        raise ValueError(f"Metadata sidecar must be a JSON object: {sidecar.name}")
    category = raw.get("category") or (pdf_path.parent.name if pdf_path.parent != root else "General")
    return {
        "title": str(raw.get("title") or pdf_path.stem.replace("_", " ").replace("-", " ").strip())[:240],
        "category": str(category)[:100],
        "author": str(raw["author"])[:160] if raw.get("author") else None,
        "date": str(raw["date"])[:80] if raw.get("date") else None,
        "revision": str(raw["revision"])[:80] if raw.get("revision") else None,
        "keywords": raw.get("keywords") if isinstance(raw.get("keywords"), list) else [],
        "description": str(raw["description"])[:1000] if raw.get("description") else None,
        "metadata": raw.get("metadata") if isinstance(raw.get("metadata"), dict) else {},
    }


def rebuild_collection(collection_root: Path, output_dir: Path | None = None, include_static_preview: bool = False) -> dict[str, Any]:
    root = collection_root.resolve()
    output = (output_dir or root).resolve()
    if not root.is_dir() or not output.is_dir():
        raise FileNotFoundError("Collection and output directories must already exist.")
    if not within(output, root):
        raise ValueError("Generated catalog and index must remain inside the selected collection directory.")
    settings = read_json(root / "collection.meta.json", {})
    if not isinstance(settings, dict):
        raise ValueError("collection.meta.json must contain a JSON object.")
    if include_static_preview and not bool(settings.get("demonstration", False)):
        raise ValueError("Static text export is restricted to collections explicitly marked as demonstrations.")
    title = str(settings.get("title") or root.name.replace("_", " ").title())[:160]
    description = str(settings.get("description") or "A local document collection.")[:1000]
    collection_id = str(settings.get("collection_id") or re.sub(r"[^a-z0-9-]+", "-", title.lower()).strip("-"))[:100]
    fields = settings.get("metadata_fields") if isinstance(settings.get("metadata_fields"), list) else DEFAULT_FIELDS

    pdfs = []
    for path in root.rglob("*"):
        if path.suffix.lower() == ".pdf" and path.is_file():
            resolved = path.resolve()
            if not within(resolved, root):
                raise ValueError(f"PDF path escapes the selected collection: {path.name}")
            pdfs.append((path, resolved.relative_to(root).as_posix()))
    pdfs.sort(key=lambda item: item[1].casefold())
    if not pdfs:
        raise ValueError("No PDF documents were found in the selected collection.")

    documents = []
    page_rows = []
    for path, relative in pdfs:
        pages = extract_pages(path)
        doc_id = hashlib.sha256(relative.encode("utf-8")).hexdigest()[:20]
        record = {
            "document_id": doc_id,
            **metadata_for(path, root),
            "path": relative,
            "page_count": len(pages),
            "size_bytes": path.stat().st_size,
            "sha256": sha256_file(path),
        }
        documents.append(record)
        page_rows.extend((doc_id, number, text) for number, text in enumerate(pages, 1))

    catalog = {
        "schema_version": SCHEMA_VERSION,
        "collection_id": collection_id,
        "title": title,
        "description": description,
        "demonstration": bool(settings.get("demonstration", False)),
        "metadata_fields": fields,
        "categories": sorted({doc["category"] for doc in documents}, key=str.casefold),
        "documents": documents,
    }
    output.mkdir(parents=True, exist_ok=True)
    db_fd = tempfile.NamedTemporaryFile(prefix="archivelab-index-", suffix=".sqlite", dir=output, delete=False)
    db_fd.close()
    temporary_db = Path(db_fd.name)
    try:
        with sqlite3.connect(temporary_db) as db:
            db.execute("PRAGMA journal_mode=DELETE")
            db.execute("PRAGMA synchronous=FULL")
            db.execute("CREATE TABLE collection_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            db.execute("CREATE TABLE documents (document_id TEXT PRIMARY KEY, title TEXT NOT NULL, category TEXT NOT NULL, path TEXT NOT NULL, page_count INTEGER NOT NULL, sha256 TEXT NOT NULL)")
            db.execute("CREATE TABLE pages (document_id TEXT NOT NULL, page_number INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY(document_id,page_number))")
            db.execute("CREATE VIRTUAL TABLE page_fts USING fts5(document_id UNINDEXED, title, category, page_number UNINDEXED, text, tokenize='unicode61')")
            db.executemany("INSERT INTO documents VALUES (?,?,?,?,?,?)", [
                (d["document_id"], d["title"], d["category"], d["path"], d["page_count"], d["sha256"]) for d in documents
            ])
            db.executemany("INSERT INTO pages VALUES (?,?,?)", page_rows)
            title_by_id = {d["document_id"]: d["title"] for d in documents}
            category_by_id = {d["document_id"]: d["category"] for d in documents}
            db.executemany("INSERT INTO page_fts VALUES (?,?,?,?,?)", [
                (doc_id, title_by_id[doc_id], category_by_id[doc_id], page, text) for doc_id, page, text in page_rows
            ])
            db.executemany("INSERT INTO collection_meta VALUES (?,?)", [
                ("schema_version", str(SCHEMA_VERSION)), ("collection_id", collection_id),
                ("indexed_page_count", str(len(page_rows)))
            ])
            db.commit()
            if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("The new SQLite index failed integrity_check.")
        db.close()
        catalog_tmp = output / ".collection.json.tmp"
        catalog_tmp.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary_db.replace(output / "search.sqlite")
        catalog_tmp.replace(output / "collection.json")
    finally:
        if temporary_db.exists():
            temporary_db.unlink()

    if include_static_preview:
        preview = {
            "title": title, "description": description, "categories": catalog["categories"],
            "documents": [
                {k: doc.get(k) for k in ("document_id", "title", "category", "author", "date", "revision", "path", "page_count")}
                | {"pages": [{"page": n, "text": text} for n, text in enumerate(
                    [t for did, _, t in page_rows if did == doc["document_id"]], 1)]}
                for doc in documents
            ],
        }
        (output / "static-preview.json").write_text(json.dumps(preview, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"documents": len(documents), "pages": len(page_rows), "categories": catalog["categories"],
            "demonstration": catalog["demonstration"], "catalog": str(output / "collection.json"),
            "index": str(output / "search.sqlite")}


def main() -> int:
    parser = argparse.ArgumentParser(description="Build a fresh SQLite FTS5 index from a local PDF collection.")
    parser.add_argument("--collection-root", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=None)
    parser.add_argument("--static-preview", action="store_true", help="Export extracted text for the separate static demo.")
    args = parser.parse_args()
    print(json.dumps(rebuild_collection(args.collection_root, args.output_dir, args.static_preview), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

