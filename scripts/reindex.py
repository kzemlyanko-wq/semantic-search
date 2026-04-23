from app.main import ensure_document_embeddings, seed_documents_if_empty
from app.storage import ensure_storage


def main() -> None:
    ensure_storage()
    seed_documents_if_empty()
    reindexed = ensure_document_embeddings(force=True)
    print(f"Reindexed documents: {reindexed}")


if __name__ == "__main__":
    main()
