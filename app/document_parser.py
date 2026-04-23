import csv
import io
import json
from pathlib import Path
from typing import List

from docx import Document as DocxDocument
from pypdf import PdfReader


SUPPORTED_IMPORT_FORMATS = {".json", ".txt", ".md", ".csv", ".pdf", ".docx"}


def _filename_title(filename: str) -> str:
    return Path(filename or "document").stem.replace("_", " ").replace("-", " ").strip()


def _parse_json_documents(raw_text: str) -> List[dict]:
    payload = json.loads(raw_text)
    if isinstance(payload, dict):
        payload = payload.get("documents", [])
    if not isinstance(payload, list):
        raise ValueError("JSON must contain a list of documents")

    documents = []
    for item in payload:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title", "")).strip()
        content = str(item.get("content", "")).strip()
        if title and content:
            documents.append({"title": title, "content": content})
    return documents


def _parse_csv_documents(raw_text: str, fallback_title: str) -> List[dict]:
    sample = raw_text[:2048]
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",;")
    except csv.Error:
        dialect = csv.excel

    reader = csv.DictReader(io.StringIO(raw_text), dialect=dialect)
    if not reader.fieldnames:
        raise ValueError("CSV must contain headers")

    field_map = {field.lower().strip(): field for field in reader.fieldnames}
    title_field = (
        field_map.get("title")
        or field_map.get("заголовок")
        or field_map.get("name")
        or field_map.get("название")
    )
    content_field = (
        field_map.get("content")
        or field_map.get("text")
        or field_map.get("body")
        or field_map.get("текст")
        or field_map.get("содержание")
    )

    if not content_field:
        raise ValueError("CSV must contain a content/text column")

    documents = []
    for index, row in enumerate(reader, start=1):
        title = (row.get(title_field) if title_field else "").strip() if title_field else ""
        content = (row.get(content_field) or "").strip()
        if not title:
            title = f"{fallback_title} #{index}"
        if content:
            documents.append({"title": title, "content": content})
    return documents


def _parse_pdf_document(raw: bytes, fallback_title: str) -> List[dict]:
    reader = PdfReader(io.BytesIO(raw))
    pages = []
    for page in reader.pages:
        page_text = page.extract_text() or ""
        if page_text.strip():
            pages.append(page_text.strip())
    content = "\n\n".join(pages).strip()
    if not content:
        raise ValueError("Could not extract text from PDF")
    return [{"title": fallback_title, "content": content}]


def _parse_docx_document(raw: bytes, fallback_title: str) -> List[dict]:
    document = DocxDocument(io.BytesIO(raw))
    paragraphs = [paragraph.text.strip() for paragraph in document.paragraphs if paragraph.text.strip()]

    table_rows = []
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                table_rows.append(" | ".join(cells))

    content = "\n".join(paragraphs + table_rows).strip()
    if not content:
        raise ValueError("Could not extract text from DOCX")
    return [{"title": fallback_title, "content": content}]


def parse_uploaded_documents(filename: str, raw: bytes) -> List[dict]:
    if not raw:
        raise ValueError("Uploaded file is empty")

    suffix = Path(filename or "").suffix.lower()
    fallback_title = _filename_title(filename)

    if suffix not in SUPPORTED_IMPORT_FORMATS:
        supported = ", ".join(sorted(SUPPORTED_IMPORT_FORMATS))
        raise ValueError(f"Supported formats: {supported}")

    if suffix in {".json", ".txt", ".md", ".csv"}:
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Text files must be UTF-8 encoded") from exc

        if suffix == ".json":
            return _parse_json_documents(text)
        if suffix == ".csv":
            return _parse_csv_documents(text, fallback_title)
        return [{"title": fallback_title, "content": text.strip()}]

    if suffix == ".pdf":
        return _parse_pdf_document(raw, fallback_title)
    if suffix == ".docx":
        return _parse_docx_document(raw, fallback_title)

    raise ValueError("Unsupported file format")
