import os
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ["SEMANTIC_SEARCH_DB"] = str(Path(tempfile.gettempdir()) / "semantic_search_mvp_quality.sqlite3")

db_path = Path(os.environ["SEMANTIC_SEARCH_DB"])
if db_path.exists():
    db_path.unlink()

from fastapi.testclient import TestClient

from app.main import app


QUALITY_CASES = [
    ("где поесть", ["столовая", "пообедать", "питание", "перекус"]),
    ("хочу в отпуск", ["отпуск"]),
    ("сломался принтер", ["принтер"]),
    ("забыл пароль", ["пароль"]),
    ("нужен пропуск для гостя", ["пропуск", "гост"]),
    ("как подключиться из дома", ["удаленной работы", "vpn"]),
    ("подозрительное письмо", ["инцидент", "безопасности", "почты"]),
    ("нужна справка с работы", ["справк", "места работы"]),
    ("как оформить командировку", ["командиров", "поездк"]),
    ("что делать при пожаре", ["пожар"]),
]


def test_demo_queries_find_relevant_documents_in_top_3():
    with TestClient(app) as client:
        for query, expected_fragments in QUALITY_CASES:
            response = client.get("/search", params={"query": query, "top_k": 3})
            assert response.status_code == 200
            results = response.json()["results"]
            assert len(results) == 3

            haystack = " ".join(
                f"{item['title']} {item['content']}".lower() for item in results
            )
            assert any(fragment in haystack for fragment in expected_fragments), query


def test_search_response_exposes_hybrid_scores():
    with TestClient(app) as client:
        response = client.get("/search", params={"query": "нужна справка с работы", "top_k": 1})

    result = response.json()["results"][0]
    assert result["title"] == "Как получить справку с места работы"
    assert result["vector_score"] > 0
    assert result["chunk_score"] > 0
    assert result["lexical_score"] > 0
    assert result["chunk_count"] >= 1
    assert result["best_chunk"]
    assert result["score"] >= result["vector_score"] * 0.7
