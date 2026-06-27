from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import requests

from src.storage.documents import IndexedDocument


READWISE_EXPORT_URL = "https://readwise.io/api/v2/export/"


class ReadwiseApiError(RuntimeError):
    pass


ProgressCallback = Callable[[str], None]


class ReadwiseExporter:
    def __init__(self, api_token: str, timeout_seconds: int = 30) -> None:
        self.api_token = api_token.strip()
        self.timeout_seconds = timeout_seconds
        if not self.api_token:
            raise ValueError("Readwise API token is required.")

    @property
    def headers(self) -> dict[str, str]:
        return {"Authorization": f"Token {self.api_token}"}

    def fetch_export_pages(self, progress: ProgressCallback | None = None) -> list[dict[str, Any]]:
        """Fetch all pages from Readwise Export API.

        Readwise export pagination uses a pageCursor query parameter and a
        nextPageCursor response field. Each page contains source items in
        results, and each source item usually contains a highlights list.
        """
        pages: list[dict[str, Any]] = []
        cursor: str | None = None
        page_number = 0

        while True:
            page_number += 1
            params: dict[str, str] = {}
            if cursor:
                params["pageCursor"] = cursor

            if progress:
                progress(f"Fetching Readwise export page {page_number}...")

            data = self._get_json_with_retries(params=params)
            pages.append(data)

            next_cursor = data.get("nextPageCursor")
            if not next_cursor:
                break
            cursor = str(next_cursor)

        return pages

    def fetch_documents(self, progress: ProgressCallback | None = None) -> list[IndexedDocument]:
        pages = self.fetch_export_pages(progress=progress)
        documents: list[IndexedDocument] = []
        next_doc_id = 1

        for page in pages:
            results = page.get("results", [])
            if not isinstance(results, list):
                raise ReadwiseApiError("Unexpected Readwise response: results is not a list.")

            for source_item in results:
                if not isinstance(source_item, dict):
                    continue
                highlights = source_item.get("highlights") or []
                if not isinstance(highlights, list):
                    continue

                for highlight in highlights:
                    if not isinstance(highlight, dict):
                        continue
                    text = str(highlight.get("text") or "").strip()
                    note = str(highlight.get("note") or "").strip()
                    combined_text = text if not note else f"{text}\n\nNote: {note}"
                    if not combined_text.strip():
                        continue

                    highlight_id = highlight.get("id")
                    source_id = source_item.get("id") or highlight.get("book_id")
                    external_id = f"readwise:highlight:{highlight_id or next_doc_id}"

                    documents.append(
                        IndexedDocument(
                            doc_id=next_doc_id,
                            external_id=external_id,
                            source="readwise",
                            title=str(source_item.get("title") or ""),
                            author=str(source_item.get("author") or ""),
                            url=str(
                                highlight.get("url")
                                or source_item.get("source_url")
                                or source_item.get("url")
                                or ""
                            ),
                            text=combined_text,
                            metadata={
                                "source_item_id": source_id,
                                "highlight_id": highlight_id,
                                "category": source_item.get("category"),
                                "source": source_item.get("source"),
                                "location": highlight.get("location"),
                                "location_type": highlight.get("location_type"),
                                "highlighted_at": highlight.get("highlighted_at"),
                                "updated_at": highlight.get("updated_at"),
                                "color": highlight.get("color"),
                                "tags": highlight.get("tags") or source_item.get("tags"),
                            },
                        )
                    )
                    next_doc_id += 1

        return documents

    def _get_json_with_retries(self, params: dict[str, str]) -> dict[str, Any]:
        last_error: Exception | None = None

        for attempt in range(1, 4):
            try:
                response = requests.get(
                    READWISE_EXPORT_URL,
                    headers=self.headers,
                    params=params,
                    timeout=self.timeout_seconds,
                )
            except requests.RequestException as exc:
                last_error = exc
                time.sleep(min(2 * attempt, 8))
                continue

            if response.status_code == 200:
                try:
                    data = response.json()
                except ValueError as exc:
                    raise ReadwiseApiError("Readwise returned invalid JSON.") from exc
                if not isinstance(data, dict):
                    raise ReadwiseApiError("Unexpected Readwise response: top-level JSON is not an object.")
                return data

            if response.status_code == 401:
                raise ReadwiseApiError("Readwise authorization failed. Please check your API token.")

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                wait_seconds = int(retry_after) if retry_after and retry_after.isdigit() else min(5 * attempt, 30)
                time.sleep(wait_seconds)
                continue

            if 500 <= response.status_code < 600:
                time.sleep(min(2 * attempt, 8))
                continue

            raise ReadwiseApiError(
                f"Readwise API request failed: HTTP {response.status_code} - {response.text[:500]}"
            )

        if last_error:
            raise ReadwiseApiError(f"Readwise API request failed: {last_error}") from last_error
        raise ReadwiseApiError("Readwise API request failed after retries.")
