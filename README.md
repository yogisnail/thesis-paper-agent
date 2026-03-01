# Thesis Paper Scraping Agent

A Python-based agent for collecting academic papers related to the BRAIN study: few-foods diet (FFD), ADHD, and the Microbiota-Gut-Brain (MGB) axis.

## Setup

```bash
cd thesis_paper_agent
pip install -r requirements.txt
```

**Note:** First run will download the sentence-transformers model (~90MB). For faster install without CUDA: `pip install torch --index-url https://download.pytorch.org/whl/cpu` before other deps.

## Usage

```bash
python main.py
```

Options:
- `--pubmed-only` — Skip Google Scholar (use if Scholar rate-limits)

## Output

- `output/papers_raw.csv` — All collected papers (deduplicated)
- `output/papers_ranked.csv` — Papers with similarity > 0.40, sorted by score
- `output/papers_ranked.json` — Same as above in JSON

## Project Structure

```
thesis_paper_agent/
├── main.py              # Orchestrator
├── pubmed_scraper.py    # PubMed via Entrez API
├── scholar_scraper.py   # Google Scholar via scholarly
├── similarity_ranker.py # Sentence-transformers ranking
├── requirements.txt
├── README.md
└── output/
```

## NCBI Requirement

Set your email for polite Entrez usage: edit `Entrez.email` in `pubmed_scraper.py`.
