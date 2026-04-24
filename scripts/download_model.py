import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from sentence_transformers import SentenceTransformer

from app.config import MODEL_NAME


def main() -> None:
    SentenceTransformer(MODEL_NAME)
    print(f"Model cached: {MODEL_NAME}")


if __name__ == "__main__":
    main()
