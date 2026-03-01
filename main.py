#!/usr/bin/env python3
"""
Thesis Paper Scraping Agent - Main Entry Point

Searches PubMed and Google Scholar for papers related to:
- Few-foods diet (FFD) and ADHD
- Microbiota-Gut-Brain axis
- Multi-omics in ADHD research

Outputs:
  output/papers_raw.csv
  output/papers_ranked.csv
  output/papers_ranked.json
  output/top200_report.pdf   <-- auto-generated PDF of top-200 papers
"""

import argparse
import json
import os
import time
from pathlib import Path

import pandas as pd
from tqdm import tqdm

from pubmed_scraper import search_pubmed
from scholar_scraper import search_scholar
from similarity_ranker import rank_by_similarity
from pdf_reporter import generate_pdf          # <-- NEW


# ── Config ────────────────────────────────────────────────────────────────────
OUTPUT_DIR = Path(__file__).parent / "output"

YEAR_START     = 2020
YEAR_END       = 2025
MIN_SIMILARITY = 0.40
TOP_N_PDF      = 200          # top papers to include in the PDF

REFERENCE_ABSTRACT = (
    "Attention-deficit hyperactivity disorder (ADHD) is one of the most "
    "common childhood neuropsychiatric conditions. Studies applying a "
    "few-foods diet (FFD) can lead to behavioural improvements of at least "
    "40% in 50-64% of children with ADHD. This study investigated potential "
    "associations between changes in ADHD symptoms and gut microbiome "
    "composition in children that followed an FFD, using multi-omics data "
    "including metagenomics, metabolomics, transcriptomics and epigenomics. "
    "A significant association between microbiota composition and change in "
    "ADHD symptoms was identified."
)

QUERIES = [
    "few-foods diet ADHD gut microbiome",
    "oligoantigenic diet ADHD microbiota gut brain axis",
    "elimination diet ADHD children microbiome",
    "ADHD diet intervention multi-omics metagenomics",
    "gut microbiota ADHD children behavior",
    "microbiota gut brain axis ADHD",
    "ADHD nutrition intervention gut brain",
    "few foods diet behavior children metagenomics metabolomics",
]


# ── Helpers ───────────────────────────────────────────────────────────────────
def deduplicate_papers(papers: list[dict]) -> list[dict]:
    """Remove duplicates: DOI first, then title+source, then URL."""
    seen, unique = set(), []
    for p in papers:
        doi    = (p.get("doi")    or "").lower().strip()
        title  = (p.get("title")  or "").lower().strip()[:100]
        url    = (p.get("url")    or "").strip()
        source = (p.get("source") or "").strip()
        key    = doi or f"{title}|{source}" or url or str(id(p))
        if key not in seen:
            seen.add(key)
            unique.append(p)
    return unique


def normalize_paper(paper: dict) -> dict:
    """Ensure all expected keys exist with empty-string fallback."""
    keys = ["title", "authors", "year", "abstract", "doi", "journal", "url", "source"]
    out  = {k: str(paper.get(k, "") or "").strip() for k in keys}
    if paper.get("pmid"):
        out["pmid"] = str(paper["pmid"])
    return out


# ── Main pipeline ─────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="Thesis paper scraping agent")
    parser.add_argument("--pubmed-only", action="store_true",
                        help="Skip Google Scholar (avoids IP blocking)")
    parser.add_argument("--top-n", type=int, default=TOP_N_PDF,
                        help=f"Number of papers in the PDF (default {TOP_N_PDF})")
    args = parser.parse_args()

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    all_papers = []

    # ── 1. PubMed ─────────────────────────────────────────────────────────────
    print("\n=== Searching PubMed ===")
    for query in tqdm(QUERIES, desc="PubMed queries"):
        try:
            papers = search_pubmed(query,
                                   year_start=YEAR_START,
                                   year_end=YEAR_END,
                                   max_results=100)
            for p in papers:
                p["source"] = "pubmed"
                all_papers.append(normalize_paper(p))
            time.sleep(1.0)
        except Exception as e:
            print(f"  PubMed query failed: {query} — {e}")

    # ── 2. Google Scholar ─────────────────────────────────────────────────────
    if not args.pubmed_only:
        print("\n=== Searching Google Scholar ===")
        for query in tqdm(QUERIES, desc="Scholar queries"):
            try:
                papers = search_scholar(query,
                                        year_start=YEAR_START,
                                        year_end=YEAR_END,
                                        max_results=30,
                                        delay_seconds=2.5)
                for p in papers:
                    p["source"] = "scholar"
                    all_papers.append(normalize_paper(p))
            except Exception as e:
                print(f"  Scholar query failed: {query} — {e}")
    else:
        print("\n=== Skipping Google Scholar (--pubmed-only) ===")

    # ── 3. Deduplicate ────────────────────────────────────────────────────────
    all_papers = deduplicate_papers(all_papers)
    print(f"\nTotal papers collected (after dedup): {len(all_papers)}")

    # ── 4. Save raw CSV ───────────────────────────────────────────────────────
    if all_papers:
        df_raw = pd.DataFrame(all_papers)
        raw_path = OUTPUT_DIR / "papers_raw.csv"
        df_raw.to_csv(raw_path, index=False, encoding="utf-8")
        print(f"Saved raw papers  -> {raw_path}")

    # ── 5. Similarity ranking ─────────────────────────────────────────────────
    print("\n=== Ranking by similarity ===")
    ranked = rank_by_similarity(all_papers,
                                reference_abstract=REFERENCE_ABSTRACT,
                                min_similarity=MIN_SIMILARITY)
    print(f"Papers with similarity >= {MIN_SIMILARITY}: {len(ranked)}")

    # ── 6. Save ranked CSV + JSON ─────────────────────────────────────────────
    if ranked:
        df_ranked = pd.DataFrame(ranked)
        ranked_csv  = OUTPUT_DIR / "papers_ranked.csv"
        ranked_json = OUTPUT_DIR / "papers_ranked.json"
        df_ranked.to_csv(ranked_csv, index=False, encoding="utf-8")
        with open(ranked_json, "w", encoding="utf-8") as f:
            json.dump(ranked, f, indent=2, ensure_ascii=False)
        print(f"Saved ranked CSV  -> {ranked_csv}")
        print(f"Saved ranked JSON -> {ranked_json}")

    # ── 7. Generate PDF ───────────────────────────────────────────────────────
    print("\n=== Generating PDF report ===")
    pdf_path = OUTPUT_DIR / "top200_report.pdf"
    generate_pdf(
        all_papers    = all_papers,
        ranked_papers = ranked,
        queries       = QUERIES,
        output_path   = pdf_path,
        config        = {
            "year_start":     YEAR_START,
            "year_end":       YEAR_END,
            "min_similarity": MIN_SIMILARITY,
            "top_n":          args.top_n,
        },
    )
    print(f"PDF report        -> {pdf_path}")

    # ── 8. Terminal summary ───────────────────────────────────────────────────
    print("\n" + "=" * 62)
    print("DONE")
    print("=" * 62)
    print(f"  Total collected   : {len(all_papers)}")
    print(f"  After filtering   : {len(ranked)}")
    print(f"  In PDF            : {min(len(ranked), args.top_n)}")
    print(f"  PDF path          : {pdf_path}")
    print()
    print("  Top 10 by similarity:")
    for i, p in enumerate(ranked[:10], 1):
        title = (p.get("title") or "")
        title = title[:65] + "..." if len(title) > 65 else title
        score = p.get("similarity_score", 0)
        print(f"    {i:>2}. [{score:.3f}] {title}")
    print("=" * 62)


if __name__ == "__main__":
    main()
