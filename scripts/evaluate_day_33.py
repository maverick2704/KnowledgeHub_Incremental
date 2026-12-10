import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import sys
from pathlib import Path
from statistics import mean

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.ingestion.chunking import chunk_documents
from knowledgehub.ingestion.indexer import DATA_PACK, DATABASE, ROOT, open_collection
from knowledgehub.ingestion.loaders import load_documents, normalise_documents
from knowledgehub.rag.answers import answer_from_chunks
from knowledgehub.retrieval.search import get_bm25_chunks, search_rankings


def load_local_chunks():
    """Read PDFs directly for the offline BM25 evaluation, without writing an index."""
    records = json.loads((DATA_PACK / "metadata/document_metadata.json").read_text())
    chunks = []
    for record in records:
        metadata = {field: record[field] for field in ("document_id", "source_type")}
        pages = normalise_documents(load_documents(DATA_PACK / record["file_pdf"]))
        for chunk in chunk_documents(pages, metadata):
            chunks.append({
                "chunk_id": chunk["id"], "text": chunk["text"], "metadata": chunk["metadata"],
            })
    return chunks


def score_question(case, chunks):
    expected = set(case["expected_sources"])
    top_five = [chunk["metadata"]["document_id"] for chunk in chunks[:5]]
    first_match = next(
        (rank for rank, chunk in enumerate(chunks, start=1)
         if chunk["metadata"]["document_id"] in expected),
        None,
    )
    return {
        "Recall@5": len(expected.intersection(top_five)) / len(expected) if expected else None,
        "MRR": (1 / first_match if first_match else 0) if expected else None,
    }


def summarize(rows):
    summary = {}
    for method in dict.fromkeys(row["method"] for row in rows):
        summary[method] = {}
        for metric in ("Recall@5", "MRR", "citation_valid", "abstention_correct", "faithful", "relevant", "generation_available"):
            scores = [row[metric] for row in rows
                      if row["method"] == method and row.get(metric) is not None]
            summary[method][metric] = round(mean(scores), 3) if scores else None
    return summary


def grade_answer(row, chunks):
    response = answer_from_chunks(row["question"], chunks, row["method"])
    row.update(response)
    chunk_ids = {chunk["chunk_id"] for chunk in chunks}
    available = response.get("generation_available", True)
    row["generation_available"] = available
    row["citation_valid"] = (
        None if response["abstained"] or not available else bool(response["citations"]) and
        all(citation["chunk_id"] in chunk_ids for citation in response["citations"])
    )
    row["abstention_correct"] = (
        response["abstained"] == (not row["expected_sources"]) if available else None
    )
    row["faithful"] = None
    row["relevant"] = None


def main():
    parser = argparse.ArgumentParser(description="Compare Day 33 search methods.")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--offline", action="store_true", help="Evaluate BM25 directly on the PDFs.")
    mode.add_argument("--answers", action="store_true", help="Generate answers for all three methods.")
    mode.add_argument("--retry-unavailable", type=Path, help="Retry only unavailable answers from a saved report.")
    mode.add_argument("--review", type=Path, help="Rescore a JSON report after filling in faithful.")
    parser.add_argument("--answer-method", choices=["dense", "bm25", "hybrid"],
                        help="With --answers, generate only for this method.")
    parser.add_argument("--workers", type=int, choices=range(1, 5), default=1,
                        help="Number of questions to evaluate at the same time.")
    parser.add_argument("--compare", type=Path, help="Print score differences from a previous report.")
    parser.add_argument("--output", type=Path, default=ROOT / "storage/day_33_evaluation.json")
    args = parser.parse_args()

    saved_report = args.review or args.retry_unavailable
    if saved_report:
        rows = json.loads(saved_report.read_text())["questions"]
        if args.retry_unavailable:
            for row in rows:
                if row.get("generation_available") is False:
                    grade_answer(row, row["retrieved_chunks"])
    else:
        cases = json.loads((ROOT / "data/evaluation/day_33_questions.json").read_text())
        if args.offline:
            local_chunks = load_local_chunks()
        else:
            if not (DATABASE / "chroma.sqlite3").is_file():
                parser.exit(1, "Run Day 32 ingestion first, or use --offline for BM25 only.\n")
            collection = open_collection()
            if not collection.count():
                parser.exit(1, "The ChromaDB collection is empty. Run Day 32 ingestion.\n")

        def evaluate(case):
            rows = []
            question = case["question"]
            rankings = (
                {"bm25": get_bm25_chunks(question, local_chunks, 8)}
                if args.offline else search_rankings(collection, question)
            )
            for method, chunks in rankings.items():
                row = {"method": method, **case, **score_question(case, chunks)}
                row["retrieved_documents"] = [chunk["metadata"]["document_id"] for chunk in chunks]
                if args.answers and (not args.answer_method or method == args.answer_method):
                    grade_answer(row, chunks)
                rows.append(row)
            return rows

        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            rows = [row for result in pool.map(evaluate, cases) for row in result]
    report = {"summary": summarize(rows), "questions": rows}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(report["summary"], indent=2))
    if args.compare:
        baseline = json.loads(args.compare.read_text())["summary"]
        changes = {}
        for method, metrics in report["summary"].items():
            previous = baseline.get(method, {})
            changes[method] = {
                name: round(score - previous[name], 3)
                for name, score in metrics.items() if score is not None and previous.get(name) is not None
            }
        print("Changes versus baseline:", json.dumps(changes, indent=2))
    print(f"Report saved to {args.output}")


if __name__ == "__main__":
    main()
