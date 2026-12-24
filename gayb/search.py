from __future__ import annotations

from html.parser import HTMLParser
from urllib.parse import parse_qs, quote, urlparse

import requests


class SearchError(RuntimeError):
    pass


class _DuckDuckGoParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.results: list[dict[str, str]] = []
        self._current: dict[str, str] | None = None
        self._field = ""

    def _finish(self):
        if self._current is None:
            return
        url = self._current["url"]
        query = parse_qs(urlparse(url).query)
        self._current["url"] = query.get("uddg", [url])[0]
        self._current["title"] = " ".join(self._current["title"].split())
        self._current["snippet"] = " ".join(self._current["snippet"].split())
        self.results.append(self._current)
        self._current = None
        self._field = ""

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        classes = attributes.get("class", "").split()
        if tag == "a" and "result__a" in classes:
            self._finish()
            self._current = {"title": "", "url": attributes.get("href", ""), "snippet": ""}
            self._field = "title"
        elif self._current is not None and "result__snippet" in classes:
            self._field = "snippet"

    def handle_data(self, data):
        if self._current is not None and self._field:
            self._current[self._field] += data

    def handle_endtag(self, tag):
        if tag == "a" and self._current is not None and self._field == "snippet":
            self._finish()

    def close(self):
        super().close()
        self._finish()


class WebSearch:
    def __init__(self, session=None, timeout: float = 15):
        self.session = session or requests.Session()
        self.timeout = timeout

    def search(self, query: str, max_results: int = 5) -> list[dict[str, str]]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("La recherche est vide.")
        if not 1 <= int(max_results) <= 10:
            raise ValueError("max_results doit être entre 1 et 10.")
        url = f"https://html.duckduckgo.com/html/?q={quote(query.strip())}"
        try:
            response = self.session.get(url, timeout=self.timeout)
            if response.status_code != 200:
                raise SearchError(f"La recherche a renvoyé HTTP {response.status_code}.")
            parser = _DuckDuckGoParser()
            parser.feed(response.text)
            parser.close()
            return parser.results[: int(max_results)]
        except requests.RequestException as exc:
            raise SearchError(f"Recherche Internet impossible : {exc}") from exc
