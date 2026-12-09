import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from knowledgehub.ingestion.indexer import DATA_PACK, ingest_all


class IngestionTest(unittest.TestCase):
    def test_all_sources_duplicate_free_and_persistent(self):
        with tempfile.TemporaryDirectory() as temp:
            pack = Path(temp)
            (pack / "metadata").mkdir()
            (pack / "rag_documents").symlink_to(DATA_PACK / "rag_documents")
            database = pack / "chroma"
            metadata_path = pack / "metadata" / "document_metadata.json"
            records = json.loads(
                (DATA_PACK / "metadata" / "document_metadata.json").read_text()
            )
            records[0]["effective_date"] = None
            metadata_path.write_text(json.dumps(records))
            rejected = ingest_all("POL-001", data_pack=pack, database=database)
            self.assertEqual(rejected["documents"], 0)
            self.assertIn("POL-001", rejected["errors"][0]["file"])
            self.assertIn("effective_date", rejected["errors"][0]["reason"])

            # These dates and vectors exist only in this temporary test.
            for record in records:
                record["effective_date"] = "2026-01-01"
            metadata_path.write_text(json.dumps(records))

            def test_embeddings(texts):
                return [[1.0, float(len(text))] for text in texts]

            first = ingest_all(data_pack=pack, database=database, embed=test_embeddings)
            self.assertEqual(first["errors"], [])
            self.assertEqual(first["documents_by_source"], {
                "policy": 6, "sop": 5, "historical_claim": 8,
            })

            def unexpected_embedding(texts):
                self.fail("Unchanged documents should skip the embedding call")

            second = ingest_all(data_pack=pack, database=database, embed=unexpected_embedding)
            self.assertEqual(second["errors"], [])
            self.assertEqual(second["chunks"], first["chunks"])
            self.assertEqual(len(second["skipped"]), 19)

            result = subprocess.check_output([
                sys.executable, "-c",
                "import json, sys; from pathlib import Path; "
                "sys.path.insert(0, sys.argv[1]); "
                "from knowledgehub.ingestion.indexer import open_collection, get_demo_chunks; "
                "print(json.dumps(list(get_demo_chunks(open_collection(Path(sys.argv[2]))))))",
                str(ROOT / "src"), str(database),
            ], text=True)
            chunks = json.loads(result)
            self.assertEqual([chunk["metadata"]["source_type"] for chunk in chunks],
                             ["policy", "sop", "historical_claim"])
            for chunk in chunks:
                self.assertTrue(chunk["text"])
                self.assertEqual(chunk["metadata"]["page"], 1)
                self.assertEqual(chunk["metadata"]["effective_date"], "2026-01-01")
