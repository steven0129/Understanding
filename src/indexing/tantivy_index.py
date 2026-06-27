from __future__ import annotations

import shutil
import tempfile
import time
from pathlib import Path

from src.indexing.tantivy_schema import build_readwise_schema
from src.storage.documents import IndexedDocument


class TantivyIndexWriter:
    def __init__(self, index_dir: Path, recreate: bool = True, use_staging_dir: bool = True) -> None:
        import tantivy

        self.tantivy = tantivy
        self.index_dir = index_dir.resolve()
        self.recreate = recreate
        self._staging_parent: Path | None = None

        if use_staging_dir:
            self._staging_parent = Path(tempfile.mkdtemp(prefix="readwise_tantivy_"))
            self._working_index_dir = self._staging_parent / "tantivy_index"
        else:
            self._working_index_dir = self.index_dir

        if self._working_index_dir.exists():
            self._remove_tree_with_retries(self._working_index_dir)
        self._working_index_dir.mkdir(parents=True, exist_ok=True)

        self.index = tantivy.Index(build_readwise_schema(), path=str(self._working_index_dir))
        # Use a single writer thread to reduce Windows filesystem contention,
        # especially when the final output directory is under OneDrive/Desktop.
        self.writer = self.index.writer(heap_size=50_000_000, num_threads=1)

    def add_document(self, document: IndexedDocument, token_terms: str) -> None:
        doc = self.tantivy.Document(
            doc_id=document.doc_id,
            external_id=[self._clean_text(document.external_id)],
            source=[self._clean_text(document.source)],
            title=[self._clean_text(document.title)],
            author=[self._clean_text(document.author)],
            url=[self._clean_text(document.url)],
            content=[self._clean_text(document.text)],
            token_terms=[self._clean_text(token_terms)],
        )
        try:
            self.writer.add_document(doc)
        except Exception as exc:
            raise RuntimeError(
                "Failed to add document to Tantivy index. "
                f"doc_id={document.doc_id}, "
                f"external_id={document.external_id!r}, "
                f"title={document.title[:120]!r}, "
                f"content_chars={len(document.text)}, "
                f"token_terms_chars={len(token_terms)}. "
                "If your output directory is inside OneDrive/Desktop, try choosing a local non-synced folder "
                "such as C:\\readwise_index."
            ) from exc

    def commit(self) -> None:
        try:
            self.writer.commit()
            self.writer.wait_merging_threads()
        except Exception as exc:
            raise RuntimeError(
                "Failed to commit Tantivy index. If your output directory is inside OneDrive/Desktop, "
                "try choosing a local non-synced folder such as C:\\readwise_index."
            ) from exc

        if self._working_index_dir != self.index_dir:
            self._publish_staged_index()

    def _publish_staged_index(self) -> None:
        self.index_dir.parent.mkdir(parents=True, exist_ok=True)
        backup_dir = self.index_dir.with_name(f"{self.index_dir.name}.old")

        if backup_dir.exists():
            self._remove_tree_with_retries(backup_dir)
        if self.index_dir.exists():
            self._move_with_retries(self.index_dir, backup_dir)

        try:
            self._move_with_retries(self._working_index_dir, self.index_dir)
        except Exception:
            if backup_dir.exists() and not self.index_dir.exists():
                self._move_with_retries(backup_dir, self.index_dir)
            raise
        finally:
            if backup_dir.exists():
                self._remove_tree_with_retries(backup_dir)
            if self._staging_parent and self._staging_parent.exists():
                self._remove_tree_with_retries(self._staging_parent)

    @staticmethod
    def _clean_text(value: object) -> str:
        text = "" if value is None else str(value)
        # Tantivy/Rust strings can handle Unicode, but embedded NUL/control
        # characters from API payloads can trigger low-level indexing failures.
        return "".join(
            char for char in text if char == "\n" or char == "\r" or char == "\t" or ord(char) >= 32
        )

    @staticmethod
    def _remove_tree_with_retries(path: Path, attempts: int = 5) -> None:
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                shutil.rmtree(path)
                return
            except FileNotFoundError:
                return
            except OSError as exc:
                last_error = exc
                time.sleep(0.25 * (attempt + 1))
        if last_error:
            raise last_error

    @staticmethod
    def _move_with_retries(source: Path, destination: Path, attempts: int = 5) -> None:
        last_error: Exception | None = None
        for attempt in range(attempts):
            try:
                shutil.move(str(source), str(destination))
                return
            except OSError as exc:
                last_error = exc
                time.sleep(0.25 * (attempt + 1))
        if last_error:
            raise last_error
