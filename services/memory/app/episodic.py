"""Episodic memory: vector store of past conversation chunks."""
import os
import uuid
from typing import List, Dict, Any
import chromadb
from chromadb.utils import embedding_functions

CHROMA_PATH = os.getenv("CHROMA_PATH", "/data/chroma")
EMBED_MODEL = os.getenv("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2")

_client = chromadb.PersistentClient(path=CHROMA_PATH)
_embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)


def _coll(user_id: str):
    return _client.get_or_create_collection(
        name=f"episodic_{user_id}",
        embedding_function=_embed_fn,
        metadata={"hnsw:space": "cosine"},
    )


def add_episode(user_id: str, session_id: str, text: str, role: str) -> str:
    """Store a single message chunk. Called after every turn."""
    eid = str(uuid.uuid4())
    _coll(user_id).add(
        ids=[eid],
        documents=[text],
        metadatas=[{"session_id": session_id, "role": role}],
    )
    return eid


def recall(user_id: str, query: str, top_k: int = 4, exclude_session: str | None = None) -> List[Dict[str, Any]]:
    """Retrieve top-k relevant past episodes (excluding current session)."""
    coll = _coll(user_id)
    if coll.count() == 0:
        return []
    where = {"session_id": {"$ne": exclude_session}} if exclude_session else None
    res = coll.query(query_texts=[query], n_results=top_k, where=where)
    docs = res.get("documents", [[]])[0]
    metas = res.get("metadatas", [[]])[0]
    dists = res.get("distances", [[]])[0]
    return [
        {"text": d, "session_id": m["session_id"], "role": m["role"], "score": 1 - dist}
        for d, m, dist in zip(docs, metas, dists)
    ]