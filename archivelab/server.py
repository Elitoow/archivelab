from __future__ import annotations

import argparse
import json
import mimetypes
import os
import re
import sqlite3
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from indexer import sha256_file, within

APP_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = APP_ROOT.parent
MAX_STATE_BYTES = 256 * 1024
SEARCH_LIMIT = 80
STATIC_EXTENSIONS = {".html", ".css", ".js", ".svg", ".ico"}


def resolve_from_project(value: str, root: Path) -> Path:
    path = Path(value)
    return (path if path.is_absolute() else root / path).resolve()


def load_runtime(config_path: Path, collection_override: str | None = None):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    root = resolve_from_project(collection_override or config["collection_root"], PROJECT_ROOT)
    catalog_path = (root / config.get("catalog_filename", "collection.json")).resolve()
    index_path = (root / config.get("index_filename", "search.sqlite")).resolve()
    state_dir = resolve_from_project(config.get("state_dir", "state"), PROJECT_ROOT)
    if not root.is_dir() or not within(catalog_path, root) or not catalog_path.is_file():
        raise FileNotFoundError("The configured collection catalog is unavailable.")
    if not within(index_path, root) or not index_path.is_file():
        raise FileNotFoundError("The configured collection index is unavailable. Run scripts/rebuild_index.py.")
    state_dir.mkdir(parents=True, exist_ok=True)
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    if catalog.get("schema_version") != 1 or not isinstance(catalog.get("documents"), list):
        raise ValueError("Unsupported or invalid collection catalog.")
    documents = {doc["document_id"]: doc for doc in catalog["documents"]}
    for doc in documents.values():
        path = (root / doc["path"]).resolve()
        if not within(path, root) or not path.is_file():
            raise FileNotFoundError("A catalog document path is missing or outside the collection.")
        if sha256_file(path) != doc["sha256"]:
            raise ValueError("A collection PDF no longer matches its catalog SHA-256.")
    with sqlite3.connect(f"file:{index_path.as_posix()}?mode=ro", uri=True) as db:
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("Collection SQLite index failed integrity_check.")
        fts = db.execute("SELECT sql FROM sqlite_master WHERE name='page_fts'").fetchone()
        if not fts or "fts5" not in fts[0].lower():
            raise ValueError("Collection search index is not FTS5.")
        document_count = db.execute("SELECT count(*) FROM documents").fetchone()[0]
        page_count = db.execute("SELECT count(*) FROM pages").fetchone()[0]
        if document_count != len(documents):
            raise ValueError("Catalog and SQLite document counts differ.")
    state_path = state_dir / "reading_state.json"
    if not state_path.exists():
        state_path.write_text(json.dumps({"last_read": None, "favorites": [], "bookmarks": []}, indent=2) + "\n", encoding="utf-8")
    return {"config": config, "collection_root": root, "catalog": catalog, "documents": documents,
            "index_path": index_path, "state_path": state_path,
            "startup": {"catalog": "PASS", "sqlite_integrity": "PASS", "documents": document_count,
                        "indexed_pages": page_count}, "state_lock": threading.RLock()}


def fts_query(raw: str, exact: bool) -> str:
    raw = raw.strip()
    if not raw or len(raw) > 240:
        raise ValueError("Enter a search term between 1 and 240 characters.")
    tokens = re.findall(r"[^\W_]+", raw, flags=re.UNICODE)
    if not tokens:
        raise ValueError("The query contains no searchable terms.")
    quoted = ['"' + token.replace('"', '""') + '"' for token in tokens]
    return '"' + " ".join(tokens) + '"' if exact else " AND ".join(quoted)


def safe_state(runtime, value):
    if not isinstance(value, dict):
        raise ValueError("Reading state must be an object.")
    documents = runtime["documents"]
    last = value.get("last_read")
    if last is not None:
        if not isinstance(last, dict):
            raise ValueError("Last-read state must be an object.")
        doc_id = str(last.get("document_id", ""))
        doc = documents.get(doc_id)
        page = int(last.get("page", 1))
        if not doc or not 1 <= page <= int(doc["page_count"]):
            raise ValueError("Last-read reference is outside the collection.")
        last = {"document_id": doc_id, "page": page}
    favorites = []
    for doc_id in value.get("favorites", []):
        doc_id = str(doc_id)
        if doc_id in documents and doc_id not in favorites:
            favorites.append(doc_id)
    bookmarks = []
    for item in value.get("bookmarks", []):
        if not isinstance(item, dict):
            raise ValueError("Bookmark entries must be objects.")
        doc_id = str(item.get("document_id", ""))
        page = int(item.get("page", 1))
        if doc_id not in documents or not 1 <= page <= int(documents[doc_id]["page_count"]):
            raise ValueError("A bookmark reference is outside the collection.")
        bookmarks.append({"document_id": doc_id, "page": page, "label": str(item.get("label", ""))[:160]})
    return {"last_read": last, "favorites": favorites, "bookmarks": bookmarks}


class LibraryHandler(BaseHTTPRequestHandler):
    server_version = "ArchiveLab/0.1"
    sys_version = ""

    def log_message(self, fmt, *args):
        # Omit query strings and document identifiers from local access logs.
        print(f"{self.client_address[0]} {self.command} {self.path.split('?')[0]}")

    @property
    def runtime(self):
        return self.server.runtime

    def _headers(self, content_type: str, length: int | None = None, extra: dict | None = None):
        self.send_header("Content-Type", content_type)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        if length is not None:
            self.send_header("Content-Length", str(length))
        for key, value in (extra or {}).items():
            self.send_header(key, value)

    def _json(self, value, status=HTTPStatus.OK):
        raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", len(raw))
        self.end_headers()
        self.wfile.write(raw)

    def _bytes(self, raw: bytes, content_type: str, extra=None):
        self.send_response(HTTPStatus.OK)
        self._headers(content_type, len(raw), extra)
        self.end_headers()
        self.wfile.write(raw)

    def _origin_ok(self):
        host = self.headers.get("Host", "")
        if not (host.startswith("127.0.0.1:") or host.startswith("localhost:")):
            return False
        origin = self.headers.get("Origin")
        return not origin or origin.startswith("http://127.0.0.1:") or origin.startswith("http://localhost:")

    def _read_state(self):
        with self.runtime["state_lock"]:
            return json.loads(self.runtime["state_path"].read_text(encoding="utf-8"))

    def do_GET(self):
        if not self._origin_ok():
            return self._json({"error": "This local application accepts loopback requests only."}, HTTPStatus.FORBIDDEN)
        split = urllib.parse.urlsplit(self.path)
        params = urllib.parse.parse_qs(split.query, keep_blank_values=True)
        try:
            if split.path == "/api/health":
                return self._json({"status": "ready", **self.runtime["startup"], "external_services": 0})
            if split.path == "/api/bootstrap":
                catalog = self.runtime["catalog"]
                return self._json({"collection": {k: catalog.get(k) for k in
                                   ("collection_id", "title", "description", "demonstration", "metadata_fields")},
                                   "categories": catalog["categories"], "documents": catalog["documents"],
                                   "counts": {"documents": len(catalog["documents"]),
                                              "pages": sum(int(d["page_count"]) for d in catalog["documents"]),
                                              "categories": len(catalog["categories"])},
                                   "state": self._read_state()})
            if split.path == "/api/search":
                return self._search(params)
            if split.path == "/api/document":
                return self._document(params.get("id", [""])[0])
            if split.path == "/api/media":
                return self._media(params)
            if split.path == "/api/state":
                return self._json(self._read_state())
            if split.path == "/api/state/export":
                raw = self.runtime["state_path"].read_bytes()
                return self._bytes(raw, "application/json; charset=utf-8",
                                   {"Content-Disposition": 'attachment; filename="archivelab-reading-state.json"'})
            return self._static(split.path)
        except ValueError as exc:
            return self._json({"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except (FileNotFoundError, KeyError):
            return self._json({"error": "The requested collection item is unavailable."}, HTTPStatus.NOT_FOUND)
        except sqlite3.Error:
            return self._json({"error": "The local search index could not be queried."}, HTTPStatus.INTERNAL_SERVER_ERROR)
        except Exception:
            return self._json({"error": "A local request failed."}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_POST(self):
        if not self._origin_ok():
            return self._json({"error": "This local application accepts loopback requests only."}, HTTPStatus.FORBIDDEN)
        split = urllib.parse.urlsplit(self.path)
        try:
            if split.path != "/api/state":
                return self._json({"error": "Route not found."}, HTTPStatus.NOT_FOUND)
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0 or length > MAX_STATE_BYTES:
                return self._json({"error": "Reading-state payload exceeds the allowed size."}, HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            state = safe_state(self.runtime, data)
            temporary = self.runtime["state_path"].with_suffix(".tmp")
            with self.runtime["state_lock"]:
                temporary.write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                os.replace(temporary, self.runtime["state_path"])
            return self._json({"status": "saved", "state": state})
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            return self._json({"error": f"Invalid request: {exc}"}, HTTPStatus.BAD_REQUEST)

    def _search(self, params):
        query = params.get("q", [""])[0]
        expression = fts_query(query, params.get("exact", ["0"])[0] == "1")
        category = params.get("category", [""])[0].strip()
        sql = ("SELECT document_id,title,category,page_number,"
               "snippet(page_fts,4,char(30),char(31),' … ',16) "
               "FROM page_fts WHERE page_fts MATCH ?")
        values = [expression]
        count_sql = "SELECT count(*) FROM page_fts WHERE page_fts MATCH ?"
        count_values = [expression]
        if category:
            sql += " AND category=?"
            values.append(category)
            count_sql += " AND category=?"
            count_values.append(category)
        sql += " ORDER BY rank LIMIT ?"
        values.append(SEARCH_LIMIT)
        with sqlite3.connect(f"file:{self.runtime['index_path'].as_posix()}?mode=ro", uri=True) as db:
            rows = db.execute(sql, values).fetchall()
            count = db.execute(count_sql, count_values).fetchone()[0]
        results = []
        for doc_id, title, doc_category, page, snippet in rows:
            doc = self.runtime["documents"].get(doc_id)
            if doc:
                results.append({"document_id": doc_id, "title": title, "category": doc_category,
                                "page": page, "snippet": snippet, "path": doc["path"]})
        return self._json({"query": query, "count": count, "results": results})

    def _document(self, doc_id):
        doc = self.runtime["documents"].get(doc_id)
        if not doc:
            return self._json({"error": "Document not found."}, HTTPStatus.NOT_FOUND)
        return self._json({"document": doc})

    def _media(self, params):
        doc_id = params.get("id", [""])[0]
        doc = self.runtime["documents"].get(doc_id)
        if not doc:
            return self._json({"error": "Document not found."}, HTTPStatus.NOT_FOUND)
        path = (self.runtime["collection_root"] / doc["path"]).resolve()
        if not within(path, self.runtime["collection_root"]) or path.suffix.lower() != ".pdf":
            return self._json({"error": "The requested document is outside the collection."}, HTTPStatus.FORBIDDEN)
        if not path.is_file() or sha256_file(path) != doc["sha256"]:
            return self._json({"error": "The document is missing or changed."}, HTTPStatus.NOT_FOUND)
        size = path.stat().st_size
        header = self.headers.get("Range", "")
        if header:
            match = re.fullmatch(r"bytes=(\d*)-(\d*)", header.strip())
            if not match:
                return self._json({"error": "Invalid byte range."}, HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            start = int(match.group(1) or 0)
            end = min(int(match.group(2)) if match.group(2) else size - 1, size - 1)
            if start > end or start >= size:
                return self._json({"error": "Byte range is outside the document."}, HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            with path.open("rb") as stream:
                stream.seek(start)
                raw = stream.read(end - start + 1)
            self.send_response(HTTPStatus.PARTIAL_CONTENT)
            self._headers("application/pdf", len(raw), {"Accept-Ranges": "bytes",
                          "Content-Range": f"bytes {start}-{end}/{size}",
                          "Content-Disposition": f'inline; filename="{path.name}"'})
            self.end_headers()
            self.wfile.write(raw)
            return
        return self._bytes(path.read_bytes(), "application/pdf", {"Accept-Ranges": "bytes",
                           "Content-Disposition": f'inline; filename="{path.name}"'})

    def _static(self, url_path):
        relative = urllib.parse.unquote(url_path.lstrip("/")) or "index.html"
        if "\\" in relative or any(part in (".", "..") for part in Path(relative).parts):
            return self._json({"error": "Resource not found."}, HTTPStatus.NOT_FOUND)
        target = (APP_ROOT / "static" / relative).resolve()
        if not within(target, APP_ROOT / "static") or not target.is_file() or target.suffix.lower() not in STATIC_EXTENSIONS:
            return self._json({"error": "Resource not found."}, HTTPStatus.NOT_FOUND)
        raw = target.read_bytes()
        content_type = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type += "; charset=utf-8"
        policy = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; frame-src 'self'; connect-src 'self'; object-src 'self'; base-uri 'self'; form-action 'self'"
        return self._bytes(raw, content_type, {"Content-Security-Policy": policy})


def make_server(runtime, host: str, port: int):
    class LocalServer(ThreadingHTTPServer):
        daemon_threads = True
        allow_reuse_address = True
    server = LocalServer((host, port), LibraryHandler)
    server.runtime = runtime
    return server


def main():
    parser = argparse.ArgumentParser(description="Run the local ArchiveLab library.")
    parser.add_argument("--config", type=Path, default=PROJECT_ROOT / "config.json")
    parser.add_argument("--collection-root", help="Override the configured collection directory.")
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    runtime = load_runtime(args.config, args.collection_root)
    host = runtime["config"].get("host", "127.0.0.1")
    if host != "127.0.0.1":
        raise SystemExit("The server must bind exclusively to 127.0.0.1.")
    port = args.port or int(runtime["config"].get("port", 8765))
    if not 1 <= port <= 65535:
        raise SystemExit("Invalid port.")
    server = make_server(runtime, host, port)
    url = f"http://127.0.0.1:{port}/"
    print(f"ArchiveLab is available locally at {url}")
    print(f"Collection: {runtime['catalog']['title']} ({runtime['startup']['documents']} documents)")
    print("No external runtime services are used.")
    if not args.no_browser:
        import threading
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever(poll_interval=0.3)
    except KeyboardInterrupt:
        print("\nArchiveLab server stopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

