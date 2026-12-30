import logging
from typing import Any, Callable, Dict, List, Optional
from urllib.parse import parse_qs, unquote, urlparse

from bs4 import BeautifulSoup
from pypdf import PdfReader
from io import BytesIO
from ddgs import DDGS

logger = logging.getLogger(__name__)

SEARCH_URL = "https://html.duckduckgo.com/html/"


def _normalize_url(raw_url: str) -> str:
    if not raw_url:
        return ""

    url = raw_url.strip()

    if url.startswith("//"):
        url = "https:" + url

    parsed = urlparse(url)

    if "duckduckgo.com" in parsed.netloc.lower():
        redirect = parse_qs(parsed.query).get("uddg", [])
        if redirect:
            url = unquote(redirect[0])
            parsed = urlparse(url)

    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return ""

    return url


def _make_result(
    title: str,
    url: str,
    snippet: str = "",
    provider: str = "unknown",
) -> Optional[Dict[str, Any]]:

    clean_url = _normalize_url(url)

    clean_title = " ".join(str(title or "").split())
    clean_snippet = " ".join(str(snippet or "").split())

    if not clean_title or not clean_url:
        return None

    # Reject titles that appear to contain multiple unrelated search results.
    title_lower = clean_title.lower()
    pollution_markers = (
        " | ",
        " - ",
        "2026 ",
        "2025 ",
    )

    if any(marker in clean_title for marker in pollution_markers):
        # A normal title can contain a dash or year, so reject only
        # titles that also contain several unrelated result indicators.
        separators = clean_title.count(" | ") + clean_title.count("...") 
        if separators >= 2 or len(clean_title) > 180:
            logger.warning("Rejected suspicious search title: %s", clean_title[:120])
            return None

    if len(clean_title) > 180:
        clean_title = clean_title[:177].rstrip() + "..."

    domain = urlparse(clean_url).netloc.lower().removeprefix("www.")

    return {
        "title": clean_title,
        "url": clean_url,
        "domain": domain,
        "snippet": clean_snippet,
        "published_date": None,
        "evidence_status": "unverified",
        "search_provider": provider,
    }


def _search_ddgs(topic: str, max_results: int) -> List[Dict[str, Any]]:
    query = f"{topic} facts research latest"
    results = []
    seen = set()

    raw_results = DDGS(timeout=10).text(
        query,
        region="us-en",
        max_results=max_results,
    )

    for item in raw_results or []:
        result = _make_result(
            title=item.get("title", ""),
            url=item.get("href", ""),
            snippet=item.get("body", ""),
            provider="ddgs",
        )

        if result and result["url"] not in seen:
            results.append(result)
            seen.add(result["url"])

    return results


def _search_html(
    topic: str,
    request_fn: Callable,
    max_results: int,
) -> List[Dict[str, Any]]:

    response = request_fn(
        SEARCH_URL,
        params={
            "q": f"{topic} facts research latest",
            "kl": "us-en",
        },
    )

    if response is None:
        return []

    html = response.text

    if "web results are present" not in html.lower():
        logger.warning("HTML search returned no valid results.")
        return []

    soup = BeautifulSoup(html, "html.parser")
    results = []
    seen = set()

    for link in soup.select("a.result__a"):
        container = link.find_parent(class_="result")
        snippet_element = (
            container.select_one(".result__snippet")
            if container else None
        )

        result = _make_result(
            title=link.get_text(" ", strip=True),
            url=link.get("href", ""),
            snippet=(
                snippet_element.get_text(" ", strip=True)
                if snippet_element else ""
            ),
            provider="duckduckgo_html",
        )

        if result and result["url"] not in seen:
            results.append(result)
            seen.add(result["url"])

        if len(results) >= max_results:
            break

    return results


def search_topic_sources(
    topic: str,
    request_fn: Callable,
    max_results: int = 5,
) -> List[Dict[str, Any]]:
    """Discover and combine sources using DDGS and HTML search."""

    if not topic or not topic.strip():
        return []

    limit = max(1, min(max_results, 10))
    candidates = []

    # Primary search provider.
    try:
        ddgs_results = _search_ddgs(topic.strip(), limit)
        candidates.extend(ddgs_results)
        logger.info("DDGS discovered %s sources.", len(ddgs_results))
    except Exception as exc:
        logger.warning("DDGS search failed: %s", type(exc).__name__)

    # HTML search supplements DDGS results.
    try:
        html_results = _search_html(topic.strip(), request_fn, limit)
        candidates.extend(html_results)
        logger.info("HTML search discovered %s sources.", len(html_results))
    except Exception as exc:
        logger.warning("HTML fallback failed: %s", type(exc).__name__)

    # Remove duplicate URLs and limit repeated publishers.
    results = []
    seen_urls = set()
    domain_counts = {}

    for source in candidates:
        url = source.get("url", "")
        domain = source.get("domain", "")

        if not url or url in seen_urls:
            continue

        if domain_counts.get(domain, 0) >= 2:
            continue

        results.append(source)
        seen_urls.add(url)
        domain_counts[domain] = domain_counts.get(domain, 0) + 1

        if len(results) >= limit:
            break

    logger.info(
        "Selected %s unique sources for topic: %s",
        len(results),
        topic,
    )

    return results


def extract_topic_source(
    source: Dict[str, Any],
    request_fn: Callable,
    max_chars: int = 15000,
) -> Dict[str, Any]:
    """Fetch and extract readable research content from a source webpage."""

    result = {
        "source_title": source.get("title", ""),
        "source_url": source.get("url", ""),
        "source_domain": source.get("domain", ""),
        "source_snippet": source.get("snippet", ""),
        "search_provider": source.get("search_provider", "unknown"),
        "evidence_status": source.get("evidence_status", "unverified"),
        "page_title": "",
        "published_date": source.get("published_date"),
        "extracted_text": "",
        "content_length": 0,
        "fetch_status": "not_attempted",
    }

    url = source.get("url", "").strip()

    if not url:
        result["fetch_status"] = "invalid_url"
        return result

    try:
        response = request_fn(url)

        if response is None:
            result["fetch_status"] = "request_failed"
            return result

        # Extract PDF documents separately from HTML webpages.
        content_type = response.headers.get("Content-Type", "").lower()
        is_pdf = (
            url.lower().split("?")[0].endswith(".pdf")
            or "application/pdf" in content_type
            or response.content[:5] == b"%PDF-"
        )

        if is_pdf:
            reader = PdfReader(BytesIO(response.content))

            pdf_parts = []
            for page in reader.pages[:40]:
                page_text = page.extract_text() or ""
                if page_text.strip():
                    pdf_parts.append(page_text.strip())

            extracted_text = "\\n\\n".join(pdf_parts)
            extracted_text = extracted_text[:max(1000, max_chars)]

            result["page_title"] = (
                source.get("title")
                or url.rsplit("/", 1)[-1]
            )
            result["extracted_text"] = extracted_text
            result["content_length"] = len(extracted_text)

            if len(extracted_text) >= 200:
                result["fetch_status"] = "content_extracted"
            else:
                result["fetch_status"] = "insufficient_content"

            return result

        soup = BeautifulSoup(response.text, "html.parser")

        # Extract the page title.
        title_tag = soup.find("meta", property="og:title")
        if not title_tag:
            title_tag = soup.find("h1")
        if not title_tag:
            title_tag = soup.find("title")

        if title_tag:
            result["page_title"] = (
                title_tag.get("content", "")
                if title_tag.name == "meta"
                else title_tag.get_text(" ", strip=True)
            )

        # Extract an explicitly published date when available.
        date_selectors = [
            ("meta", {"property": "article:published_time"}),
            ("meta", {"name": "date"}),
            ("meta", {"name": "pubdate"}),
            ("meta", {"itemprop": "datePublished"}),
        ]

        for tag_name, attrs in date_selectors:
            date_tag = soup.find(tag_name, attrs=attrs)
            if date_tag:
                date_value = date_tag.get("content", "").strip()
                if date_value:
                    result["published_date"] = date_value
                    break

        if not result["published_date"]:
            time_tag = soup.find("time", datetime=True)
            if time_tag:
                result["published_date"] = time_tag.get("datetime")

        # Remove elements that usually contain navigation or irrelevant text.
        for unwanted in soup.select(
            "script, style, noscript, svg, nav, footer, aside, form"
        ):
            unwanted.decompose()

        # Prefer Stanford-style rich-text content or article content.
        content_blocks = soup.select(
            '[class*="RichTextElement_root"]'
        )

        if not content_blocks:
            content_blocks = soup.find_all("article")

        if not content_blocks:
            content_blocks = soup.find_all("main")

        if not content_blocks and soup.body:
            content_blocks = [soup.body]

        extracted_parts = []
        seen_text = set()

        promotional_phrases = (
            "support the ai index",
            "download the report",
            "read the full report",
            "access the public data",
            "read the translation",
            "your support sustains",
            "support our mission",
            "subscribe to our newsletter",
        )

        for block in content_blocks:
            for element in block.find_all(
                ["h1", "h2", "h3", "p", "li", "blockquote"]
            ):
                text_value = element.get_text(" ", strip=True)
                normalized = text_value.lower()

                # Skip chapter-navigation labels and generic chapter summaries.
                if normalized.startswith((
                    "see:",
                    "see chapter",
                    "this chapter ",
                    "a comprehensive overview of ",
                    "an overview of ",
                    "an overview on ",
                    "drawing on global survey data",
                )):
                    continue

                if not text_value or len(text_value) < 40:
                    continue

                if any(
                    phrase in normalized
                    for phrase in promotional_phrases
                ):
                    continue

                if text_value in seen_text:
                    continue

                seen_text.add(text_value)
                extracted_parts.append(text_value)

        extracted_text = "\\n\\n".join(extracted_parts)
        extracted_text = extracted_text[:max(1000, max_chars)]

        result["extracted_text"] = extracted_text
        result["content_length"] = len(extracted_text)

        if len(extracted_text) >= 200:
            result["fetch_status"] = "content_extracted"
        else:
            result["fetch_status"] = "insufficient_content"

        return result

    except Exception as exc:
        logger.warning(
            "Source extraction failed (%s): %s",
            type(exc).__name__,
            url,
        )
        result["fetch_status"] = "extraction_error"
        return result
