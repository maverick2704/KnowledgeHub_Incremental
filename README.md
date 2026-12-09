# KnowledgeHub

KnowledgeHub is a motor claims assistant built one day at a time. Day 32 builds the searchable document collection used by the later lessons.

## Day 32 setup

The project uses Python 3.10 or later. Select `.venv` as the Python interpreter and notebook kernel in VS Code.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
```

Fill in `GEMINI_API_KEY` in the local `.env` file. If that file is missing, copy `.env.example` to `.env`.

The supplied PDFs and metadata live in `KnowledgeHub_Synthetic_Data_Pack/`. Add the intended document effective dates in YYYY-MM-DD format to `metadata/document_metadata.json` inside that pack. All 19 dates are currently blank. The importer reports the missing fields and rejects those records. Dates on individual policy contracts describe those contracts and cannot supply document version dates.

## Ingest and inspect

Run these commands from the project root.

```sh
python scripts/ingest_all.py
python scripts/ingest_all.py
python scripts/ingest_all.py --verify
```

The first run lists imported documents and errors. The second should report the existing files as skipped and show the same chunk count. The third starts a new process and reads one known chunk per source type. Use `python scripts/ingest_all.py --reindex POL-001` after updating one document.

The pipeline uses pypdf, a recursive text splitter, Gemini text embeddings and persistent ChromaDB. Chroma stores the text, numerical embedding and source metadata together under IDs such as `POL-001-chunk-0`. The Day 32 notebook compares chunk sizes and explores local sentence embeddings. [Gemini embedding guide](https://ai.google.dev/gemini-api/docs/embeddings)

Run the local checks with `python -m unittest discover -s tests -v`. They use a temporary store and test vectors, so they work before you add a key or document dates.

[Day 32 presentation notes](day_documentation/Day_32.pdf)
