"""Load course books into a tutor's library, so the text tutor and the voice teacher answer from them.

    1. Put the files in ai-service/books/   (.pdf, .docx, .md, .txt)
    2. From ai-service/ run:   .venv\\Scripts\\python.exe scripts\\ingest_books.py
    3. Done. The running server picks the books up on the next question (no restart needed).

Each book is split into ~350-token chunks, embedded (OpenAI text-embedding-3-small when OPENAI_API_KEY works,
offline hashed n-grams otherwise) and stored in the SQLite database next to the app. Re-running skips books
that are already loaded (same file content).

Switched from offline to a working OpenAI key later? Re-embed everything with:   --reindex

Options:  --tutor tut_demo_german   --tenant germanleap   --folder books   --reindex"""
from __future__ import annotations

import argparse
import asyncio
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.knowledge.ingest import DuplicateSource, ingest_bytes, reindex_tutor  # noqa: E402
from app.knowledge.parsing import UnsupportedFile  # noqa: E402
from app.providers.embeddings import resolve_embeddings  # noqa: E402

SUPPORTED = {".pdf", ".docx", ".md", ".markdown", ".txt"}


async def main() -> int:
    ap = argparse.ArgumentParser(description="Load books into a tutor's library (RAG).")
    ap.add_argument("--tutor", default="tut_demo_german")
    ap.add_argument("--tenant", default="germanleap")
    ap.add_argument("--folder", default=str(ROOT / "books"))
    ap.add_argument("--reindex", action="store_true", help="re-embed all of this tutor's chunks with the current model")
    args = ap.parse_args()

    db.init_db()
    if not db.query_one("SELECT id FROM tutors WHERE id=? AND tenant_id=?", (args.tutor, args.tenant)):
        print(f"Tutor '{args.tutor}' not found in tenant '{args.tenant}'. Start the server once to create the demo tutor.")
        return 1
    embedder = await resolve_embeddings()
    print(f"Embedding model: {embedder.model_id}")
    if embedder.name == "offline":
        print("  Note: offline embeddings (no working OPENAI_API_KEY). Search works, but meaning-based search is much\n"
              "  better with OpenAI. After adding a valid key, run this script again with --reindex.")

    if args.reindex:
        n = await reindex_tutor(args.tenant, args.tutor)
        print(f"Re-embedded {n} chunks with {embedder.model_id}.")
        return 0

    folder = Path(args.folder)
    files = sorted(p for p in folder.glob("*") if p.suffix.lower() in SUPPORTED) if folder.is_dir() else []
    if not files:
        print(f"No books found in {folder}. Put .pdf/.docx/.md/.txt files there and run again.")
        return 1

    ok = skipped = failed = 0
    for path in files:
        t0 = time.perf_counter()
        print(f"- {path.name} ... ", end="", flush=True)
        try:
            src = await ingest_bytes(tenant_id=args.tenant, tutor_id=args.tutor, filename=path.name,
                                     data=path.read_bytes(), title=path.stem.replace("_", " "),
                                     created_by="ingest_books")
            print(f"{src['chunk_count']} chunks in {time.perf_counter() - t0:.1f}s")
            ok += 1
        except DuplicateSource:
            print("already loaded, skipped")
            skipped += 1
        except UnsupportedFile as exc:
            print(f"FAILED: {exc}")
            failed += 1
        except Exception as exc:  # noqa: BLE001 - report and continue with the next book
            print(f"FAILED: {type(exc).__name__}: {exc}")
            failed += 1
    print(f"\nLoaded {ok}, skipped {skipped}, failed {failed}.")
    if failed:
        print("Scanned PDFs (photos of pages) have no text layer and need OCR first, e.g. with OCRmyPDF.")
    return 0 if not failed else 2


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
