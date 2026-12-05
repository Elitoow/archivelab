from __future__ import annotations

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = ROOT / "collection" / "demo"
DOCS = ROOT / "docs"
PDF_OUT = DOCS / "demo-pdfs"


def main() -> int:
    preview_path = COLLECTION / "static-preview.json"
    catalog = json.loads((COLLECTION / "collection.json").read_text(encoding="utf-8"))
    if not catalog.get("demonstration"):
        raise SystemExit("Static preview generation is restricted to the synthetic demo collection.")
    preview = json.loads(preview_path.read_text(encoding="utf-8"))
    PDF_OUT.mkdir(parents=True, exist_ok=True)
    for document in preview["documents"]:
        name = document["document_id"] + ".pdf"
        source = (COLLECTION / document["path"]).resolve()
        source.relative_to(COLLECTION.resolve())
        shutil.copyfile(source, PDF_OUT / name)
        document["pdf_url"] = "demo-pdfs/" + name
    (DOCS / "demo-index.json").write_text(json.dumps(preview, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"documents": len(preview["documents"]), "pages": sum(len(d["pages"]) for d in preview["documents"]),
                      "copied_pdfs": len(list(PDF_OUT.glob("*.pdf"))), "synthetic_only": True}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

