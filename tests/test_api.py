import os
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
os.environ["SEMANTIC_SEARCH_DB"] = str(Path(tempfile.gettempdir()) / "semantic_search_mvp_tests.sqlite3")

db_path = Path(os.environ["SEMANTIC_SEARCH_DB"])
if db_path.exists():
    db_path.unlink()

from fastapi.testclient import TestClient

from app.main import app


ROOT_DIR = Path(__file__).resolve().parents[1]


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"message": "API is running"}


def test_documents_are_seeded():
    with TestClient(app) as client:
        response = client.get("/documents")

    assert response.status_code == 200
    assert len(response.json()) >= 20


def test_documents_can_be_sorted_by_title_and_upload_time():
    with TestClient(app) as client:
        by_title = client.get("/documents", params={"sort_by": "title", "sort_order": "asc"})
        by_created_desc = client.get("/documents", params={"sort_by": "created_at", "sort_order": "desc"})
        invalid = client.get("/documents", params={"sort_by": "unknown"})

    assert by_title.status_code == 200
    titles = [document["title"].lower() for document in by_title.json()]
    assert titles == sorted(titles)

    assert by_created_desc.status_code == 200
    created_dates = [document["created_at"] for document in by_created_desc.json()]
    assert created_dates == sorted(created_dates, reverse=True)

    assert invalid.status_code == 400


def test_search_validates_query_and_top_k():
    with TestClient(app) as client:
        empty_response = client.get("/search", params={"query": "   "})
        bad_top_k_response = client.get("/search", params={"query": "отпуск", "top_k": 11})

    assert empty_response.status_code == 400
    assert bad_top_k_response.status_code == 400


def test_add_update_delete_document_flow():
    with TestClient(app) as client:
        create_response = client.post(
            "/add-document",
            json={
                "title": "Как получить доступ к тестовой системе",
                "content": "Для доступа к тестовой системе сотрудник подает заявку в ИТ-поддержку.",
            },
        )
        assert create_response.status_code == 200
        created = create_response.json()
        assert created["source"] == "manual"
        assert created["source_filename"] is None

        update_response = client.put(
            f"/documents/{created['id']}",
            json={
                "title": "Как обновить доступ к тестовой системе",
                "content": "Для обновления доступа сотрудник создает заявку и указывает нужную роль.",
            },
        )
        assert update_response.status_code == 200
        assert update_response.json()["title"] == "Как обновить доступ к тестовой системе"

        delete_response = client.delete(f"/documents/{created['id']}")
        assert delete_response.status_code == 200

        missing_response = client.get(f"/documents/{created['id']}")
        assert missing_response.status_code == 404


def test_import_txt_file():
    with TestClient(app) as client:
        response = client.post(
            "/documents/import",
            files={
                "file": (
                    "test_instruction.txt",
                    "Порядок временного доступа\n\nИнструкция описывает порядок получения временного доступа к тестовому стенду.",
                    "text/plain",
                )
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["imported"] == 1
    assert data["documents"][0]["title"] == "Порядок временного доступа"
    assert data["documents"][0]["source"] == "import"
    assert data["documents"][0]["source_filename"] == "test_instruction.txt"
    assert data["documents"][0]["embedding_dimensions"] == 384


def test_supported_import_formats_endpoint():
    with TestClient(app) as client:
        response = client.get("/documents/import/formats")

    assert response.status_code == 200
    assert set(response.json()["formats"]) >= {".json", ".txt", ".md", ".csv", ".pdf", ".docx"}


def test_search_metrics_endpoint():
    with TestClient(app) as client:
        response = client.get("/search/metrics")

    assert response.status_code == 200
    data = response.json()
    assert data["benchmark_queries"] >= 10
    assert data["indexed_documents"] >= 20
    assert any(metric["k"] == 3 and metric["value"] >= 0.8 for metric in data["hit_rate_at_k"])
    assert data["mrr"] > 0.8


def test_import_demo_csv_pdf_and_docx_files():
    files_to_check = [
        ("офисные_инструкции.csv", "text/csv"),
        ("пожарная_безопасность.pdf", "application/pdf"),
        (
            "ремонт_принтера.docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ),
    ]

    with TestClient(app) as client:
        for filename, content_type in files_to_check:
            path = ROOT_DIR / "demo_uploads" / filename
            with path.open("rb") as file:
                response = client.post(
                    "/documents/import",
                    files={"file": (filename, file, content_type)},
                )

            assert response.status_code == 200, filename
            data = response.json()
            assert data["imported"] >= 1, filename
            assert data["documents"][0]["source"] == "import"
            assert data["documents"][0]["source_filename"] == filename
            assert not data["documents"][0]["title"].endswith((".csv", ".pdf", ".docx"))
            assert data["documents"][0]["embedding_dimensions"] == 384
