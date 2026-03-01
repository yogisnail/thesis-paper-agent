"""
pubmed_scraper.py
-----------------
PubMed scraper using direct HTTP requests (no Biopython).
Uses NCBI Entrez REST API with JSON + MEDLINE format for abstracts.
"""

import time
import requests

BASE_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"
EMAIL    = "yeganeh.karbakhshravari@wur.nl"   


def search_pubmed(
    query: str,
    year_start: int = 2020,
    year_end: int   = 2025,
    max_results: int = 100,
    retry_count: int = 3,
) -> list[dict]:
    """Search PubMed and return list of paper dicts with abstracts."""

    papers = []

    # ── Step 1: get PMIDs ────────────────────────────────────────────────────
    date_filter = f"{year_start}/01/01:{year_end}/12/31[dp]"
    full_query  = f"({query}) AND {date_filter}"

    pmids = []
    for attempt in range(retry_count):
        try:
            r = requests.get(
                f"{BASE_URL}/esearch.fcgi",
                params={
                    "db":      "pubmed",
                    "term":    full_query,
                    "retmax":  max_results,
                    "retmode": "json",
                    "email":   EMAIL,
                },
                timeout=15,
            )
            r.raise_for_status()
            data  = r.json()
            pmids = data.get("esearchresult", {}).get("idlist", [])
            break
        except Exception as e:
            print(f"  esearch attempt {attempt+1}/{retry_count} failed: {e}")
            if attempt < retry_count - 1:
                time.sleep(2 ** attempt)

    if not pmids:
        return papers

    # ── Step 2: fetch metadata (title, authors, year, journal, doi) ──────────
    batch_size = 20
    for i in range(0, len(pmids), batch_size):
        batch = pmids[i : i + batch_size]
        time.sleep(0.4)
        try:
            r = requests.get(
                f"{BASE_URL}/esummary.fcgi",
                params={
                    "db":      "pubmed",
                    "id":      ",".join(batch),
                    "retmode": "json",
                    "email":   EMAIL,
                },
                timeout=20,
            )
            r.raise_for_status()
            result = r.json().get("result", {})
            for pmid in batch:
                rec = result.get(pmid, {})
                if not rec or rec.get("error"):
                    continue
                papers.append(_parse_summary(pmid, rec))
        except Exception as e:
            print(f"  esummary batch warning: {e}")
            continue

    # ── Step 3: fetch abstracts ───────────────────────────────────────────────
    papers = _fetch_abstracts(papers, retry_count)
    return papers


def _parse_summary(pmid: str, rec: dict) -> dict:
    """Parse esummary record into standard paper dict."""
    authors_raw = rec.get("authors", [])
    authors = "; ".join(a.get("name", "") for a in authors_raw if a.get("name"))

    pub_date = rec.get("pubdate", "") or rec.get("epubdate", "")
    year = pub_date[:4] if pub_date else ""

    journal = rec.get("fulljournalname", "") or rec.get("source", "")

    doi = ""
    for art_id in rec.get("articleids", []):
        if art_id.get("idtype") == "doi":
            doi = art_id.get("value", "")
            break

    return {
        "pmid":     pmid,
        "title":    rec.get("title", "").strip(),
        "authors":  authors,
        "year":     year,
        "abstract": "",
        "doi":      doi,
        "journal":  journal,
        "url":      f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/",
        "source":   "pubmed",
    }


def _fetch_abstracts(papers: list[dict], retry_count: int = 3) -> list[dict]:
    """Fetch abstracts via efetch (MEDLINE format) for all papers."""
    pmid_to_paper = {p["pmid"]: p for p in papers if p.get("pmid")}
    pmids = list(pmid_to_paper.keys())

    batch_size = 20
    for i in range(0, len(pmids), batch_size):
        batch = pmids[i : i + batch_size]
        time.sleep(0.4)

        for attempt in range(retry_count):
            try:
                r = requests.get(
                    f"{BASE_URL}/efetch.fcgi",
                    params={
                        "db":      "pubmed",
                        "id":      ",".join(batch),
                        "rettype": "medline",
                        "retmode": "text",
                        "email":   EMAIL,
                    },
                    timeout=30,
                )
                r.raise_for_status()
                _parse_medline_abstracts(r.text, pmid_to_paper)
                break
            except Exception as e:
                print(f"  efetch abstract warning (attempt {attempt+1}): {e}")
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)

    return list(pmid_to_paper.values())


def _parse_medline_abstracts(text: str, pmid_to_paper: dict):
    """
    Parse MEDLINE format and extract abstracts.

    MEDLINE format:
        PMID- 12345678
        AB  - First line of abstract
              continuation line
    """
    current_pmid   = None
    current_field  = None
    abstract_lines = []

    def save_abstract():
        if current_field == "AB" and current_pmid and abstract_lines:
            if current_pmid in pmid_to_paper:
                pmid_to_paper[current_pmid]["abstract"] = " ".join(abstract_lines).strip()

    for line in text.splitlines():
        # Field tag lines: "XXXX- value"  (tag is 1-4 chars, then "- ")
        if len(line) > 6 and line[4] == '-' and not line.startswith(' '):
            save_abstract()
            abstract_lines = []

            tag   = line[:4].strip()
            value = line[6:].strip()

            if tag == "PMID":
                current_pmid  = value
                current_field = "PMID"
            elif tag == "AB":
                current_field  = "AB"
                abstract_lines = [value]
            else:
                current_field = tag

        # Continuation of current field (indented with spaces)
        elif line.startswith("      ") and current_field == "AB":
            abstract_lines.append(line.strip())

    # Save the last record
    save_abstract()
