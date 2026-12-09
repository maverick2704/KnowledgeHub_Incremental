import argparse
import json
import sys
from pathlib import Path

# Run this script directly from the repository without installing our own package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.ingestion.indexer import (
    DATABASE, get_demo_chunks, ingest_all, open_collection, reindex_document,
)


def main():
    parser = argparse.ArgumentParser(description="Load or inspect the Day 32 knowledge base.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--reindex", metavar="DOCUMENT_ID")
    mode.add_argument("--verify", action="store_true", help="Read three known chunks after restart.")
    args = parser.parse_args()

    if args.verify:
        if not (DATABASE / "chroma.sqlite3").is_file():
            parser.exit(1, "ChromaDB is empty. Run ingestion first.\n")
        try:
            print(json.dumps(list(get_demo_chunks(open_collection())), indent=2))
        except ValueError as error:
            parser.exit(1, f"{error}\n")
        return 0

    report = reindex_document(args.reindex) if args.reindex else ingest_all()
    print(json.dumps(report, indent=2))
    return 1 if report["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
