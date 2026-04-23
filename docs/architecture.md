# Архитектура

Проект реализует небольшую систему семантического поиска по корпоративной базе знаний.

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
SQLite documents + сохраненные embeddings
        |
        v
cosine similarity + lexical score
        |
        v
hybrid score и сортировка top-k
        |
        v
JSON-ответ API и карточки результатов в UI
```

## Основные модули

- `app/main.py` - FastAPI-приложение, endpoints, импорт документов, переиндексация.
- `app/document_parser.py` - извлечение текста из JSON, TXT, MD, CSV, PDF и DOCX.
- `app/storage.py` - SQLite-хранилище документов и embeddings.
- `app/search_engine.py` - векторизация, cosine similarity, гибридное ранжирование и объясняющие фрагменты.
- `app/schemas.py` - Pydantic-схемы запросов и ответов.
- `static/` - браузерный интерфейс.
- `tests/` - API-тесты и проверки качества поиска.

## Почему hybrid ranking

Чистый embedding-поиск хорошо понимает смысл, но иногда ошибается на коротких бытовых запросах. Поэтому итоговый рейтинг считается как смесь:

```text
final_score = vector_weight * cosine_similarity + lexical_weight * lexical_score
```

По умолчанию веса такие:

```text
SEMANTIC_SEARCH_VECTOR_WEIGHT=0.72
SEMANTIC_SEARCH_LEXICAL_WEIGHT=0.28
```

Лексический сигнал учитывает совпадения слов, простые основы слов и небольшой доменный словарь синонимов для демонстрационных сценариев: отпуск, питание, VPN, справки, пропуска, пожарная безопасность.

## Хранилище

Рабочие данные лежат в SQLite:

```text
data/documents.sqlite3
```

Файл не коммитится в репозиторий. При первом запуске база создается автоматически и заполняется из:

```text
data/sample_documents.json
```

После добавления или изменения документа embedding сразу пересчитывается и сохраняется рядом с текстом.
