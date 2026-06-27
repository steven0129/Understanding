from __future__ import annotations

from src.config import DEFAULT_ENCODING_NAME


class TiktokenTokenizer:
    def __init__(self, encoding_name: str = DEFAULT_ENCODING_NAME) -> None:
        import tiktoken

        self.encoding_name = encoding_name
        self.encoding = tiktoken.get_encoding(encoding_name)

    def encode(self, text: str) -> list[int]:
        if not text:
            return []
        return self.encoding.encode(text)

    def unique_token_ids(self, text: str) -> list[int]:
        return sorted(set(self.encode(text)))

    @staticmethod
    def token_terms(token_ids: list[int]) -> str:
        return " ".join(f"t{token_id}" for token_id in token_ids)
