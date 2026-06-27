from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from src.indexing.tantivy_schema import build_readwise_schema


@dataclass(slots=True)
class SearchResult:
    score: float
    doc_id: int | None
    external_id: str
    title: str
    author: str
    url: str
    content_preview: str


class TantivySearcher:
    def __init__(self, index_dir: Path) -> None:
        import tantivy

        if not index_dir.exists():
            raise FileNotFoundError(f"Tantivy index directory does not exist: {index_dir}")

        self.index_dir = index_dir
        self.index = tantivy.Index(build_readwise_schema(), path=str(index_dir))
        self.index.reload()

    def search(self, query_text: str, limit: int = 10) -> list[SearchResult]:
        query_text = query_text.strip()
        if not query_text:
            return []

        searcher = self.index.searcher()
        query = self.index.parse_query(query_text, ["title", "author", "content"])
        search_result = searcher.search(query, limit)

        results: list[SearchResult] = []
        for score, doc_address in search_result.hits:
            doc = searcher.doc(doc_address)
            results.append(
                SearchResult(
                    score=float(score),
                    doc_id=self._first_int(doc, "doc_id"),
                    external_id=self._first_str(doc, "external_id"),
                    title=self._first_str(doc, "title"),
                    author=self._first_str(doc, "author"),
                    url=self._first_str(doc, "url"),
                    content_preview=self._preview(self._first_str(doc, "content")),
                )
            )
        return results

    @staticmethod
    def _first_value(doc: Any, field_name: str) -> Any:
        try:
            value = doc[field_name]
        except (KeyError, TypeError):
            return None
        if isinstance(value, list):
            return value[0] if value else None
        return value

    @classmethod
    def _first_str(cls, doc: Any, field_name: str) -> str:
        value = cls._first_value(doc, field_name)
        return "" if value is None else str(value)

    @classmethod
    def _first_int(cls, doc: Any, field_name: str) -> int | None:
        value = cls._first_value(doc, field_name)
        if value is None:
            return None
        try:
            return int(value)
        except (TypeError, ValueError):
            return None

    @staticmethod
    def _preview(text: str, max_length: int = 320) -> str:
        compact = " ".join(text.split())
        if len(compact) <= max_length:
            return compact
        return compact[: max_length - 3] + "..."
