from typing import Dict, List
import os
import re

from app.config import LEXICAL_WEIGHT, MODEL_NAME, MODEL_OFFLINE, VECTOR_WEIGHT

if MODEL_OFFLINE:
    os.environ.setdefault("HF_HUB_OFFLINE", "1")

import numpy as np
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
            mode = "локальном кеше" if local_files_only else "Hugging Face"
            raise RuntimeError(
                f"Не удалось загрузить модель {model_name} из {mode}. "
                "Запустите scripts/download_model.py или установите SEMANTIC_SEARCH_OFFLINE=0 "
                "для первого online-запуска."
            ) from exc

    def encode_text(self, text: str) -> List[float]:
        embedding = self.model.encode([text], convert_to_numpy=True)[0]
        return [round(float(value), 6) for value in embedding]

    def build_document_text(self, title: str, content: str) -> str:
        return f"{title.strip()}. {content.strip()}"

    def _build_preview(self, text: str, max_len: int = 220) -> str:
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

    def _build_semantic_chunks(self, document: Dict) -> List[str]:
        text = f"{document['title']}. {document['content']}"
        sentences = [chunk.strip() for chunk in re.split(r"(?<=[.!?])\s+", text) if chunk.strip()]
        chunks = []

        for sentence in sentences:
            words = sentence.split()
            if len(words) <= 14:
                chunks.append(sentence)
                continue

            for start in range(0, len(words), 8):
                chunk = " ".join(words[start:start + 12]).strip(" ,.;:")
                if len(chunk.split()) >= 3:
                    chunks.append(chunk)

        return list(dict.fromkeys(chunks))

    def _find_semantic_spans(
        self,
        query_embedding: np.ndarray,
        document: Dict,
        document_score: float,
        limit: int = 2,
    ) -> List[str]:
        if document_score < 0.28:
            return []

        chunks = self._build_semantic_chunks(document)
        if not chunks:
            return []

        chunk_embeddings = self.model.encode(chunks, convert_to_numpy=True)
        similarities = cosine_similarity(query_embedding, chunk_embeddings)[0]
        ranked_indices = np.argsort(similarities)[::-1]
        min_score = max(0.32, document_score + 0.03)

        spans = []
        for idx in ranked_indices:
            if similarities[idx] < min_score:
                break
            spans.append(chunks[idx])
            if len(spans) >= limit:
                break

        return spans

    def search(self, query: str, documents: List[Dict], top_k: int = 3) -> List[Dict]:
        if not documents:
            return []

        query_embedding = self.model.encode([query], convert_to_numpy=True)
        doc_embeddings = np.array(
            [
                doc["embedding"]
                if doc.get("embedding")
                else self.encode_text(self.build_document_text(doc["title"], doc["content"]))
                for doc in documents
            ],
            dtype=np.float32,
        )

        vector_scores = cosine_similarity(query_embedding, doc_embeddings)[0]
        lexical_scores = np.array(
            [self._lexical_score(query, document) for document in documents],
            dtype=np.float32,
        )
        final_scores = (VECTOR_WEIGHT * vector_scores) + (LEXICAL_WEIGHT * lexical_scores)
        ranked_indices = np.argsort(final_scores)[::-1][:top_k]

        results = []
        for idx in ranked_indices:
            doc = documents[idx]
            vector_score = float(vector_scores[idx])
            lexical_score = float(lexical_scores[idx])
            final_score = float(final_scores[idx])
            results.append(
                {
                    "id": doc["id"],
                    "title": doc["title"],
                    "content_preview": self._build_preview(doc["content"]),
                    "content": doc["content"],
                    "score": round(final_score, 4),
                    "vector_score": round(vector_score, 4),
                    "lexical_score": round(lexical_score, 4),
                    "matched_terms": self._find_matched_terms(query, doc),
                    "semantic_spans": self._find_semantic_spans(query_embedding, doc, vector_score),
                }
            )

        return results
