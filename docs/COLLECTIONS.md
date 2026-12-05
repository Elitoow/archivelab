# Using document collections

## Supported input

ArchiveLab indexes PDF files. Each PDF is extracted page by page. Image-only scans are not searchable because OCR is not included. Encrypted PDFs that cannot be read are rejected by the indexer.

## Folder layout

You may group PDFs in any number of category folders:

```text
my-collection/
  engineering/
    beam-study.pdf
    beam-study.metadata.json
  software/
    design-notes.pdf
```

The folder name becomes the default category. A sidecar with the same basename as the PDF can override it:

```json
{
  "title": "Beam Study",
  "category": "Structures",
  "author": "Research group",
  "date": "2025-04-18",
  "revision": "2",
  "keywords": ["beam", "fatigue"],
  "description": "Short user-supplied description.",
  "metadata": {"project_code": "EXAMPLE-01"}
}
```

Only metadata present in the PDF name/folder or sidecar is indexed. Unknown details remain empty; ArchiveLab does not infer publication history or authorship.

## Build or rebuild the index

Install the pinned dependency and choose a collection directory that already exists:

```powershell
py -3 -m pip install -r requirements.txt
py -3 scripts/rebuild_index.py --collection-root "C:\path\to\my-collection"
```

The script creates `collection.json` and `search.sqlite` inside that collection. Keep both with the PDFs. Rebuilding scans PDF files recursively and replaces the generated catalog/index after a temporary index is complete. Back up user-authored sidecars separately.

To open a collection, update `collection_root` in `config.json`. A relative path is resolved from the ArchiveLab project directory and keeps the setup portable. Absolute collection paths are accepted for local use, but the project does not package or upload the collection.

## Privacy and redistribution

Treat imported PDFs, extracted text, catalogs, indexes, logs, and browser reading state as potentially private. Keep them outside public source control. Check document permissions before sharing or redistributing files.
