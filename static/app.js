const searchBtn = document.getElementById("searchBtn");
const searchInput = document.getElementById("searchInput");
const topKSelect = document.getElementById("topKSelect");
const searchStatus = document.getElementById("searchStatus");
const resultsContainer = document.getElementById("results");
const examples = document.getElementById("examples");

const documentForm = document.getElementById("documentForm");
const documentIdInput = document.getElementById("documentIdInput");
const titleInput = document.getElementById("titleInput");
const contentInput = document.getElementById("contentInput");
const formStatus = document.getElementById("formStatus");
const saveDocumentBtn = document.getElementById("saveDocumentBtn");
const cancelEditBtn = document.getElementById("cancelEditBtn");

const documentCount = document.getElementById("documentCount");
const documentsStatus = document.getElementById("documentsStatus");
const documentsList = document.getElementById("documentsList");
const refreshDocsBtn = document.getElementById("refreshDocsBtn");
const sortBySelect = document.getElementById("sortBySelect");
const sortOrderSelect = document.getElementById("sortOrderSelect");

const importForm = document.getElementById("importForm");
const fileInput = document.getElementById("fileInput");
const importStatus = document.getElementById("importStatus");
const reindexBtn = document.getElementById("reindexBtn");

function setStatus(element, message, type = "info") {
  element.textContent = message;
  element.className = `status ${type}`;
}

function setLoading(button, isLoading, loadingText) {
  if (isLoading) {
    button.dataset.label = button.textContent;
    button.textContent = loadingText;
    button.disabled = true;
    return;
  }

  button.textContent = button.dataset.label || button.textContent;
  button.disabled = false;
}

function escapeRegExp(value) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function appendHighlightedText(parent, text, terms = [], spans = []) {
  if (!terms.length && !spans.length) {
    parent.textContent = text;
    return;
  }

  const matches = [];

  spans
    .filter(Boolean)
    .sort((a, b) => b.length - a.length)
    .forEach((span) => {
      const pattern = new RegExp(escapeRegExp(span), "gi");
      text.replace(pattern, (match, index) => {
        matches.push({ start: index, end: index + match.length, text: match, type: "semantic" });
        return match;
      });
    });

  if (terms.length) {
    const escapedTerms = terms
      .map(escapeRegExp)
      .sort((a, b) => b.length - a.length);
    const pattern = new RegExp(`[A-Za-zА-Яа-яЁё0-9-]*(${escapedTerms.join("|")})[A-Za-zА-Яа-яЁё0-9-]*`, "gi");

    text.replace(pattern, (match, _term, index) => {
      matches.push({ start: index, end: index + match.length, text: match, type: "term" });
      return match;
    });
  }

  const selectedMatches = [];
  matches
    .sort((a, b) => a.start - b.start || b.end - a.end)
    .forEach((match) => {
      const overlaps = selectedMatches.some((selected) => match.start < selected.end && match.end > selected.start);
      if (!overlaps) {
        selectedMatches.push(match);
      }
    });

  if (!selectedMatches.length) {
    parent.textContent = text;
    return;
  }

  let lastIndex = 0;
  selectedMatches.forEach((match) => {
    if (match.start > lastIndex) {
      parent.appendChild(document.createTextNode(text.slice(lastIndex, match.start)));
    }

    const mark = document.createElement("mark");
    mark.className = match.type === "semantic" ? "semantic-mark" : "";
    mark.textContent = match.text;
    parent.appendChild(mark);
    lastIndex = match.end;
  });

  if (lastIndex < text.length) {
    parent.appendChild(document.createTextNode(text.slice(lastIndex)));
  }
}

function renderResults(items) {
  resultsContainer.innerHTML = "";

  if (!items.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "Ничего не найдено";
    resultsContainer.appendChild(empty);
    return;
  }

  items.forEach((item, index) => {
    const card = document.createElement("div");
    card.className = "result-card";

    const top = document.createElement("div");
    top.className = "result-top";

    const rank = document.createElement("span");
    rank.className = "rank";
    rank.textContent = `#${index + 1}`;

    const score = document.createElement("span");
    score.className = "score";
    score.textContent = `score: ${item.score} · vector ${item.vector_score} · text ${item.lexical_score}`;

    const title = document.createElement("h3");
    appendHighlightedText(title, item.title, item.matched_terms || [], item.semantic_spans || []);

    const preview = document.createElement("p");
    preview.className = "result-text";
    appendHighlightedText(preview, item.content_preview, item.matched_terms || [], item.semantic_spans || []);

    const fullText = document.createElement("p");
    fullText.className = "result-text full-text hidden";
    appendHighlightedText(fullText, item.content, item.matched_terms || [], item.semantic_spans || []);

    const explanation = document.createElement("div");
    explanation.className = "match-note";
    const termText = item.matched_terms?.length ? `слова: ${item.matched_terms.join(", ")}` : "";
    const spanText = item.semantic_spans?.length ? `фразы: ${item.semantic_spans.join(" / ")}` : "";
    explanation.textContent = [termText, spanText].filter(Boolean).join("; ") || "Подсветка не найдена, результат выбран по embedding-близости документа.";

    const toggleButton = document.createElement("button");
    toggleButton.type = "button";
    toggleButton.className = "ghost-btn inline-btn";
    toggleButton.textContent = "Показать полностью";
    toggleButton.addEventListener("click", () => {
      const isExpanded = !fullText.classList.contains("hidden");
      fullText.classList.toggle("hidden", isExpanded);
      preview.classList.toggle("hidden", !isExpanded);
      toggleButton.textContent = isExpanded ? "Показать полностью" : "Свернуть";
    });

    top.append(rank, score);
    card.append(top, title, preview, fullText, explanation);
    if (item.content !== item.content_preview) {
      card.appendChild(toggleButton);
    }
    resultsContainer.appendChild(card);
  });
}

function renderDocuments(documents) {
  documentCount.textContent = documents.length;
  documentsList.innerHTML = "";

  if (!documents.length) {
    const empty = document.createElement("div");
    empty.className = "empty";
    empty.textContent = "Документы пока не добавлены";
    documentsList.appendChild(empty);
    return;
  }

  documents.forEach((doc) => {
    const item = document.createElement("article");
    item.className = "document-item";

    const title = document.createElement("h3");
    title.textContent = doc.title;

    const meta = document.createElement("p");
    meta.className = "document-meta";
    const uploadedAt = doc.created_at ? new Date(doc.created_at).toLocaleString("ru-RU") : "дата неизвестна";
    const sourceText = doc.source === "import" && doc.source_filename
      ? `импортирован из "${doc.source_filename}"`
      : "документ создан вручную";
    meta.textContent = `${doc.content.length} символов · embedding ${doc.embedding_dimensions} · ${uploadedAt} · ${sourceText}`;

    const actions = document.createElement("div");
    actions.className = "document-actions";

    const editButton = document.createElement("button");
    editButton.type = "button";
    editButton.className = "ghost-btn";
    editButton.textContent = "Редактировать";
    editButton.addEventListener("click", () => {
      documentIdInput.value = doc.id;
      titleInput.value = doc.title;
      contentInput.value = doc.content;
      saveDocumentBtn.textContent = "Обновить документ";
      cancelEditBtn.classList.remove("hidden");
      titleInput.focus();
      setStatus(formStatus, `Редактируется документ #${doc.id}`);
    });

    const deleteButton = document.createElement("button");
    deleteButton.type = "button";
    deleteButton.className = "danger-btn";
    deleteButton.textContent = "Удалить";
    deleteButton.addEventListener("click", () => deleteDocument(doc.id, doc.title));

    actions.append(editButton, deleteButton);
    item.append(title, meta, actions);
    documentsList.appendChild(item);
  });
}

function resetDocumentForm() {
  documentIdInput.value = "";
  documentForm.reset();
  saveDocumentBtn.textContent = "Сохранить документ";
  cancelEditBtn.classList.add("hidden");
}

async function loadDocuments() {
  setStatus(documentsStatus, "Загружаем список документов...");

  try {
    const params = new URLSearchParams({
      sort_by: sortBySelect.value,
      sort_order: sortOrderSelect.value
    });
    const response = await fetch(`/documents?${params.toString()}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Не удалось загрузить документы");
    }

    renderDocuments(data);
    setStatus(documentsStatus, `В базе знаний ${data.length} документов`, "success");
  } catch (error) {
    setStatus(documentsStatus, error.message, "error");
  }
}

async function searchDocuments() {
  const query = searchInput.value.trim();

  if (!query) {
    setStatus(searchStatus, "Введите запрос или выберите пример", "error");
    searchInput.focus();
    return;
  }

  setStatus(searchStatus, "Идет семантический поиск...");
  setLoading(searchBtn, true, "Ищем...");
  resultsContainer.innerHTML = "";

  try {
    const topK = topKSelect.value;
    const response = await fetch(`/search?query=${encodeURIComponent(query)}&top_k=${topK}`);
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Ошибка поиска");
    }

    setStatus(searchStatus, `Найдено результатов: ${data.results.length}`, "success");
    renderResults(data.results);
  } catch (error) {
    setStatus(searchStatus, error.message, "error");
  } finally {
    setLoading(searchBtn, false);
  }
}

searchBtn.addEventListener("click", searchDocuments);

searchInput.addEventListener("keydown", (event) => {
  if (event.key === "Enter") {
    searchDocuments();
  }
});

examples.addEventListener("click", (event) => {
  const button = event.target.closest("button[data-query]");
  if (!button) {
    return;
  }

  searchInput.value = button.dataset.query;
  searchDocuments();
});

refreshDocsBtn.addEventListener("click", loadDocuments);

function updateSortOrderLabels() {
  const isTitleSort = sortBySelect.value === "title";
  sortOrderSelect.options[0].textContent = isTitleSort ? "От Я-А" : "Сначала новые";
  sortOrderSelect.options[1].textContent = isTitleSort ? "От А-Я" : "Сначала старые";
}

sortBySelect.addEventListener("change", () => {
  updateSortOrderLabels();
  loadDocuments();
});
sortOrderSelect.addEventListener("change", loadDocuments);

cancelEditBtn.addEventListener("click", () => {
  resetDocumentForm();
  setStatus(formStatus, "Редактирование отменено");
});

documentForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const title = titleInput.value.trim();
  const content = contentInput.value.trim();

  if (!title || !content) {
    setStatus(formStatus, "Заполните заголовок и текст документа", "error");
    return;
  }

  const submitButton = documentForm.querySelector("button[type='submit']");
  const documentId = documentIdInput.value;
  const isEdit = Boolean(documentId);
  setStatus(formStatus, "Считаем embedding и сохраняем документ...");
  setLoading(submitButton, true, isEdit ? "Обновляем..." : "Сохраняем...");

  try {
    const response = await fetch(isEdit ? `/documents/${documentId}` : "/add-document", {
      method: isEdit ? "PUT" : "POST",
      headers: {
        "Content-Type": "application/json"
      },
      body: JSON.stringify({ title, content })
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Ошибка сохранения");
    }

    setStatus(formStatus, `Документ "${data.title}" сохранен, embedding: ${data.embedding_dimensions}`, "success");
    resetDocumentForm();
    await loadDocuments();
  } catch (error) {
    setStatus(formStatus, error.message, "error");
  } finally {
    setLoading(submitButton, false);
  }
});

async function deleteDocument(id, title) {
  const confirmed = window.confirm(`Удалить документ "${title}"?`);
  if (!confirmed) {
    return;
  }

  try {
    const response = await fetch(`/documents/${id}`, { method: "DELETE" });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Ошибка удаления");
    }

    setStatus(documentsStatus, `Документ "${title}" удален`, "success");
    await loadDocuments();
  } catch (error) {
    setStatus(documentsStatus, error.message, "error");
  }
}

importForm.addEventListener("submit", async (event) => {
  event.preventDefault();

  const file = fileInput.files[0];
  if (!file) {
    setStatus(importStatus, "Выберите .json, .txt, .md, .csv, .pdf или .docx файл", "error");
    return;
  }

  const submitButton = importForm.querySelector("button[type='submit']");
  const formData = new FormData();
  formData.append("file", file);

  setStatus(importStatus, "Импортируем и считаем embeddings...");
  setLoading(submitButton, true, "Импорт...");

  try {
    const response = await fetch("/documents/import", {
      method: "POST",
      body: formData
    });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Ошибка импорта");
    }

    setStatus(importStatus, `Импортировано: ${data.imported}, пропущено: ${data.skipped}`, "success");
    importForm.reset();
    await loadDocuments();
  } catch (error) {
    setStatus(importStatus, error.message, "error");
  } finally {
    setLoading(submitButton, false);
  }
});

reindexBtn.addEventListener("click", async () => {
  setStatus(importStatus, "Пересчитываем embeddings для всей базы...");
  setLoading(reindexBtn, true, "Индексация...");

  try {
    const response = await fetch("/reindex", { method: "POST" });
    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.detail || "Ошибка переиндексации");
    }

    setStatus(importStatus, `Переиндексировано документов: ${data.reindexed}`, "success");
    await loadDocuments();
  } catch (error) {
    setStatus(importStatus, error.message, "error");
  } finally {
    setLoading(reindexBtn, false);
  }
});

updateSortOrderLabels();
loadDocuments();
