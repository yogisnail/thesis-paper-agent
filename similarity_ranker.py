"""
Similarity-based ranking using sentence-transformers.
Embeds abstracts and ranks papers by cosine similarity to a reference.
"""

from typing import Optional

import numpy as np
from sentence_transformers import SentenceTransformer
from tqdm import tqdm


# Default model - lightweight and fast
DEFAULT_MODEL = "all-MiniLM-L6-v2"


def rank_by_similarity(
    papers: list[dict],
    reference_abstract: str,
    model_name: str = DEFAULT_MODEL,
    min_similarity: float = 0.40,
    batch_size: int = 32,
) -> list[dict]:
    """
    Rank papers by semantic similarity of their abstracts to a reference.

    Args:
        papers: List of paper dicts (must have 'abstract' key)
        reference_abstract: Reference text to compare against
        model_name: Sentence transformer model name
        min_similarity: Minimum cosine similarity to keep (default 0.40)
        batch_size: Batch size for encoding

    Returns:
        List of papers with 'similarity_score' added, sorted descending, filtered
    """
    if not papers:
        return []

    # Load model
    model = SentenceTransformer(model_name)

    # Prepare texts - use abstract or title+abstract fallback
    texts = []
    for p in papers:
        abstract = p.get("abstract", "") or ""
        if not abstract:
            abstract = p.get("title", "") or ""
        texts.append(abstract.strip() or "(no text)")

    # Encode in batches
    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=len(papers) > 10,
        convert_to_numpy=True,
    )

    # Encode reference
    ref_embedding = model.encode([reference_abstract], convert_to_numpy=True)[0]

    # Cosine similarity
    embeddings_norm = embeddings / (np.linalg.norm(embeddings, axis=1, keepdims=True) + 1e-9)
    ref_norm = ref_embedding / (np.linalg.norm(ref_embedding) + 1e-9)
    similarities = np.dot(embeddings_norm, ref_norm)

    # Add scores and filter
    scored = []
    for i, paper in enumerate(papers):
        score = float(similarities[i])
        if score >= min_similarity:
            paper_copy = paper.copy()
            paper_copy["similarity_score"] = round(score, 4)
            scored.append(paper_copy)

    # Sort by similarity descending
    scored.sort(key=lambda x: x["similarity_score"], reverse=True)

    return scored
