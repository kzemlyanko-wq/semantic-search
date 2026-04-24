from pathlib import Path
import os


BASE_DIR = Path(__file__).resolve().parents[1]
STATIC_DIR = BASE_DIR / "static"


def get_data_dir() -> Path:
    return Path(os.getenv("SEMANTIC_SEARCH_DATA_DIR", BASE_DIR / "data"))


def get_database_path() -> Path:
    return Path(os.getenv("SEMANTIC_SEARCH_DB", get_data_dir() / "documents.sqlite3"))


def get_sample_documents_path() -> Path:
    return Path(os.getenv("SEMANTIC_SEARCH_SAMPLE_DATA", get_data_dir() / "sample_documents.json"))


def get_legacy_documents_path() -> Path:
    return Path(os.getenv("SEMANTIC_SEARCH_LEGACY_JSON", get_data_dir() / "documents.json"))


def get_evaluation_queries_path() -> Path:
    return Path(os.getenv("SEMANTIC_SEARCH_EVAL_DATA", get_data_dir() / "evaluation_queries.json"))


MODEL_NAME = os.getenv(
    "SEMANTIC_SEARCH_MODEL",
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
)
MODEL_OFFLINE = os.getenv("SEMANTIC_SEARCH_OFFLINE", "1").strip().lower() not in {"0", "false", "no"}

VECTOR_WEIGHT = float(os.getenv("SEMANTIC_SEARCH_VECTOR_WEIGHT", "0.72"))
LEXICAL_WEIGHT = float(os.getenv("SEMANTIC_SEARCH_LEXICAL_WEIGHT", "0.28"))
CHUNK_VECTOR_WEIGHT = float(os.getenv("SEMANTIC_SEARCH_CHUNK_VECTOR_WEIGHT", "0.62"))
DOCUMENT_VECTOR_WEIGHT = float(os.getenv("SEMANTIC_SEARCH_DOCUMENT_VECTOR_WEIGHT", "0.38"))
CHUNK_SIZE_WORDS = int(os.getenv("SEMANTIC_SEARCH_CHUNK_SIZE_WORDS", "56"))
CHUNK_OVERLAP_WORDS = int(os.getenv("SEMANTIC_SEARCH_CHUNK_OVERLAP_WORDS", "14"))
