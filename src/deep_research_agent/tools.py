"""Web search, plus the filters that decide which results are worth reading."""

from urllib.parse import urlparse

from tavily import TavilyClient

MIN_CHARS = 200
MAX_PER_DOMAIN = 2


def search(query: str) -> list[dict]:
    """Search the web. Returns [{url, title, text}] with junk results removed."""
    response = TavilyClient().search(query, max_results=5, include_raw_content="markdown")
    return filter_results(response["results"])


def filter_results(results: list[dict]) -> list[dict]:
    """Drop near-empty pages and keep at most 2 results per domain."""
    kept, per_domain = [], {}
    for r in results:
        # content = the excerpts that match the query; raw_content = the page itself.
        text = "\n\n".join(filter(None, [r.get("content"), r.get("raw_content")])).strip()
        domain = urlparse(r["url"]).netloc.removeprefix("www.")
        if len(text) < MIN_CHARS or per_domain.get(domain, 0) >= MAX_PER_DOMAIN:
            continue
        per_domain[domain] = per_domain.get(domain, 0) + 1
        kept.append({"url": r["url"], "title": r.get("title") or r["url"], "text": text})
    return kept
