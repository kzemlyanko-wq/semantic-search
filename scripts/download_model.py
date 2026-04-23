from sentence_transformers import SentenceTransformer

from app.config import MODEL_NAME


def main() -> None:
    SentenceTransformer(MODEL_NAME)
    print(f"Model cached: {MODEL_NAME}")


if __name__ == "__main__":
    main()
