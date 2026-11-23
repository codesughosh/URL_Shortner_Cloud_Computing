"""In-memory URL store.

Deliberately simple: a dict. Swapping this for Redis or Postgres later means
changing only this file -- the API layer never touches storage directly.
"""

import hashlib
import threading
from typing import Dict, Optional

# Characters used for short codes. No ambiguous 0/O/1/l to keep codes readable
# when someone types them by hand during a demo.
_ALPHABET = "abcdefghijkmnopqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_LENGTH = 7


class URLStore:
    """Thread-safe, deterministic URL -> short code mapping."""

    def __init__(self) -> None:
        self._code_to_url: Dict[str, str] = {}
        self._url_to_code: Dict[str, str] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _make_code(url: str) -> str:
        """Derive a short code from the URL itself.

        Deterministic on purpose: shortening the same URL twice returns the
        same code, which makes the service idempotent and gives us a clean
        unit test.
        """
        digest = hashlib.sha256(url.encode("utf-8")).digest()
        number = int.from_bytes(digest[:8], "big")
        base = len(_ALPHABET)
        code = ""
        for _ in range(_CODE_LENGTH):
            number, remainder = divmod(number, base)
            code += _ALPHABET[remainder]
        return code

    def shorten(self, url: str) -> str:
        """Return the short code for url, creating one if needed."""
        with self._lock:
            existing = self._url_to_code.get(url)
            if existing is not None:
                return existing

            code = self._make_code(url)
            # Linear probe on the (very unlikely) hash collision between two
            # different URLs. Keeps the invariant: one code -> one URL.
            suffix = 0
            while code in self._code_to_url and self._code_to_url[code] != url:
                suffix += 1
                code = self._make_code(f"{url}#{suffix}")

            self._code_to_url[code] = url
            self._url_to_code[url] = code
            return code

    def resolve(self, code: str) -> Optional[str]:
        """Return the original URL for code, or None if unknown."""
        return self._code_to_url.get(code)

    def count(self) -> int:
        return len(self._code_to_url)

    def clear(self) -> None:
        """Reset the store. Used by tests to isolate cases."""
        with self._lock:
            self._code_to_url.clear()
            self._url_to_code.clear()


store = URLStore()
