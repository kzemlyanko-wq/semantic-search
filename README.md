# Система семантического поиска по базе знаний компании

Веб-сервис для поиска корпоративных инструкций по смыслу, а не только по точному совпадению слов. Пользователь вводит запрос на естественном языке, например `где поесть`, `хочу в отпуск` или `сломался принтер`, а система возвращает наиболее релевантные документы из базы знаний.

![Демо интерфейса](docs/screenshots/search-demo.png)

## Возможности

- семантический поиск на базе `sentence-transformers`;
- hybrid ranking: `cosine similarity` + лексический сигнал по словам и доменным синонимам;
- SQLite-хранилище документов и embeddings;
- стартовый набор из 100 синтетических корпоративных инструкций;
- API на FastAPI со Swagger-документацией;
- веб-интерфейс для поиска, добавления, редактирования и удаления документов;
- сортировка списка документов по имени и времени загрузки;
- пометка источника документа: создан вручную или импортирован из конкретного файла;
- импорт `.json`, `.txt`, `.md`, `.csv`, `.pdf`, `.docx` файлов;
- переиндексация базы через API и UI;
- автотесты API и проверки качества поиска;
- Dockerfile и GitHub Actions workflow.

## Стек

- Python 3.11
- FastAPI
- Sentence Transformers
- scikit-learn
- SQLite
- HTML/CSS/JavaScript
- Pytest
- Docker

## Быстрый запуск

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

Перед первым offline-запуском скачайте модель:

```bash
python scripts/download_model.py
```

Запуск приложения:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Откройте:

```text
http://127.0.0.1:8000
```

Swagger:

```text
http://127.0.0.1:8000/docs
```

## Docker

```bash
docker build -t semantic-search-mvp .
docker run --rm -p 8000:8000 semantic-search-mvp
```

Во время сборки Docker образ скачивает модель и затем запускает приложение в offline-режиме.

## Переменные окружения

Пример настроек находится в `.env.example`.

```text
SEMANTIC_SEARCH_MODEL=sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
SEMANTIC_SEARCH_OFFLINE=1
SEMANTIC_SEARCH_DB=data/documents.sqlite3
SEMANTIC_SEARCH_VECTOR_WEIGHT=0.72
SEMANTIC_SEARCH_LEXICAL_WEIGHT=0.28
```

Если модель еще не скачана локально, можно временно запустить с:

```bash
set SEMANTIC_SEARCH_OFFLINE=0
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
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
| `POST` | `/documents/import` | Импорт `.json`, `.txt`, `.md`, `.csv`, `.pdf`, `.docx` |
| `GET` | `/documents/import/formats` | Список поддерживаемых форматов |
| `POST` | `/reindex` | Пересчет embeddings |
| `GET` | `/search` | Семантический поиск |

Пример поиска:

```http
GET /search?query=где поесть&top_k=5
```

Пример добавления документа:

```json
{
  "title": "Как получить доступ к системе",
  "content": "Для получения доступа сотрудник должен создать заявку..."
}
```

Список документов можно сортировать:

```http
GET /documents?sort_by=title&sort_order=asc
GET /documents?sort_by=created_at&sort_order=desc
```

Поддерживаемые значения:

- `sort_by`: `id`, `title`, `created_at`, `updated_at`;
- `sort_order`: `asc`, `desc`.

## Как работает поиск

1. Заголовок и текст документа объединяются в одну строку.
2. `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` превращает текст в embedding.
3. Embedding сохраняется в SQLite рядом с документом.
4. Запрос пользователя тоже превращается в embedding.
5. Система считает `cosine similarity` между запросом и документами.
6. Дополнительно считается лексический score по словам, простым основам и доменным синонимам.
7. Итоговый `score` сортирует документы по релевантности.

Подробная схема: [docs/architecture.md](docs/architecture.md).

## Демо-запросы

Эти запросы покрыты quality-тестами:

- `где поесть`;
- `хочу в отпуск`;
- `сломался принтер`;
- `забыл пароль`;
- `нужен пропуск для гостя`;
- `как подключиться из дома`;
- `подозрительное письмо`;
- `нужна справка с работы`;
- `как оформить командировку`;
- `что делать при пожаре`.

## Данные

Стартовый датасет находится в:

```text
data/sample_documents.json
```

В нем 100 синтетических корпоративных инструкций: отпуск, командировки, столовая, техника, доступы, VPN, информационная безопасность, HR-документы, пожарная безопасность и офисные заявки.

Рабочая база создается автоматически:

```text
data/documents.sqlite3
```

Она не коммитится в git, потому что это runtime-данные.

## Импорт документов

Через интерфейс и endpoint `/documents/import` можно загрузить:

- `.txt` и `.md` - один файл превращается в один документ, название файла становится заголовком;
- `.json` - список документов с полями `title` и `content`;
- `.csv` - таблица с колонками `title`/`content` или русскими аналогами `заголовок`/`текст`;
- `.pdf` - текст извлекается из страниц PDF;
- `.docx` - текст извлекается из абзацев и таблиц Word-документа.

Для `.txt`, `.md`, `.pdf` и `.docx` заголовок берется из первой содержательной строки файла. Например, если markdown-файл начинается с `# Как получить справку`, документ получит заголовок `Как получить справку`, а не имя файла.

У каждого документа сохраняется источник:

- `документ создан вручную`;
- `импортирован из "название_файла.ext"`.

Демонстрационные файлы для загрузки лежат в:

```text
demo_uploads/
```

В папке есть примеры разных форматов: `txt`, `md`, `json`, `csv`, `pdf`, `docx`.
Все демонстрационные файлы и их содержимое подготовлены на русском языке.

## Тесты

```bash
pytest -q
```

Что проверяется:

- `/health`;
- автозаполнение базы из `sample_documents.json`;
- валидация `/search`;
- добавление, редактирование и удаление документа;
- импорт `.txt`, `.csv`, `.pdf`, `.docx`;
- качество поиска на демо-запросах;
- наличие `vector_score`, `lexical_score` и итогового hybrid `score`.

## Структура проекта

```text
app/
  config.py         Настройки путей, модели и весов ранжирования
  main.py           FastAPI endpoints и lifecycle приложения
  schemas.py        Pydantic-схемы API
  search_engine.py  Embeddings, cosine similarity, hybrid ranking
  storage.py        SQLite-хранилище документов
data/
  sample_documents.json
demo_uploads/
  Примеры файлов для проверки импорта
docs/
  architecture.md
  screenshots/
scripts/
  download_model.py
  reindex.py
static/
  index.html
  app.js
  styles.css
tests/
  test_api.py
  test_search_quality.py
```

## Соответствие кейсу

- Показ 1: есть синтетический набор данных и выбран NLP-стек.
- Показ 2: работает сохранение документов в базе.
- Показ 3: реализованы embeddings, cosine similarity и semantic search API.
- Показ 4: есть браузерный интерфейс.
- Финальный продукт: есть CRUD, импорт, SQLite, tests, Docker и документация.

## Ограничения

- Модель не обучалась на внутренних документах конкретной компании.
- Доменный словарь синонимов небольшой и сделан под демонстрационный датасет.
- Нет полноценной авторизации администратора.
- SQLite подходит для учебного проекта и небольшого объема данных; для большой базы знаний лучше подключить Qdrant, ChromaDB, FAISS или PostgreSQL + pgvector.

## Следующие улучшения

- добавить авторизацию администратора;
- вынести embeddings в Qdrant/ChromaDB/FAISS;
- добавить загрузку PDF/DOCX;
- добавить web-deploy на Render/Railway/Fly.io;
- добавить метрики качества поиска: recall@k, MRR, precision@k.
