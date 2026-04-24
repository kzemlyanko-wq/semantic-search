# Система семантического поиска по базе знаний

ML/Backend-проект для поиска корпоративных инструкций по смыслу, а не только по точному совпадению слов.

Пользователь формулирует запрос в свободной форме, например `где поесть`, `хочу в отпуск`, `сломался принтер` или `как подключиться из дома`, а система возвращает наиболее релевантные документы из локальной базы знаний.

Репозиторий поддерживается в demo-ready состоянии: стартовый корпус, benchmark-запросы, evaluation script, Docker-конфигурация и автотесты уже входят в репозиторий, поэтому проект можно запускать сразу после клонирования.

## Кратко о проекте

- `Задача`: быстрый поиск нужных регламентов и инструкций в корпоративной базе знаний без знания точных названий документов.
- `ML-ядро`: multilingual embeddings + chunk-based indexing + hybrid retrieval.
- `Backend`: FastAPI API, импорт документов, переиндексация, quality endpoints.
- `Хранилище`: SQLite с хранением документов, document embeddings и chunk embeddings.
- `Интерфейс`: локальный веб-интерфейс для поиска, управления корпусом и просмотра метрик качества.
- `Поставка`: Python app, REST API, Docker image, pytest, GitHub Actions.

## Ключевые метрики

Текущий benchmark-результат на встроенном наборе из `10` запросов и `100` документов:

- `MRR = 0.925`
- `hit rate@1 = 0.9`
- `hit rate@3 = 0.9`
- `hit rate@5 = 1.0`
- `recall@3 = 0.8167`
- `recall@5 = 0.9167`

Короткая интерпретация:

- В `90%` benchmark-запросов релевантный документ находится сразу на первом месте.
- В `100%` запросов хотя бы один релевантный документ попадает в top-5.
- Средняя позиция первого правильного результата близка к первой, что подтверждает высокий `MRR`.

Полный расчет метрик можно воспроизвести локально через `python scripts/evaluate_search.py`.

## Почему проект сильный

- Проект не ограничивается простым embedding search и использует двухуровневый retrieval: по целому документу и по лучшему смысловому чанку.
- У качества поиска есть измеримая оценка, а не только демонстрация интерфейса.
- В одном репозитории собраны данные, retrieval logic, API, evaluation layer, UI, Docker и автоматические тесты.
- Архитектура воспроизводима локально и подходит для демонстрации как ML-, так и backend-компетенций.
- Репозиторий можно запускать без ручной подготовки базы: стартовый корпус и benchmark-набор уже входят в проект.
- Публикуемые метрики честны для текущего состояния репозитория и считаются на отдельном benchmark-наборе запросов.

## Архитектура

1. Индексация документов
   Документ сохраняется в SQLite и представляется на двух уровнях:
   - embedding всего документа;
   - embeddings отдельных смысловых чанков.

2. Векторизация
   Для документов и запросов используется `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`.

3. Гибридное ранжирование
   Итоговый score объединяет:
   - semantic score по документу;
   - semantic score по лучшему чанку;
   - lexical score по словам, простому стеммингу и доменным синонимам.

4. Inference layer
   FastAPI-сервис отдает результаты поиска, CRUD-операции над документами, импорт файлов, переиндексацию и benchmark-метрики.

Ключевые модули:

- [app/main.py](./app/main.py) — lifecycle приложения, API endpoints, импорт, переиндексация, quality endpoints.
- [app/search_engine.py](./app/search_engine.py) — embeddings, chunking, ranking и benchmark evaluation.
- [app/storage.py](./app/storage.py) — SQLite-хранилище документов и чанков.
- [app/document_parser.py](./app/document_parser.py) — импорт JSON, TXT, MD, CSV, PDF и DOCX.
- [docs/architecture.md](./docs/architecture.md) — подробное описание архитектуры.

## Почему выбрано именно такое решение

- `sentence-transformers` дает сильный baseline для мультиязычного semantic search без отдельного обучения модели.
- chunk-based indexing помогает находить релевантные документы по локальному фрагменту, а не только по всему тексту.
- hybrid ranking стабилизирует короткие бытовые запросы, где одного cosine similarity часто недостаточно.
- SQLite подходит для локального demo-ready проекта: база проста, воспроизводима и не требует внешней инфраструктуры.
- FastAPI дает удобный API-слой и встроенную Swagger-документацию для демонстрации проекта.

## Что умеет проект

- семантический поиск на базе `sentence-transformers`;
- chunk-based indexing с overlap между смысловыми фрагментами;
- hybrid ranking: semantic score + lexical score;
- объяснимые результаты: matched terms, best chunk, semantic spans;
- FastAPI API со Swagger-документацией;
- веб-интерфейс для поиска, добавления, редактирования, удаления и импорта документов;
- импорт `.json`, `.txt`, `.md`, `.csv`, `.pdf`, `.docx`;
- локальная SQLite-база с document embeddings и chunk embeddings;
- benchmark-оценка качества поиска с `precision@k`, `recall@k`, `hit rate@k`, `MRR`;
- Docker-сборка и GitHub Actions workflow.

## Структура репозитория

- [app](./app) — код API, retrieval logic, storage и схемы.
- [data/sample_documents.json](./data/sample_documents.json) — стартовый корпус синтетических корпоративных инструкций.
- [data/evaluation_queries.json](./data/evaluation_queries.json) — benchmark-запросы для оценки качества поиска.
- [demo_uploads](./demo_uploads) — демонстрационные файлы для проверки импорта.
- [docs/architecture.md](./docs/architecture.md) — описание архитектуры.
- [scripts/download_model.py](./scripts/download_model.py) — предварительное кэширование модели.
- [scripts/reindex.py](./scripts/reindex.py) — полная переиндексация документов.
- [scripts/evaluate_search.py](./scripts/evaluate_search.py) — локальный расчет benchmark-метрик.
- [tests](./tests) — API и retrieval quality tests.
- [.github/workflows/tests.yml](./.github/workflows/tests.yml) — CI-проверка через GitHub Actions.

## Контроль качества

- Тесты: `pytest -q`
- Benchmark-оценка: `python scripts/evaluate_search.py`
- Переиндексация: `python scripts/reindex.py`
- Скачивание модели: `python scripts/download_model.py`
- Сборка Docker-образа: `docker build -t semantic-search .`

GitHub Actions в текущем репозитории запускает установку зависимостей, загрузку модели и `pytest`.

## Быстрый запуск

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_model.py
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

После запуска открой:

- `http://127.0.0.1:8000`
- `http://127.0.0.1:8000/docs`

## Запуск через Docker

```bash
docker build -t semantic-search .
docker run --rm -p 8000:8000 semantic-search
```

Если модель еще не закеширована локально, первый запуск контейнера может занять заметно больше времени: приложение скачивает `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` перед тем, как начнет стабильно отвечать по HTTP.

Чтобы подготовить образ с заранее прогретой моделью:

```bash
docker build --build-arg PRELOAD_MODEL=1 -t semantic-search .
docker run --rm -p 8000:8000 semantic-search
```

Проверка готовности API:

```bash
curl http://127.0.0.1:8000/health
```

## Переменные окружения

Пример настроек находится в `.env.example`.

```text
SEMANTIC_SEARCH_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
SEMANTIC_SEARCH_OFFLINE=1
SEMANTIC_SEARCH_DB=data/documents.sqlite3
SEMANTIC_SEARCH_VECTOR_WEIGHT=0.72
SEMANTIC_SEARCH_LEXICAL_WEIGHT=0.28
SEMANTIC_SEARCH_CHUNK_VECTOR_WEIGHT=0.62
SEMANTIC_SEARCH_DOCUMENT_VECTOR_WEIGHT=0.38
SEMANTIC_SEARCH_CHUNK_SIZE_WORDS=56
SEMANTIC_SEARCH_CHUNK_OVERLAP_WORDS=14
```

Если модель еще не скачана локально, можно один раз разрешить online-загрузку:

```bash
set SEMANTIC_SEARCH_OFFLINE=0
python scripts/download_model.py
```

## API

| Метод | Endpoint | Назначение |
|---|---|---|
| `GET` | `/` | Веб-интерфейс |
| `GET` | `/health` | Проверка состояния API |
| `GET` | `/documents` | Список документов |
| `GET` | `/documents/{id}` | Один документ |
| `POST` | `/add-document` | Добавление документа |
| `PUT` | `/documents/{id}` | Редактирование документа |
| `DELETE` | `/documents/{id}` | Удаление документа |
| `POST` | `/documents/import` | Импорт документов из файла |
| `GET` | `/documents/import/formats` | Поддерживаемые форматы |
| `POST` | `/reindex` | Полная переиндексация документов и чанков |
| `GET` | `/search` | Семантический поиск |
| `GET` | `/search/metrics` | Метрики качества поиска на benchmark-наборе |

Пример:

```http
GET /search?query=как подключиться из дома&top_k=5
```

## Импорт документов

Поддерживаются:

- `.txt`, `.md` — один файл становится одним документом;
- `.json` — список объектов с `title` и `content`;
- `.csv` — таблица с колонками `title/content` или русскими аналогами;
- `.pdf` — извлечение текста со страниц PDF;
- `.docx` — извлечение текста из абзацев и таблиц Word.

После импорта документ сразу индексируется: строится embedding всего документа и embeddings для смысловых чанков.

## Воспроизводимость

- Python-зависимости зафиксированы в [requirements.txt](./requirements.txt).
- Пути к данным и runtime-настройки централизованы в [app/config.py](./app/config.py).
- Стартовый корпус хранится в [data/sample_documents.json](./data/sample_documents.json).
- Benchmark-запросы хранятся в [data/evaluation_queries.json](./data/evaluation_queries.json).
- Поведение переводов строк нормализовано через [.gitattributes](./.gitattributes).
- Runtime-база `data/documents.sqlite3` не коммитится в git и создается автоматически.
