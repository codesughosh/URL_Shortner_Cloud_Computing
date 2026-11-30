"""In-memory URL store. Swap this file out for Redis or Postgres later."""

import hashlib
import threading
from typing import Dict, Optional

# No 0/O/1/l -- codes get read aloud and typed by hand.
_ALPHABET = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_LENGTH = 7


class URLStore:

    def __init__(self) -> None:
        self._code_to_url: Dict[str, str] = {}
        self._url_to_code: Dict[str, str] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _make_code(url: str) -> str:
        """Same URL always gives the same code, so shortening is idempotent."""
        digest = hashlib.sha256(url.encode("utf-8")).digest()
        number = int.from_bytes(digest[:8], "big")
        base = len(_ALPHABET)
        code = ""
        for _ in range(_CODE_LENGTH):
            number, remainder = divmod(number, base)
            code += _ALPHABET[remainder]
        return code

    def shorten(self, url: str) -> str:
        with self._lock:
            existing = self._url_to_code.get(url)
            if existing is not None:
                return existing

            code = self._make_code(url)
            # Probe past a hash collision between two different URLs.
            suffix = 0
            while code in self._code_to_url and self._code_to_url[code] != url:
                suffix += 1
                code = self._make_code(f"{url}#{suffix}")

            self._code_to_url[code] = url
            self._url_to_code[url] = code
            return code

    def resolve(self, code: str) -> Optional[str]:
        return self._code_to_url.get(code)

    def count(self) -> int:
        return len(self._code_to_url)

    def clear(self) -> None:
        with self._lock:
            self._code_to_url.clear()
            self._url_to_code.clear()


store = URLStore()
