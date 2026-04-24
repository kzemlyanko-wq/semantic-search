from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.config import (
    STATIC_DIR,
    get_evaluation_queries_path,
    get_legacy_documents_path,
    get_sample_documents_path,
)
from app.document_parser import SUPPORTED_IMPORT_FORMATS, parse_uploaded_documents
from app.schemas import (
    DocumentCreate,
    DocumentResponse,
    DocumentUpdate,
    ImportResponse,
    MessageResponse,
    SearchMetricsResponse,
    ReindexResponse,
    SearchResponse,
)
from app.search_engine import SemanticSearchEngine
from app.storage import (
    add_document,
    count_documents,
    delete_document,
    ensure_storage,
    get_document,
    load_documents,
    replace_document_chunks,
    save_documents,
    update_document,
    update_document_embedding,
)


search_engine = SemanticSearchEngine()


def _to_document_response(document: dict) -> dict:
    return {
        "id": document["id"],
        "title": document["title"],
        "content": document["content"],
        "embedding_dimensions": len(document.get("embedding", [])),
        "source": document.get("source", "manual"),
        "source_filename": document.get("source_filename"),
        "created_at": document.get("created_at"),
        "updated_at": document.get("updated_at"),
    }


def _load_seed_documents() -> list[dict]:
    for path in (get_legacy_documents_path(), get_sample_documents_path()):
        if path.exists():
            with path.open("r", encoding="utf-8") as file:
                import json

                documents = json.load(file)
            if isinstance(documents, list):
                return documents
    return []


def _load_evaluation_queries() -> list[dict]:
    path = get_evaluation_queries_path()
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as file:
        import json

        payload = json.load(file)
    return payload if isinstance(payload, list) else []


def seed_documents_if_empty() -> None:
    if count_documents() > 0:
        return
    documents = _load_seed_documents()
    if documents:
        save_documents(documents)


def ensure_document_embeddings(force: bool = False) -> int:
    documents = load_documents(include_chunks=True)
    reindexed = 0

    for document in documents:
        if force or not document.get("embedding") or not document.get("chunks"):
            index_payload = search_engine.index_document(document["title"], document["content"])
            update_document_embedding(document["id"], index_payload["document_embedding"])
            replace_document_chunks(document["id"], index_payload["chunks"])
            reindexed += 1

    return reindexed


def _create_document_with_embedding(
    title: str,
    content: str,
    source: str = "manual",
    source_filename: str | None = None,
) -> dict:
    index_payload = search_engine.index_document(title, content)
    document = add_document(
        title,
        content,
        index_payload["document_embedding"],
        source=source,
        source_filename=source_filename,
    )
    replace_document_chunks(document["id"], index_payload["chunks"])
    return document


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_storage()
    seed_documents_if_empty()
    ensure_document_embeddings()
    yield


app = FastAPI(
    title="Semantic Knowledge Retrieval System",
    description="Локальная система интеллектуального поиска по корпоративной базе знаний",
    version="2.0.0",
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def root():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/health", response_model=MessageResponse)
def health_check():
    return {"message": "API is running"}


@app.get("/documents", response_model=list[DocumentResponse])
def get_documents(sort_by: str = "id", sort_order: str = "asc"):
    if sort_by not in {"id", "title", "created_at", "updated_at"}:
        raise HTTPException(status_code=400, detail="sort_by must be one of: id, title, created_at, updated_at")
    if sort_order not in {"asc", "desc"}:
        raise HTTPException(status_code=400, detail="sort_order must be asc or desc")
    documents = load_documents(sort_by=sort_by, sort_order=sort_order)
    return [_to_document_response(document) for document in documents]


@app.get("/documents/{document_id}", response_model=DocumentResponse)
def get_document_by_id(document_id: int):
    document = get_document(document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return _to_document_response(document)


@app.post("/add-document", response_model=DocumentResponse)
def create_document(payload: DocumentCreate):
    document = _create_document_with_embedding(payload.title.strip(), payload.content.strip())
    return _to_document_response(document)


@app.put("/documents/{document_id}", response_model=DocumentResponse)
def edit_document(document_id: int, payload: DocumentUpdate):
    title = payload.title.strip()
    content = payload.content.strip()
    index_payload = search_engine.index_document(title, content)
    document = update_document(document_id, title, content, index_payload["document_embedding"])
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    replace_document_chunks(document_id, index_payload["chunks"])
    return _to_document_response(document)


@app.delete("/documents/{document_id}", response_model=MessageResponse)
def remove_document(document_id: int):
    if not delete_document(document_id):
        raise HTTPException(status_code=404, detail="Document not found")
    return {"message": "Document deleted"}


@app.post("/documents/import", response_model=ImportResponse)
async def import_documents(file: UploadFile = File(...)):
    raw = await file.read()
    filename = file.filename or "document.txt"

    try:
        items = parse_uploaded_documents(filename, raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    imported = []
    skipped = 0
    for item in items:
        title = item["title"].strip()
        content = item["content"].strip()
        if len(title) < 3 or len(content) < 10:
            skipped += 1
            continue
        imported.append(
            _create_document_with_embedding(
                title,
                content,
                source=item.get("source", "import"),
                source_filename=item.get("source_filename", filename),
            )
        )

    return {
        "imported": len(imported),
        "skipped": skipped,
        "documents": [_to_document_response(document) for document in imported],
    }


@app.get("/documents/import/formats")
def get_supported_import_formats():
    return {"formats": sorted(SUPPORTED_IMPORT_FORMATS)}


@app.post("/reindex", response_model=ReindexResponse)
def reindex_documents():
    return {"reindexed": ensure_document_embeddings(force=True)}


@app.get("/search/metrics", response_model=SearchMetricsResponse)
def search_metrics():
    documents = load_documents(include_chunks=True)
    benchmark_cases = _load_evaluation_queries()
    return search_engine.evaluate(documents=documents, benchmark_cases=benchmark_cases)


@app.get("/search", response_model=SearchResponse)
def search(query: str, top_k: int = 3):
    query = query.strip()

    if not query:
        raise HTTPException(status_code=400, detail="Query must not be empty")

    if top_k < 1 or top_k > 10:
        raise HTTPException(status_code=400, detail="top_k must be between 1 and 10")

    documents = load_documents(include_chunks=True)
    results = search_engine.search(query=query, documents=documents, top_k=top_k)

    return {
        "query": query,
        "results": results,
    }
