from __future__ import annotations

import json
import ipaddress
import os
import shutil
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from archivelab.indexer import rebuild_collection

ROOT = Path(__file__).resolve().parents[1]


def validate_test_base(value: str) -> str:
    try:
        parsed = urlsplit(value)
        address = ipaddress.ip_address(parsed.hostname or "")
        port = parsed.port
    except ValueError as exc:
        raise ValueError("Test endpoint must be a valid IPv4 loopback URL.") from exc
    if (parsed.scheme != "http" or address.version != 4 or not address.is_loopback or port is None
            or parsed.username or parsed.password or parsed.path not in ("", "/") or parsed.query or parsed.fragment):
        raise ValueError("Test endpoint must be an HTTP IPv4 loopback URL with a port and no extra path.")
    return f"http://{address.compressed}:{port}"


BASE = validate_test_base(os.environ.get("ARCHIVELAB_TEST_URL", "http://127.0.0.1:8766"))


def request(path: str, data=None, headers=None):
    payload = None if data is None else json.dumps(data, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(BASE + path, data=payload, headers=headers or {},
                                 method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


class ArchiveLabTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        status, _, raw = request("/api/bootstrap")
        if status != 200:
            raise RuntimeError("Start the local ArchiveLab server first.")
        cls.bootstrap = json.loads(raw)
        cls.doc = cls.bootstrap["documents"][0]

    def test_catalog_and_local_startup(self):
        status, _, raw = request("/api/health")
        self.assertEqual(status, 200)
        health = json.loads(raw)
        self.assertEqual(health["catalog"], "PASS")
        self.assertEqual(health["sqlite_integrity"], "PASS")
        self.assertEqual(health["external_services"], 0)
        self.assertEqual(len(self.bootstrap["documents"]), 5)
        self.assertEqual(self.bootstrap["counts"]["pages"], 16)
        self.assertTrue(self.bootstrap["collection"]["demonstration"])
        self.assertEqual(len(self.bootstrap["categories"]), 5)

    def test_test_endpoint_rejects_non_loopback_hosts(self):
        self.assertEqual(validate_test_base("http://127.0.0.1:8766"), "http://127.0.0.1:8766")
        for value in ("http://localhost:8766", "https://127.0.0.1:8766", "http://example.com:8766",
                      "http://127.0.0.1:8766/elsewhere", "file:///tmp/test"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_test_base(value)

    def test_full_text_unicode_phrase_and_category_search(self):
        status, _, raw = request("/api/search?q=rotor&category=Mechanics")
        self.assertEqual(status, 200)
        result = json.loads(raw)
        self.assertGreater(result["count"], 0)
        self.assertTrue(all(row["category"] == "Mechanics" for row in result["results"]))
        status, _, raw = request("/api/search?q=SQLite%20database&exact=1")
        self.assertEqual(status, 200)
        self.assertGreater(json.loads(raw)["count"], 0)
        status, _, _ = request("/api/search?q=%2A%2A%2A")
        self.assertEqual(status, 400)
        status, _, _ = request("/api/search?q=")
        self.assertEqual(status, 400)

    def test_document_pdf_range_and_path_rejection(self):
        doc_id = self.doc["document_id"]
        status, headers, raw = request(f"/api/media?id={doc_id}", headers={"Range": "bytes=0-7"})
        self.assertEqual(status, 206)
        self.assertTrue(raw.startswith(b"%PDF-"))
        self.assertEqual(headers.get("Content-Range").split("/")[0], "bytes 0-7")
        status, _, _ = request("/api/media?id=../../secret")
        self.assertEqual(status, 404)
        status, _, raw = request("/api/document?id=unknown")
        self.assertEqual(status, 404)

    def test_reading_state_is_separate_and_validated(self):
        doc_id = self.doc["document_id"]
        state = {"last_read": {"document_id": doc_id, "page": 1},
                 "favorites": [doc_id], "bookmarks": [{"document_id": doc_id, "page": 1, "label": "Start"}]}
        status, _, raw = request("/api/state", state, {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["state"]["favorites"], [doc_id])
        status, _, raw = request("/api/state")
        self.assertEqual(json.loads(raw)["bookmarks"][0]["page"], 1)
        status, _, _ = request("/api/state", {"last_read": {"document_id": "../../bad", "page": 1}})
        self.assertEqual(status, 400)
        status, _, _ = request("/api/state", {"last_read": "../../bad"})
        self.assertEqual(status, 400)
        status, _, raw = request("/api/state", {"last_read": None, "favorites": [], "bookmarks": []},
                                 {"Content-Type": "application/json"})
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(raw)["state"]["favorites"], [])

    def test_host_origin_and_static_traversal_guards(self):
        req = urllib.request.Request(BASE + "/api/health", headers={"Host": "outside.example"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)
        req = urllib.request.Request(BASE + "/api/health", headers={"Origin": "https://outside.example"})
        with self.assertRaises(urllib.error.HTTPError) as caught:
            urllib.request.urlopen(req, timeout=5)
        self.assertEqual(caught.exception.code, 403)
        status, _, _ = request("/..%2F..%2Fconfig.json")
        self.assertEqual(status, 404)

    def test_rebuild_creates_a_fresh_fts_index(self):
        with tempfile.TemporaryDirectory(prefix="archivelab-test-") as temp:
            root = Path(temp) / "collection"
            shutil.copytree(ROOT / "collection" / "demo" / "documents", root / "documents")
            shutil.copy2(ROOT / "collection" / "demo" / "collection.meta.json", root / "collection.meta.json")
            result = rebuild_collection(root)
            self.assertEqual(result["documents"], 5)
            self.assertEqual(result["pages"], 16)
            self.assertTrue((root / "collection.json").is_file())
            self.assertTrue((root / "search.sqlite").is_file())
            import sqlite3
            db = sqlite3.connect(root / "search.sqlite")
            try:
                self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0], "ok")
                self.assertEqual(db.execute("SELECT count(*) FROM page_fts WHERE page_fts MATCH 'rotor'").fetchone()[0], 3)
            finally:
                db.close()
            self.assertFalse((root / "search.sqlite-wal").exists())
            outside = Path(temp) / "outside"
            outside.mkdir()
            with self.assertRaises(ValueError):
                rebuild_collection(root, outside)
            meta = json.loads((root / "collection.meta.json").read_text(encoding="utf-8"))
            meta["demonstration"] = False
            (root / "collection.meta.json").write_text(json.dumps(meta), encoding="utf-8")
            with self.assertRaises(ValueError):
                rebuild_collection(root, include_static_preview=True)

    def test_ui_contains_generic_brand_and_local_reader(self):
        status, _, raw = request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"ArchiveLab", raw)
        self.assertIn(b"library.js", raw)
        self.assertNotIn(b"archive-e3", raw.lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)

