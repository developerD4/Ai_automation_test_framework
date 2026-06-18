"""
Agent 2 helper — local embedding-based test spec deduplication (FR-3).
Uses sentence-transformers running entirely offline — zero API cost, zero quota risk.

First run downloads the model (~80 MB). Subsequent runs use the local cache.
Model: all-MiniLM-L6-v2 — small, fast, good semantic similarity for English text.

Falls back to simple Jaccard similarity if sentence-transformers is not installed,
so the pipeline still works without the ML dependency installed.
"""
import logging
from pathlib import Path
from typing import Optional

import yaml

logger = logging.getLogger(__name__)

_SIMILARITY_THRESHOLD = 0.92  # specs above this cosine score are near-duplicates


def _spec_to_text(spec: dict) -> str:
    """Convert a spec dict to a single string for embedding."""
    parts = [
        spec.get("title", ""),
        spec.get("description", ""),
        " ".join(str(s) for s in spec.get("steps", [])),
        spec.get("expected_result", ""),
        spec.get("module", ""),
    ]
    return " ".join(p for p in parts if p).lower()


def _embed_sentence_transformers(texts: list[str]):
    from sentence_transformers import SentenceTransformer
    model = SentenceTransformer("all-MiniLM-L6-v2")
    return model.encode(texts, convert_to_numpy=True)


def _jaccard_similarity(a: str, b: str) -> float:
    """Fallback similarity: token overlap."""
    set_a = set(a.split())
    set_b = set(b.split())
    if not set_a and not set_b:
        return 1.0
    return len(set_a & set_b) / len(set_a | set_b)


def find_duplicates(
    specs: list[dict],
    threshold: float = _SIMILARITY_THRESHOLD,
) -> list[tuple[str, str, float]]:
    """
    Compare all spec pairs and return triples of (id_a, id_b, similarity_score)
    for pairs above the threshold.
    """
    texts = [_spec_to_text(s) for s in specs]
    ids = [s.get("id", f"spec_{i}") for i, s in enumerate(specs)]

    try:
        embeddings = _embed_sentence_transformers(texts)
        from sklearn.metrics.pairwise import cosine_similarity
        import numpy as np
        sim_matrix = cosine_similarity(embeddings)
        use_embeddings = True
    except ImportError:
        logger.warning(
            "[DEDUP] sentence-transformers or scikit-learn not installed. "
            "Falling back to Jaccard similarity. Install them for better results: "
            "pip install sentence-transformers scikit-learn"
        )
        use_embeddings = False

    duplicates = []
    for i in range(len(specs)):
        for j in range(i + 1, len(specs)):
            if use_embeddings:
                score = float(sim_matrix[i][j])
            else:
                score = _jaccard_similarity(texts[i], texts[j])
            if score >= threshold:
                duplicates.append((ids[i], ids[j], round(score, 4)))

    return duplicates


def deduplicate_specs(specs: list[dict], threshold: float = _SIMILARITY_THRESHOLD) -> dict:
    """
    Return a dict with:
      unique    — list of specs to keep (one from each duplicate cluster)
      duplicates— list of (id_a, id_b, score) pairs flagged as near-duplicates
      removed   — list of spec IDs that were deduplicated away
    """
    duplicates = find_duplicates(specs, threshold)
    removed_ids: set[str] = set()

    for id_a, id_b, score in duplicates:
        if id_a not in removed_ids:
            removed_ids.add(id_b)
            logger.info("[DEDUP] Flagging '%s' as duplicate of '%s' (score=%.4f)", id_b, id_a, score)

    unique = [s for s in specs if s.get("id") not in removed_ids]

    return {
        "unique": unique,
        "duplicates": duplicates,
        "removed": list(removed_ids),
    }


def dedup_specs_dir(specs_dir: str | Path, threshold: float = _SIMILARITY_THRESHOLD) -> dict:
    """
    Load all YAML specs from a directory, deduplicate, and return the result dict.
    Does NOT write changes back — caller decides what to do with 'removed'.
    """
    specs_dir = Path(specs_dir)
    all_specs = []
    for yaml_file in sorted(specs_dir.glob("*.yaml")):
        for spec in yaml.safe_load_all(yaml_file.read_text(encoding="utf-8")):
            if spec and isinstance(spec, dict) and "id" in spec:
                all_specs.append(spec)

    result = deduplicate_specs(all_specs, threshold)
    logger.info(
        "[DEDUP] %d total specs → %d unique, %d duplicate pairs, %d removed",
        len(all_specs), len(result["unique"]),
        len(result["duplicates"]), len(result["removed"]),
    )
    return result
