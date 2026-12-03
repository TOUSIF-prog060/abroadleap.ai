# 05 · RAG pipeline (course-grounded answers)

Code: `ai-service/app/knowledge/`

## Ingestion (`ingest.py`)
1. **Checksum.** If the same file is already ready for this tutor, return `409`.
2. **Parse** (`parsing.py`): Markdown/TXT by headings; PDF page by page (scanned PDFs are rejected with "needs OCR"
   instead of indexing garbage); DOCX with heading styles mapped to Markdown headings.
3. **Chunk** (`chunker.py`):
   * never crosses a heading, never splits a block (paragraph, table, example dialogue)
   * target about 350 tokens, with the last block of the previous chunk repeated as overlap
   * the heading path (`Course > Lektion 5 > …`) is prepended to the text that gets embedded. This is the single biggest
     retrieval-quality win.
4. **Embed** with the active embedding provider; store `embed_model` on every chunk.
5. **Store** all chunks in one transaction, then mark the source `ready`. On failure: `failed` + error message.

## Retrieval (`retriever.py`)
* **Permission filter first:** tenant, this tutor, source status `ready`.
* **Dense:** cosine similarity on vectors (only chunks embedded with the *current* model).
* **Sparse:** BM25 over heading + content (German umlauts normalised, stop words removed). Catches exact terms like
  "Wechselpräpositionen" or "Lektion 7" that vectors miss.
* **Fusion:** Reciprocal Rank Fusion (k = 60) → top `RETRIEVAL_TOP_K` (6), labelled `S1…S6` for the prompt.

## Grounding decision (`is_grounded`)
Grounded if the best cosine ≥ threshold **or** the best BM25 ≥ `MIN_BM25` (1.5).
Default cosine threshold: 0.26 for offline hash vectors, 0.45 for neural embeddings (bge-m3 / OpenAI).
Override with `MIN_RELEVANCE` **after** calibrating on a golden question set.

* Grounded → the tutor bases its answer on the sources and cites them.
* Not grounded → the tutor says so; if the teacher allows general knowledge it answers with the label
  *"This isn't from your course notes"*, otherwise it suggests *Ask my teacher*.

## Citations
The model cites `[S1]` inline. After generation, only refs that were actually retrieved are kept (`engine._citations`),
so a hallucinated `[S9]` never reaches the student.

## Embedding options
| Provider | Model | Quality (DE+EN) | Cost |
|---|---|---|---|
| offline | hashed char n-grams | basic (keyword-like) | free, instant |
| ollama | `bge-m3` | very good, multilingual | free, local |
| openai_compatible | `text-embedding-3-small` | very good | paid |

After switching providers: `POST /v1/admin/reindex/{tutor_id}`.

## Evaluation (to do before pilot)
Build 50–100 real student questions per course with the expected section. Track recall@6, grounded accuracy (on-topic
vs off-topic) and citation correctness. Add them to `tests/` so every change to chunking, model or prompts is measured.
