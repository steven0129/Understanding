from __future__ import annotations

import json
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Literal, TypedDict

from src.exporters.readwise_exporter import ReadwiseExporter
from src.indexing.inverted_index import InvertedIndexBuilder
from src.indexing.stopwords import ENGLISH_STOPWORD_FILTER
from src.indexing.tantivy_index import TantivyIndexWriter
from src.indexing.tokenizer import TiktokenTokenizer


class WorkerEvent(TypedDict, total=False):
    type: Literal["status", "progress", "done", "error"]
    message: str
    indexed_count: int
    total_count: int


EventCallback = Callable[[WorkerEvent], None]


class IndexWorker:
    def __init__(self, readwise_token: str, output_dir: Path, callback: EventCallback) -> None:
        self.readwise_token = readwise_token
        self.output_dir = output_dir
        self.callback = callback

    def run(self) -> None:
        try:
            self._run_impl()
        except Exception as exc:  # noqa: BLE001 - UI should receive any worker failure.
            self.callback(
                {
                    "type": "error",
                    "message": f"{exc}\n\n{traceback.format_exc()}",
                }
            )

    def _run_impl(self) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.callback({"type": "status", "message": "Starting Readwise export..."})

        exporter = ReadwiseExporter(self.readwise_token)
        documents = exporter.fetch_documents(
            progress=lambda message: self.callback({"type": "status", "message": message})
        )
        total_count = len(documents)
        self.callback(
            {
                "type": "status",
                "message": f"Fetched {total_count} Readwise highlight documents.",
                "total_count": total_count,
            }
        )

        tokenizer = TiktokenTokenizer()
        inverted_index = InvertedIndexBuilder()
        tantivy_writer = TantivyIndexWriter(self.output_dir / "tantivy_index", recreate=True)

        documents_path = self.output_dir / "documents.jsonl"
        with documents_path.open("w", encoding="utf-8") as documents_file:
            for indexed_count, document in enumerate(documents, start=1):
                filtered_index_text = ENGLISH_STOPWORD_FILTER.filter_text(document.index_text)
                token_ids = tokenizer.unique_token_ids(filtered_index_text)
                inverted_index.add_document_tokens(document.doc_id, token_ids)
                tantivy_writer.add_document(document, tokenizer.token_terms(token_ids))
                documents_file.write(json.dumps(document.to_dict(), ensure_ascii=False) + "\n")

                self.callback(
                    {
                        "type": "progress",
                        "message": f"Indexed {indexed_count}/{total_count}: {document.title or document.external_id}",
                        "indexed_count": indexed_count,
                        "total_count": total_count,
                    }
                )

        self.callback({"type": "status", "message": "Writing postings.json..."})
        inverted_index.write_json(self.output_dir / "postings.json")

        self.callback({"type": "status", "message": "Committing Tantivy index..."})
        tantivy_writer.commit()

        self.callback(
            {
                "type": "done",
                "message": f"Done. Indexed {total_count} documents into {self.output_dir}.",
                "indexed_count": total_count,
                "total_count": total_count,
            }
        )
