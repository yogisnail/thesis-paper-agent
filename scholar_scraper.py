"""
Google Scholar scraper using the scholarly library.
Searches for papers with rate limiting and error handling.
"""

import re
import time
from typing import Optional

from scholarly import scholarly
from tqdm import tqdm


def search_scholar(
    query: str,
    year_start: int = 2020,
    year_end: int = 2025,
    max_results: int = 50,
    retry_count: int = 3,
    delay_seconds: float = 2.0,
) -> list[dict]:
    """
    Search Google Scholar for papers matching the query within the year range.

    Args:
        query: Search query string
        year_start: Start year (inclusive)
        year_end: End year (inclusive)
        max_results: Maximum number of results to fetch
        retry_count: Number of retries on failure
        delay_seconds: Delay between requests to avoid rate limiting

    Returns:
        List of paper dicts with keys: title, authors, year, abstract, doi, journal, url, source
    """
    papers = []
    scholarly.set_retries(retry_count)
    scholarly.set_timeout(15)

    for attempt in range(retry_count):
        try:
            time.sleep(delay_seconds)

            search_query = scholarly.search_pubs(
                query,
                year_low=year_start,
                year_high=year_end,
                patents=False,
                citations=True,
                sort_by="relevance",
            )

            count = 0
            for pub in search_query:
                if count >= max_results:
                    break

                try:
                    paper = _parse_scholar_publication(pub)
                    if paper and paper.get("title"):
                        papers.append(paper)
                        count += 1
                except Exception as e:
                    print(f"  Scholar parse warning: {e}")
                    continue

                time.sleep(delay_seconds)

            return papers

        except Exception as e:
            print(f"  Scholar search attempt {attempt + 1}/{retry_count} failed: {e}")
            if attempt < retry_count - 1:
                time.sleep(5 * (attempt + 1))
            else:
                print("  Scholar search skipped after retries (may be rate-limited)")
                return papers

    return papers


def _parse_scholar_publication(pub) -> Optional[dict]:
    """Parse a scholarly Publication object into our standard paper format."""
    try:
        # Handle both dict-like and object-like access
        def get_attr(obj, key, default=""):
            if hasattr(obj, "get") and callable(obj.get):
                return obj.get(key, default)
            return getattr(obj, key, default)

        bib = get_attr(pub, "bib", {})
        if isinstance(bib, dict):
            title = bib.get("title", "")
            authors_list = bib.get("author", [])
            year = str(bib.get("pub_year", ""))
            abstract = bib.get("abstract", "")
            venue = bib.get("venue", "")
        else:
            title = get_attr(bib, "title", "")
            authors_list = get_attr(bib, "author", [])
            year = str(get_attr(bib, "pub_year", ""))
            abstract = get_attr(bib, "abstract", "")
            venue = get_attr(bib, "venue", "")

        # Authors
        if isinstance(authors_list, list):
            authors_str = "; ".join(str(a) for a in authors_list)
        else:
            authors_str = str(authors_list) if authors_list else ""

        # Filter by year if not already filtered by API
        if year and not (2020 <= int(year) <= 2025):
            try:
                if not (2020 <= int(year) <= 2025):
                    return None
            except (ValueError, TypeError):
                pass

        # URL
        url = get_attr(pub, "pub_url", "") or get_attr(pub, "eprint_url", "")
        if not url and hasattr(pub, "url_scholarbib"):
            url = f"https://scholar.google.com{get_attr(pub, 'url_scholarbib', '')}"

        # DOI - extract from abstract or URL if present
        doi = _extract_doi_from_text(abstract) or _extract_doi_from_text(str(url))

        return {
            "title": str(title).strip() if title else "",
            "authors": authors_str.strip(),
            "year": str(year).strip() if year else "",
            "abstract": str(abstract).strip() if abstract else "",
            "doi": doi,
            "journal": str(venue).strip() if venue else "",
            "url": str(url).strip() if url else "",
            "source": "scholar",
        }

    except Exception as e:
        print(f"  Scholar parse error: {e}")
        return None


def _extract_doi_from_text(text: str) -> str:
    """Extract DOI from text using common patterns."""
    if not text:
        return ""
    # DOI pattern: 10.xxxx/yyyy
    match = re.search(r"10\.\d{4,}/[^\s]+", text)
    return match.group(0).rstrip(".,;:)") if match else ""
