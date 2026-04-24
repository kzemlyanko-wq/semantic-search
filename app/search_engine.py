import os
import re
from typing import Dict, List

import numpy as np

from app.config import (
    CHUNK_OVERLAP_WORDS,
    CHUNK_SIZE_WORDS,
    CHUNK_VECTOR_WEIGHT,
    DOCUMENT_VECTOR_WEIGHT,
    LEXICAL_WEIGHT,
    MODEL_NAME,
    MODEL_OFFLINE,
    VECTOR_WEIGHT,
)


if MODEL_OFFLINE:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
    os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

from sentence_transformers import SentenceTransformer
from sklearn.metrics.pairwise import cosine_similarity


DOMAIN_SYNONYMS = {
    "поесть": ["столов", "обед", "питан", "перекус", "еда"],
    "есть": ["столов", "обед", "питан", "перекус", "еда"],
    "покушать": ["столов", "обед", "питан", "перекус", "еда"],
    "отдохнуть": ["отпуск", "заявлен", "дней"],
    "дом": ["удален", "vpn", "внутренн", "подключ"],
    "дома": ["удален", "vpn", "внутренн", "подключ"],
    "подключиться": ["vpn", "удален", "внутренн", "систем"],
    "подключение": ["vpn", "удален", "внутренн", "систем"],
    "справка": ["справк", "hr", "места работы", "документ"],
    "справку": ["справк", "hr", "места работы", "документ"],
    "бумага": ["справк", "документ", "hr"],
    "принтер": ["печать", "техподдерж", "заявк"],
    "пароль": ["доступ", "учетн", "аккаунт"],
    "пропуск": ["гост", "посетител"],
    "пожар": ["эвакуац", "безопасн"],
    "письмо": ["почт", "фишинг", "инцидент", "безопасн"],
}

STOP_TERMS = {
    "как",
    "что",
    "где",
    "если",
    "для",
    "при",
    "это",
    "или",
    "мне",
    "моя",
    "мой",
    "нужен",
    "нужна",
    "нужно",
    "хочу",
    "работы",
}


class SemanticSearchEngine:
    def __init__(self, model_name: str = MODEL_NAME, local_files_only: bool = MODEL_OFFLINE):
        self.model_name = model_name
        try:
            self.model = SentenceTransformer(model_name, local_files_only=local_files_only)
        except Exception as exc:
            mode = "локального кеша" if local_files_only else "Hugging Face"
            raise RuntimeError(
                f"Не удалось загрузить модель {model_name} из {mode}. "
                "Запустите scripts/download_model.py или установите SEMANTIC_SEARCH_OFFLINE=0 "
                "для первого online-запуска."
            ) from exc

    def encode_text(self, text: str) -> List[float]:
        return self.encode_texts([text])[0]

    def encode_texts(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        embeddings = self.model.encode(texts, convert_to_numpy=True)
        return [[round(float(value), 6) for value in embedding] for embedding in embeddings]

    def build_document_text(self, title: str, content: str) -> str:
        return f"{title.strip()}. {content.strip()}"

    def split_into_chunks(self, title: str, content: str) -> List[str]:
        text = self.build_document_text(title, content)
        normalized_text = re.sub(r"\s+", " ", text).strip()
        if not normalized_text:
            return []

        sentences = [chunk.strip() for chunk in re.split(r"(?<=[.!?])\s+", normalized_text) if chunk.strip()]
        if not sentences:
            sentences = [normalized_text]

        chunks: List[str] = []
        current_words: List[str] = []

        for sentence in sentences:
            sentence_words = sentence.split()
            if len(sentence_words) >= CHUNK_SIZE_WORDS:
                if current_words:
                    chunks.append(" ".join(current_words))
                    current_words = []
                for start in range(0, len(sentence_words), max(CHUNK_SIZE_WORDS - CHUNK_OVERLAP_WORDS, 1)):
                    piece = sentence_words[start:start + CHUNK_SIZE_WORDS]
                    if len(piece) >= 8:
                        chunks.append(" ".join(piece))
                continue

            projected_size = len(current_words) + len(sentence_words)
            if current_words and projected_size > CHUNK_SIZE_WORDS:
                chunks.append(" ".join(current_words))
                overlap = current_words[-CHUNK_OVERLAP_WORDS:] if CHUNK_OVERLAP_WORDS > 0 else []
                current_words = overlap + sentence_words
            else:
                current_words.extend(sentence_words)

        if current_words:
            chunks.append(" ".join(current_words))

        return list(dict.fromkeys(chunk.strip() for chunk in chunks if len(chunk.split()) >= 6))

    def index_document(self, title: str, content: str) -> Dict:
        document_text = self.build_document_text(title, content)
        document_embedding = self.encode_text(document_text)
        chunk_texts = self.split_into_chunks(title, content)
        chunk_embeddings = self.encode_texts(chunk_texts)
        chunks = [
            {"chunk_index": index, "content": chunk_text, "embedding": chunk_embedding}
            for index, (chunk_text, chunk_embedding) in enumerate(zip(chunk_texts, chunk_embeddings))
        ]
        return {
            "document_embedding": document_embedding,
            "chunks": chunks,
        }

    def _build_preview(self, text: str, max_len: int = 120) -> str:
        text = " ".join(text.split())
        if len(text) <= max_len:
            return text
        return text[:max_len].rstrip() + "..."

    def _stem_term(self, term: str) -> str:
        if len(term) <= 5:
            return term
        return re.sub(
            r"(ться|ами|ями|ого|ему|ыми|ими|ая|яя|ое|ее|ые|ие|ов|ев|ам|ям|ах|ях|ом|ем|ой|ей|ою|ею|ый|ий|ую|юю|а|я|ы|и|о|е|у|ю)$",
            "",
            term,
        )

    def _extract_query_terms(self, query: str, expand: bool = True) -> List[str]:
        terms = []
        for term in re.findall(r"[A-Za-zА-Яа-яЁё0-9]{3,}", query.lower()):
            if term not in STOP_TERMS:
                terms.append(term)
            stem = self._stem_term(term)
            if stem and stem not in STOP_TERMS:
                terms.append(stem)
            if expand:
                for synonym in DOMAIN_SYNONYMS.get(term, []):
                    terms.append(synonym)
                for synonym in DOMAIN_SYNONYMS.get(stem, []):
                    terms.append(synonym)
        return list(dict.fromkeys(term for term in terms if len(term.strip()) >= 3))

    def _find_matched_terms(self, query: str, document: Dict) -> List[str]:
        text = f"{document['title']} {document['content']}".lower()
        return [term for term in self._extract_query_terms(query) if term in text]

    def _lexical_score(self, query: str, document: Dict) -> float:
        terms = self._extract_query_terms(query)
        if not terms:
            return 0.0

        title = document["title"].lower()
        content = document["content"].lower()
        full_text = f"{title} {content}"
        score = 0.0

        for term in terms:
            if " " in term:
                if term in full_text:
                    score += 1.4
                continue
            if term in title:
                score += 1.0
            if term in content:
                score += 0.55

        return min(score / max(len(terms) * 0.9, 1.0), 1.0)

    def _build_semantic_spans(self, query_embedding: np.ndarray, document: Dict, semantic_score: float) -> List[str]:
        chunks = document.get("chunks") or []
        if semantic_score < 0.24 or not chunks:
            return []

        chunk_embeddings = np.array([chunk["embedding"] for chunk in chunks], dtype=np.float32)
        similarities = cosine_similarity(query_embedding, chunk_embeddings)[0]
        ranked_indices = np.argsort(similarities)[::-1]

        spans: List[str] = []
        for idx in ranked_indices[:2]:
            span = chunks[idx]["content"].strip()
            if similarities[idx] >= max(semantic_score - 0.04, 0.26):
                spans.append(span)

        return spans

    def search(self, query: str, documents: List[Dict], top_k: int = 3) -> List[Dict]:
        if not documents:
            return []

        query_embedding = self.model.encode([query], convert_to_numpy=True)
        results = []

        for document in documents:
            document_embedding = np.array(
                [document["embedding"]] if document.get("embedding") else [self.encode_text(self.build_document_text(document["title"], document["content"]))],
                dtype=np.float32,
            )
            document_vector_score = float(cosine_similarity(query_embedding, document_embedding)[0][0])

            chunks = document.get("chunks") or []
            if chunks:
                chunk_embeddings = np.array([chunk["embedding"] for chunk in chunks], dtype=np.float32)
                chunk_scores = cosine_similarity(query_embedding, chunk_embeddings)[0]
                best_chunk_index = int(np.argmax(chunk_scores))
                chunk_score = float(chunk_scores[best_chunk_index])
                best_chunk = chunks[best_chunk_index]["content"]
            else:
                chunk_score = document_vector_score
                best_chunk = None

            vector_score = (CHUNK_VECTOR_WEIGHT * chunk_score) + (DOCUMENT_VECTOR_WEIGHT * document_vector_score)
            lexical_score = float(self._lexical_score(query, document))
            final_score = (VECTOR_WEIGHT * vector_score) + (LEXICAL_WEIGHT * lexical_score)
            semantic_spans = self._build_semantic_spans(query_embedding, document, vector_score)
            preview_source = best_chunk or document["content"]

            results.append(
                {
                    "id": document["id"],
                    "title": document["title"],
                    "content_preview": self._build_preview(preview_source),
                    "content": document["content"],
                    "score": round(float(final_score), 4),
                    "vector_score": round(float(vector_score), 4),
                    "chunk_score": round(float(chunk_score), 4),
                    "lexical_score": round(float(lexical_score), 4),
                    "chunk_count": len(chunks),
                    "best_chunk": best_chunk,
                    "matched_terms": self._find_matched_terms(query, document),
                    "semantic_spans": semantic_spans,
                }
            )

        return sorted(results, key=lambda item: item["score"], reverse=True)[:top_k]

    def evaluate(self, documents: List[Dict], benchmark_cases: List[Dict], ks: tuple[int, ...] = (1, 3, 5)) -> Dict:
        if not benchmark_cases:
            empty_metrics = [{"k": value, "value": 0.0} for value in ks]
            return {
                "benchmark_queries": 0,
                "indexed_documents": len(documents),
                "precision_at_k": empty_metrics,
                "recall_at_k": empty_metrics,
                "hit_rate_at_k": empty_metrics,
                "mrr": 0.0,
                "cases": [],
            }

        precision_totals = {k: 0.0 for k in ks}
        recall_totals = {k: 0.0 for k in ks}
        hit_rate_totals = {k: 0.0 for k in ks}
        reciprocal_ranks: List[float] = []
        case_summaries = []

        for case in benchmark_cases:
            expected_titles = case.get("expected_titles", [])
            relevant_titles = {title.lower() for title in expected_titles}
            max_k = max(ks)
            ranked = self.search(case["query"], documents, top_k=max_k)
            ranked_titles = [item["title"].lower() for item in ranked]

            reciprocal_rank = 0.0
            for index, title in enumerate(ranked_titles, start=1):
                if title in relevant_titles:
                    reciprocal_rank = 1 / index
                    break
            reciprocal_ranks.append(reciprocal_rank)

            for k in ks:
                top_titles = ranked_titles[:k]
                unique_hits = len(set(top_titles) & relevant_titles)
                precision_totals[k] += unique_hits / k
                recall_totals[k] += unique_hits / max(len(relevant_titles), 1)
                hit_rate_totals[k] += 1.0 if unique_hits > 0 else 0.0

            case_summaries.append(
                {
                    "query": case["query"],
                    "expected_titles": expected_titles,
                    "top_result_title": ranked[0]["title"] if ranked else None,
                    "reciprocal_rank": round(reciprocal_rank, 4),
                    "found_in_top_k": reciprocal_rank > 0,
                }
            )

        total_cases = len(benchmark_cases)
        return {
            "benchmark_queries": total_cases,
            "indexed_documents": len(documents),
            "precision_at_k": [
                {"k": k, "value": round(precision_totals[k] / total_cases, 4)}
                for k in ks
            ],
            "recall_at_k": [
                {"k": k, "value": round(recall_totals[k] / total_cases, 4)}
                for k in ks
            ],
            "hit_rate_at_k": [
                {"k": k, "value": round(hit_rate_totals[k] / total_cases, 4)}
                for k in ks
            ],
            "mrr": round(sum(reciprocal_ranks) / total_cases, 4),
            "cases": case_summaries,
        }
