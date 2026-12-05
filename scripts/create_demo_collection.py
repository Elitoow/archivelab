from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = ROOT / "collection" / "demo"


def pdf_escape(value: str) -> str:
    return value.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(path: Path, pages: list[tuple[str, list[str]]]) -> None:
    objects: list[bytes] = []
    page_ids = [3 + 2 * i for i in range(len(pages))]
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(("<< /Type /Pages /Kids [" + " ".join(f"{i} 0 R" for i in page_ids) +
                    f"] /Count {len(pages)} >>").encode("ascii"))
    for i, (heading, lines) in enumerate(pages):
        page_id, content_id = page_ids[i], page_ids[i] + 1
        font_id = 3 + 2 * len(pages)
        page_obj = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> /Contents {content_id} 0 R >>"
        ).encode("ascii")
        text_lines = [f"BT /F1 18 Tf 54 742 Td ({pdf_escape(heading)}) Tj /F1 11 Tf"]
        y = 706
        for line in lines:
            text_lines.append(f"1 0 0 1 54 {y} Tm ({pdf_escape(line)}) Tj")
            y -= 25
        stream = ("\n".join(text_lines) + "\nET\n").encode("ascii")
        content_obj = f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"endstream"
        while len(objects) < page_id - 1:
            objects.append(b"<< >>")
        objects.extend([page_obj, content_obj])
    font_id = 3 + 2 * len(pages)
    while len(objects) < font_id - 1:
        objects.append(b"<< >>")
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")

    output = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for number, body in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode("ascii"))
        output.extend(body)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects)+1}\n".encode("ascii"))
    output.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(
        f"trailer\n<< /Size {len(objects)+1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(output)


def write_document(relative: str, title: str, category: str, author: str, keywords: list[str],
                   description: str, pages: list[tuple[str, list[str]]]) -> None:
    target = COLLECTION / "documents" / relative
    make_pdf(target, pages)
    metadata = {
        "title": title, "category": category, "author": author, "date": "2026-12-05",
        "revision": "demo-1", "keywords": keywords, "description": description,
        "metadata": {"collection": "Synthetic demonstration", "source": "Original generated sample"},
    }
    target.with_suffix(".metadata.json").write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    (COLLECTION / "collection.meta.json").write_text(json.dumps({
        "collection_id": "archivelab-synthetic-demo",
        "title": "ArchiveLab Synthetic Demonstration Collection",
        "description": "Original fictional technical records for offline search and PDF-reader demonstration.",
        "demonstration": True,
        "metadata_fields": [
            {"key": "author", "label": "Author"}, {"key": "date", "label": "Date"},
            {"key": "revision", "label": "Revision"}, {"key": "keywords", "label": "Keywords"},
            {"key": "description", "label": "Description"},
        ],
    }, indent=2) + "\n", encoding="utf-8")

    write_document("engineering/beam-fatigue.pdf", "Beam Fatigue Design Memo", "Engineering",
        "ArchiveLab Demo Team", ["beam", "fatigue", "strain"],
        "A fictional engineering memo about a laboratory beam test.", [
        ("Test setup", ["This synthetic memo describes a fictional aluminum beam specimen.",
                        "The team records span, support spacing, and a repeatable load cycle.",
                        "A strain gauge is placed near the centerline for comparison.",
                        "No values in this demonstration describe a real structure."]),
        ("Load sequence", ["The actuator applies a slow triangular load for each cycle.",
                           "The operator checks deflection at fixed load increments.",
                           "A second pass repeats the sequence after a cool-down period.",
                           "Fatigue is treated as a change in response across repeated cycles."]),
        ("Review notes", ["The sample results indicate a stable elastic range in this fiction.",
                          "A nonlinear response would trigger a stop and a fixture inspection.",
                          "The report stores units, sensor position, and calibration date.",
                          "This document is original demonstration content, not engineering advice."]),
    ])
    write_document("mechanics/rotor-balance.pdf", "Rotor Balance Field Guide", "Mechanics",
        "ArchiveLab Demo Team", ["rotor", "balance", "vibration"],
        "A fictional workshop guide to balancing a small rotor assembly.", [
        ("Assembly check", ["Inspect the fictional rotor, hub, and fasteners before rotation.",
                            "Mark the reference angle on the hub and record the setup.",
                            "A guard stays closed during every powered test.",
                            "The guide uses invented measurements for interface testing."]),
        ("Vibration survey", ["A sensor records vibration at the bearing housing.",
                             "The operator compares amplitude at two safe test speeds.",
                             "A phase mark helps locate a trial mass during the next pass.",
                             "Stop if the reading exceeds the fictional bench limit."]),
        ("Balance revision", ["A trial mass changes the response in the expected direction.",
                              "The final note records mass, radius, and angular position.",
                              "A second operator confirms the repeat measurement.",
                              "These procedures are a synthetic library example only."]),
    ])
    write_document("software/indexer-maintenance.pdf", "Offline Indexer Maintenance Notes", "Software",
        "ArchiveLab Demo Team", ["sqlite", "search", "index"],
        "A fictional software note about rebuilding a local full-text index.", [
        ("Fresh database", ["The indexer reads PDF pages and creates a new SQLite database.",
                            "Each extracted page receives a document identifier and page number.",
                            "The FTS5 table stores searchable text and category metadata.",
                            "A build check runs integrity_check before replacing the old generated index."]),
        ("Query handling", ["Search input is tokenized and passed through bound SQL parameters.",
                            "Exact phrase mode uses a quoted phrase in the FTS query.",
                            "Category filters use a separate parameter and never SQL string interpolation.",
                            "A preview build may export text JSON for a separate static demonstration."]),
        ("Maintenance record", ["The operator checks file hashes before opening the library.",
                                "A document change requires an explicit rebuild of the local index.",
                                "The log stores routes and status but omits search queries.",
                                "All scenarios in this note are fictional software examples."]),
    ])
    write_document("simulation/orbit-sandbox.pdf", "Orbit Sandbox Experiment", "Simulation",
        "ArchiveLab Demo Team", ["orbit", "simulation", "timestep"],
        "A fictional simulation notebook for a toy orbital sandbox.", [
        ("Model assumptions", ["The sandbox uses invented bodies with simplified circular orbits.",
                               "The simulation advances positions with a fixed timestep.",
                               "A small timestep reduces visible drift in the rendered path.",
                               "This example does not model a real mission or astronomical data."]),
        ("Parameter sweep", ["A sweep varies initial speed while holding the radius constant.",
                             "The output records period, distance, and a compact status label.",
                             "One deliberately unstable run demonstrates an escape trajectory.",
                             "The chart uses synthetic values generated for this fictional exercise."]),
        ("Replay notes", ["A saved seed recreates the same initial conditions.",
                          "The reader can search for timestep, radius, or escape trajectory.",
                          "Each page is indexed independently so search results can link to pages.",
                          "The scenario exists only to exercise document navigation."]),
    ])
    write_document("project-history/atlas-spring-log.pdf", "Atlas Spring Project Log", "Fictional Project History",
        "ArchiveLab Demo Team", ["atlas", "prototype", "revision"],
        "An original fictional history of a small engineering prototype.", [
        ("Project opening", ["The fictional Atlas team starts with a paper sketch and a parts list.",
                             "The first prototype uses a wooden frame and a borrowed dial indicator.",
                             "A notebook assigns every revision a short identifier.",
                             "All people, names, places, and events in this log are invented."]),
        ("Prototype review", ["The first review finds that the bracket flexes during the bench test.",
                              "A second revision adds a triangular brace and a wider base.",
                              "The team stores photographs separately from the searchable PDF.",
                              "The new test repeats the original load path for comparison."]),
        ("Handoff", ["The final workshop note lists open issues and the next owner.",
                     "A maintenance checklist travels with the prototype.",
                     "The archive preserves both revisions instead of merging their wording.",
                     "This fictional history is created solely for ArchiveLab's demo collection."]),
        ("Closing record", ["The Atlas spring prototype is retired after a successful classroom exercise.",
                            "Its design notes remain available for local search and PDF reading.",
                            "The project never existed outside this synthetic sample.",
                            "No private archive, historical text, or external source was used."]),
    ])

    result = subprocess.run([
        sys.executable, str(ROOT / "scripts" / "rebuild_index.py"),
        "--collection-root", str(COLLECTION), "--static-preview",
    ], cwd=ROOT, check=False)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())

