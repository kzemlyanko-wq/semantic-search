# Архитектура

Проект реализует локальную систему семантического поиска по корпоративной базе знаний с индексированием документов на двух уровнях: целый документ и смысловые чанки.

## Поток данных

```text
Пользовательский запрос
        |
        v
FastAPI endpoint /search
        |
        v
SentenceTransformer -> embedding запроса
        |
        v
SQLite documents + document_chunks + сохраненные embeddings
        |
        v
document score + best chunk score + lexical score
        |
        v
hybrid ranking и объяснимые фрагменты
        |
        v
JSON API и UI-карточки результатов
```

## Основные модули

- `app/main.py` — lifecycle приложения, API endpoints, импорт, переиндексация, benchmark-метрики.
- `app/storage.py` — хранение документов и чанков в SQLite.
- `app/search_engine.py` — векторизация, chunking, ranking, benchmark evaluation.
- `app/document_parser.py` — извлечение текста из JSON, TXT, MD, CSV, PDF и DOCX.
- `app/schemas.py` — Pydantic-схемы API.
- `static/` — браузерный интерфейс для поиска и управления локальной базой знаний.
- `tests/` — API-тесты и проверки качества поиска.

## Модель индекса

При сохранении документа формируются два уровня представления:

1. `document embedding`
   общий embedding по заголовку и тексту документа.

2. `chunk embeddings`
   документ разбивается на смысловые чанки фиксированного размера с overlap, и для каждого чанка сохраняется отдельный embedding.

Такой подход дает два преимущества:

- поиск лучше находит нужный документ по локальному фрагменту, а не только по всему тексту;
- в интерфейсе можно показать пользователю опорный семантический фрагмент, который повлиял на ранжирование.

## Формула ранжирования

Ранжирование строится в два этапа.

Сначала объединяется semantic score:

```text
semantic_score =
    chunk_vector_weight * best_chunk_cosine +
    document_vector_weight * document_cosine
```

Затем считается финальный рейтинг:

```text
final_score =
    vector_weight * semantic_score +
    lexical_weight * lexical_score
```

По умолчанию используются такие веса:

```text
SEMANTIC_SEARCH_VECTOR_WEIGHT=0.72
SEMANTIC_SEARCH_LEXICAL_WEIGHT=0.28
SEMANTIC_SEARCH_CHUNK_VECTOR_WEIGHT=0.62
SEMANTIC_SEARCH_DOCUMENT_VECTOR_WEIGHT=0.38
```

## Лексический сигнал

Дополнительный lexical score нужен, чтобы стабилизировать короткие бытовые запросы. Он учитывает:

- прямые совпадения слов в заголовке и тексте;
- простое стеммирование русских слов;
- небольшой доменный словарь синонимов для типовых сценариев: отпуск, питание, VPN, пароль, пропуск, справка, пожар, письмо.

## Хранилище

В SQLite создаются две основные таблицы:

- `documents` — текст документа, метаданные и embedding документа;
- `document_chunks` — текст каждого чанка, порядковый номер и embedding чанка.

Переиндексация через `/reindex` заново пересчитывает оба уровня индекса.

## Оценка качества

Качество поиска измеряется на контрольном benchmark-наборе из `data/evaluation_queries.json`.

Считаются:

- `precision@k`
- `recall@k`
- `hit rate@k`
- `MRR`

Метрики доступны:

- в API: `GET /search/metrics`
- в интерфейсе
- в CLI-скрипте: `python scripts/evaluate_search.py`
