from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path


class InvertedIndexBuilder:
    def __init__(self) -> None:
        self._postings: dict[int, list[int]] = defaultdict(list)

    def add_document_tokens(self, doc_id: int, token_ids: list[int]) -> None:
        for token_id in sorted(set(token_ids)):
            posting = self._postings[token_id]
            if not posting or posting[-1] != doc_id:
                posting.append(doc_id)

    def postings(self) -> dict[int, list[int]]:
        return {token_id: sorted(doc_ids) for token_id, doc_ids in sorted(self._postings.items())}

    def write_json(self, path: Path) -> None:
        serializable = {str(token_id): doc_ids for token_id, doc_ids in self.postings().items()}
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(serializable, ensure_ascii=False, indent=2), encoding="utf-8")
