import json
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from app.config import get_evaluation_queries_path
from app.main import ensure_document_embeddings, seed_documents_if_empty
from app.search_engine import SemanticSearchEngine
from app.storage import ensure_storage, load_documents


def main() -> None:
    ensure_storage()
    seed_documents_if_empty()
    ensure_document_embeddings(force=False)

    engine = SemanticSearchEngine()
    documents = load_documents(include_chunks=True)

    with get_evaluation_queries_path().open("r", encoding="utf-8") as file:
        benchmark_cases = json.load(file)

    metrics = engine.evaluate(documents=documents, benchmark_cases=benchmark_cases)
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
