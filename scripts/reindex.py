import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from app.main import ensure_document_embeddings, seed_documents_if_empty
from app.storage import ensure_storage


def main() -> None:
    ensure_storage()
    seed_documents_if_empty()
    reindexed = ensure_document_embeddings(force=True)
    print(f"Reindexed documents: {reindexed}")


if __name__ == "__main__":
    main()
