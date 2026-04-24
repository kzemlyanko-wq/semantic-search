from pydantic import BaseModel, Field
from typing import List


class DocumentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=10)


class DocumentUpdate(BaseModel):
    title: str = Field(..., min_length=3, max_length=200)
    content: str = Field(..., min_length=10)


class DocumentResponse(BaseModel):
    id: int
    title: str
    content: str
    embedding_dimensions: int = 0
    source: str = "manual"
    source_filename: str | None = None
    created_at: str | None = None
    updated_at: str | None = None


class SearchResponseItem(BaseModel):
    id: int
    title: str
    content_preview: str
    content: str
    score: float
    vector_score: float
    chunk_score: float
    lexical_score: float
    chunk_count: int = 0
    best_chunk: str | None = None
    matched_terms: List[str] = Field(default_factory=list)
    semantic_spans: List[str] = Field(default_factory=list)


class SearchResponse(BaseModel):
    query: str
    results: List[SearchResponseItem]


class MessageResponse(BaseModel):
    message: str


class ImportResponse(BaseModel):
    imported: int
    skipped: int
    documents: List[DocumentResponse]


class ReindexResponse(BaseModel):
    reindexed: int


class SearchMetricValue(BaseModel):
    k: int
    value: float


class SearchBenchmarkCase(BaseModel):
    query: str
    expected_titles: List[str] = Field(default_factory=list)
    top_result_title: str | None = None
    reciprocal_rank: float = 0.0
    found_in_top_k: bool = False


class SearchMetricsResponse(BaseModel):
    benchmark_queries: int
    indexed_documents: int
    precision_at_k: List[SearchMetricValue]
    recall_at_k: List[SearchMetricValue]
    hit_rate_at_k: List[SearchMetricValue]
    mrr: float
    cases: List[SearchBenchmarkCase] = Field(default_factory=list)
