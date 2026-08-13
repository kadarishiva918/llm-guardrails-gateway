"""
RAG (Retrieval-Augmented Generation) service for policy search.

Responsibilities:
  1. embed_policy()  — chunk a policy's YAML into rules, embed each chunk
                       with sentence-transformers, store in policy_embeddings.
  2. search_policies() — cosine similarity search via pgvector <=> operator
                         to find the most relevant policy rules for a prompt.

Embedding model: all-MiniLM-L6-v2 (384-dim), loaded lazily on first use.
Falls back to JSONB cosine distance if pgvector is unavailable.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional
import uuid

import numpy as np
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Policy, PolicyEmbedding

logger = logging.getLogger(__name__)

# ── Lazy embedding model singleton ────────────────────────────────────────────

_model = None
_model_name = "all-MiniLM-L6-v2"


def _get_embedding_model():
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            logger.info("Loading embedding model: %s", _model_name)
            _model = SentenceTransformer(_model_name)
            logger.info("Embedding model loaded successfully.")
        except ImportError:
            logger.error(
                "sentence-transformers not installed. "
                "Run: pip install sentence-transformers"
            )
            raise
    return _model


def _embed_text(text_input: str) -> List[float]:
    """Return a 384-dim embedding vector for the given text."""
    model = _get_embedding_model()
    vector = model.encode(text_input, normalize_embeddings=True)
    return vector.tolist()


# ── Policy chunking ───────────────────────────────────────────────────────────

def _chunk_policy_yaml(yaml_content: str) -> List[Dict[str, str]]:
    """
    Parse YAML content into meaningful chunks for embedding.

    Strategy:
      - Each top-level key becomes a chunk header.
      - List items under a key become individual sub-chunks.
      - Short chunks (<20 chars) are merged with their parent header.

    Returns list of {"text": ..., "type": "rule"|"metadata"} dicts.
    """
    chunks: List[Dict[str, str]] = []
    current_key: Optional[str] = None
    current_lines: List[str] = []

    def _flush():
        if current_key and current_lines:
            combined = f"{current_key}: {' | '.join(l.strip() for l in current_lines if l.strip())}"
            if len(combined) > 20:
                chunks.append({"text": combined, "type": "rule"})

    for line in yaml_content.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if not line.startswith(" ") and ":" in stripped:
            _flush()
            current_key = stripped.split(":")[0]
            # Inline value
            inline = stripped.split(":", 1)[1].strip()
            if inline and not inline.startswith("["):
                current_lines = [inline]
            else:
                current_lines = []
        elif stripped.startswith("- "):
            current_lines.append(stripped[2:])

    _flush()

    if not chunks:
        # Fallback: treat whole YAML as one chunk
        chunks = [{"text": yaml_content[:1000], "type": "metadata"}]

    return chunks


# ── Public API ────────────────────────────────────────────────────────────────

async def embed_policy(policy: Policy, db: AsyncSession) -> int:
    """
    Generate and store embeddings for all rule chunks of a policy.

    Deletes existing embeddings for this policy first (re-embed on update).
    Returns the number of chunks embedded.
    """
    # Delete existing embeddings
    existing = await db.execute(
        select(PolicyEmbedding).where(PolicyEmbedding.policy_id == policy.id)
    )
    for emb in existing.scalars().all():
        await db.delete(emb)

    chunks = _chunk_policy_yaml(policy.yaml_content)
    embedded_count = 0

    for chunk in chunks:
        try:
            vector = _embed_text(chunk["text"])
        except Exception as exc:  # noqa: BLE001
            logger.warning("Failed to embed chunk for policy %s: %s", policy.slug, exc)
            continue

        embedding = PolicyEmbedding(
            policy_id=policy.id,
            chunk_text=chunk["text"],
            chunk_type=chunk["type"],
            embedding_json=vector,
        )
        db.add(embedding)
        embedded_count += 1

    logger.info(
        "Embedded %d chunks for policy %s v%d",
        embedded_count, policy.slug, policy.version,
    )
    return embedded_count


async def search_policies(
    query: str,
    db: AsyncSession,
    top_k: int = 5,
    policy_slug: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Semantic search over policy embeddings using cosine similarity.

    Args:
        query:       The user prompt or search text.
        db:          Async database session.
        top_k:       Number of top results to return.
        policy_slug: If provided, restricts search to this policy.

    Returns:
        List of dicts: {"chunk_text", "chunk_type", "policy_id",
                        "policy_slug", "similarity"}.
    """
    try:
        query_vector = _embed_text(query)
    except Exception as exc:  # noqa: BLE001
        logger.error("Failed to embed search query: %s", exc)
        return []

    query_vec_str = "[" + ",".join(str(v) for v in query_vector) + "]"

    # Try pgvector cosine distance first
    try:
        slug_filter = ""
        params: Dict[str, Any] = {
            "query_vec": query_vec_str,
            "top_k": top_k,
        }
        if policy_slug:
            slug_filter = "AND p.slug = :policy_slug"
            params["policy_slug"] = policy_slug

        sql = text(f"""
            SELECT
                pe.chunk_text,
                pe.chunk_type,
                pe.policy_id,
                p.slug AS policy_slug,
                p.name AS policy_name,
                1 - (pe.embedding <=> :query_vec::vector) AS similarity
            FROM policy_embeddings pe
            JOIN policies p ON p.id = pe.policy_id
            WHERE pe.embedding IS NOT NULL
            {slug_filter}
            ORDER BY pe.embedding <=> :query_vec::vector
            LIMIT :top_k
        """)

        result = await db.execute(sql, params)
        rows = result.fetchall()
        return [
            {
                "chunk_text": r.chunk_text,
                "chunk_type": r.chunk_type,
                "policy_id": str(r.policy_id),
                "policy_slug": r.policy_slug,
                "policy_name": r.policy_name,
                "similarity": float(r.similarity),
            }
            for r in rows
        ]

    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "pgvector search failed (%s), falling back to JSONB cosine similarity.", exc
        )
        return await _search_jsonb_fallback(query_vector, db, top_k, policy_slug)


async def _search_jsonb_fallback(
    query_vector: List[float],
    db: AsyncSession,
    top_k: int,
    policy_slug: Optional[str],
) -> List[Dict[str, Any]]:
    """
    Fallback cosine similarity using stored JSONB embeddings (no pgvector).
    Slower but works on plain PostgreSQL.
    """
    q = select(PolicyEmbedding, Policy).join(
        Policy, PolicyEmbedding.policy_id == Policy.id
    ).where(PolicyEmbedding.embedding_json.is_not(None))

    if policy_slug:
        q = q.where(Policy.slug == policy_slug)

    result = await db.execute(q)
    rows = result.all()

    query_arr = np.array(query_vector, dtype=np.float32)
    scored = []
    for emb, policy in rows:
        if emb.embedding_json is None:
            continue
        vec = np.array(emb.embedding_json, dtype=np.float32)
        norm = np.linalg.norm(vec)
        if norm == 0:
            continue
        similarity = float(np.dot(query_arr, vec) / (np.linalg.norm(query_arr) * norm))
        scored.append({
            "chunk_text": emb.chunk_text,
            "chunk_type": emb.chunk_type,
            "policy_id": str(emb.policy_id),
            "policy_slug": policy.slug,
            "policy_name": policy.name,
            "similarity": similarity,
        })

    scored.sort(key=lambda x: x["similarity"], reverse=True)
    return scored[:top_k]
