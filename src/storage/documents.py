from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class IndexedDocument:
    doc_id: int
    external_id: str
    source: str
    title: str
    author: str
    url: str
    text: str
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def index_text(self) -> str:
        parts = [self.title, self.author, self.text]
        return "\n".join(part for part in parts if part)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
