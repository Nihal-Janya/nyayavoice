"""Qdrant-backed semantic vector retrieval for Indian statutory provisions.

Indexes `backend/legal_corpus.json` into an embedded Qdrant collection
(`nyayavoice_statutes`) with a dual 384-dim embedding engine:
- Primary: `fastembed` (`BAAI/bge-small-en-v1.5`) when available and not in
  `MOCK_ASR=1` / `VECTOR_EMBEDDER=tfidf` mode.
- Fallback: Deterministic signed feature-hashing dense embeddings (384-dim
  via NumPy) over IDF-weighted word/bigram/char n-grams so offline runs and
  tests execute in milliseconds with zero external downloads.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import re
import threading
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

logger = logging.getLogger(__name__)

COLLECTION_NAME = "nyayavoice_statutes"
EMBEDDING_DIM = 384
DEFAULT_CORPUS_PATH = Path(__file__).resolve().parent / "legal_corpus.json"
DEFAULT_STORAGE_DIR = Path(__file__).resolve().parents[1] / "storage" / "qdrant"
FASTEMBED_MODEL = "BAAI/bge-small-en-v1.5"

_STOP_WORDS = frozenset(
    {
        "a",
        "an",
        "the",
        "is",
        "are",
        "was",
        "were",
        "be",
        "been",
        "being",
        "have",
        "has",
        "had",
        "do",
        "does",
        "did",
        "will",
        "would",
        "shall",
        "should",
        "can",
        "could",
        "may",
        "might",
        "must",
        "to",
        "of",
        "in",
        "on",
        "at",
        "by",
        "for",
        "with",
        "about",
        "against",
        "between",
        "into",
        "through",
        "during",
        "before",
        "after",
        "above",
        "below",
        "from",
        "up",
        "down",
        "out",
        "off",
        "over",
        "under",
        "again",
        "further",
        "then",
        "once",
        "here",
        "there",
        "when",
        "where",
        "why",
        "how",
        "all",
        "any",
        "both",
        "each",
        "few",
        "more",
        "most",
        "other",
        "some",
        "such",
        "no",
        "nor",
        "not",
        "only",
        "own",
        "same",
        "so",
        "than",
        "too",
        "very",
        "and",
        "but",
        "if",
        "or",
        "because",
        "as",
        "until",
        "while",
        "i",
        "me",
        "my",
        "myself",
        "we",
        "our",
        "you",
        "your",
        "he",
        "him",
        "his",
        "she",
        "her",
        "it",
        "its",
        "they",
        "them",
        "their",
        "this",
        "that",
        "these",
        "those",
        "who",
        "whom",
        "which",
        "what",
        "want",
        "file",
        "report",
        "reporting",
        "complaint",
        "incident",
        "person",
        "someone",
        "near",
    }
)

_PROCEDURAL_HINT_RE = re.compile(
    r"\b("
    r"72\s*h(our)?s?|three\s+days?|signature\s+window|draft\s+unsigned|"
    r"14\s*d(ay)?s?|preliminary\s+enquiry|dsp\s+approv|prima\s+facie|"
    r"sho\s+refus|refused\s+to\s+register|superintendent\s+of\s+police|escalat|"
    r"confidential|publication|rusticat|expulsion\s+from\s+hostel|"
    r"inquiry\s+report|60\s*days?|10\s*days?|90\s*days?|icc\s+inquiry|"
    r"head\s+of\s+institution|proviso|woman\s+police\s+officer"
    r")\b",
    flags=re.IGNORECASE,
)

_TOKEN_RE = re.compile(r"[a-z0-9]+", flags=re.IGNORECASE)


@dataclass(frozen=True)
class StatuteMatch:
    """Retrieved statutory provision with legacy IPC mapping and metadata."""

    code: str
    legacy_ipc: str | None
    title: str
    track: str
    summary: str
    punishment: str
    cognizable: bool
    bailable: bool
    prelim_enquiry_eligible: bool
    woman_officer_required: bool
    score: float


def _tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens minus very common stop words."""
    return [
        tok
        for tok in _TOKEN_RE.findall((text or "").lower())
        if len(tok) > 1 and tok not in _STOP_WORDS
    ]


def _extract_features(text: str, weight: float = 1.0) -> list[tuple[str, float]]:
    """Build word, bigram, and char 4-gram features for deterministic hashing."""
    tokens = _tokenize(text)
    feats: list[tuple[str, float]] = []
    for tok in tokens:
        feats.append((f"w:{tok}", 1.5 * weight))
        if len(tok) >= 5:
            # Light prefix stem for morphological robustness (snatched/snatching, stalked/stalking)
            feats.append((f"s:{tok[:5]}", 0.9 * weight))
        if len(tok) >= 4:
            for i in range(0, len(tok) - 3):
                feats.append((f"c:{tok[i:i+4]}", 0.25 * weight))
    for i in range(len(tokens) - 1):
        feats.append((f"b:{tokens[i]}_{tokens[i+1]}", 1.8 * weight))
    return feats


def _hash_feature(feature: str, dim: int = EMBEDDING_DIM) -> tuple[int, float]:
    """Deterministic cross-platform feature hash -> (bucket_index, sign)."""
    digest = hashlib.blake2b(feature.encode("utf-8"), digest_size=8).digest()
    val = int.from_bytes(digest, "little", signed=False)
    bucket = val % dim
    sign = 1.0 if ((val >> 32) & 1) == 0 else -1.0
    return bucket, sign


class _HashedTfIdfEmbedder:
    """Offline deterministic 384-dim dense embedder using IDF-weighted hashing."""

    name = "hashed-tfidf-384"

    def __init__(self, entries: list[dict[str, Any]], dim: int = EMBEDDING_DIM) -> None:
        self.dim = dim
        self._idf: dict[str, float] = {}
        self._default_idf = 1.0
        self._fit(entries)

    def _fit(self, entries: list[dict[str, Any]]) -> None:
        n_docs = max(1, len(entries))
        df: dict[str, int] = {}
        for entry in entries:
            doc_text = _compose_index_text(entry)
            seen = {feat for feat, _ in _extract_features(doc_text)}
            for feat in seen:
                df[feat] = df.get(feat, 0) + 1
        for feat, count in df.items():
            self._idf[feat] = math.log((n_docs + 1.0) / (count + 1.0)) + 1.0
        self._default_idf = math.log((n_docs + 1.0) / 1.0) + 1.0

    def _encode_weighted_features(self, weighted_feats: list[tuple[str, float]]) -> np.ndarray:
        vec = np.zeros(self.dim, dtype=np.float32)
        for feat, base_w in weighted_feats:
            idf = self._idf.get(feat, self._default_idf * 0.5)
            idx, sign = _hash_feature(feat, self.dim)
            vec[idx] += sign * base_w * idf
        norm = float(np.linalg.norm(vec))
        if norm > 1e-12:
            vec /= norm
        return vec

    def embed_document(self, entry: dict[str, Any]) -> list[float]:
        feats: list[tuple[str, float]] = []
        feats.extend(_extract_features(entry.get("code", ""), weight=1.4))
        feats.extend(_extract_features(entry.get("legacy_ipc") or "", weight=1.2))
        feats.extend(_extract_features(entry.get("title", ""), weight=2.4))
        for kw in entry.get("keywords", []):
            feats.extend(_extract_features(str(kw), weight=2.2))
        for ex in entry.get("examples", []):
            feats.extend(_extract_features(str(ex), weight=1.3))
        feats.extend(_extract_features(entry.get("summary", ""), weight=0.9))
        return self._encode_weighted_features(feats).tolist()

    def embed_query(self, text: str) -> list[float]:
        return self._encode_weighted_features(_extract_features(text, weight=1.5)).tolist()


class _FastEmbedWrapper:
    """Wrapper around `fastembed.TextEmbedding` (`BAAI/bge-small-en-v1.5`)."""

    name = f"fastembed:{FASTEMBED_MODEL}"

    def __init__(self, model_name: str = FASTEMBED_MODEL) -> None:
        from fastembed import TextEmbedding

        self._model = TextEmbedding(model_name=model_name)

    def embed_documents_batch(self, texts: list[str]) -> list[list[float]]:
        vectors = list(self._model.embed(texts))
        return [np.asarray(v, dtype=np.float32).tolist() for v in vectors]

    def embed_query(self, text: str) -> list[float]:
        vectors = list(self._model.embed([text]))
        return np.asarray(vectors[0], dtype=np.float32).tolist()


def _compose_index_text(entry: dict[str, Any]) -> str:
    """Compose rich searchable text for a corpus entry."""
    parts = [
        str(entry.get("code", "")),
        f"Legacy: {entry.get('legacy_ipc')}" if entry.get("legacy_ipc") else "",
        str(entry.get("title", "")),
        str(entry.get("summary", "")),
        " ".join(str(k) for k in entry.get("keywords", [])),
        " ".join(str(e) for e in entry.get("examples", [])),
    ]
    return " | ".join(p for p in parts if p)


def _point_id(entry_id: str) -> str:
    """Stable UUID5 point ID from corpus entry ID."""
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"nyayavoice-statute:{entry_id}"))


def _keyword_overlap_score(query_text: str, entry: dict[str, Any]) -> float:
    """Compute a bounded [0.0, 1.0] lexical phrase/keyword overlap signal."""
    q_lower = (query_text or "").strip().lower()
    if not q_lower:
        return 0.0

    best = 0.0
    q_tokens = set(_tokenize(q_lower))
    q_stems = {t[:5] for t in q_tokens if len(t) >= 5}

    # Exact phrase matches against curated keywords score highest
    for raw_kw in entry.get("keywords", []):
        kw = str(raw_kw).strip().lower()
        if not kw:
            continue
        if " " in kw or "-" in kw:
            if kw in q_lower:
                # Longer specific phrases earn stronger confidence
                phrase_score = min(0.95, 0.72 + 0.05 * len(kw.split()))
                if phrase_score > best:
                    best = phrase_score
        else:
            if re.search(r"\b" + re.escape(kw) + r"\b", q_lower):
                if 0.66 > best:
                    best = 0.66
            elif len(kw) >= 5 and kw[:5] in q_stems:
                if 0.56 > best:
                    best = 0.56

    # Check title token coverage as secondary signal
    title_tokens = set(_tokenize(str(entry.get("title", ""))))
    if title_tokens and q_tokens:
        overlap = len(title_tokens & q_tokens)
        if overlap > 0:
            title_ratio = overlap / max(1, min(len(title_tokens), 4))
            title_score = min(0.75, 0.35 + 0.35 * title_ratio)
            if title_score > best:
                best = title_score

    # Check explicit section citation match (e.g. "BNS 304", "IPC 420", "Sec. 78")
    code_nums = re.findall(r"\b\d{2,3}\b", f"{entry.get('code', '')} {entry.get('legacy_ipc', '')}")
    for num in code_nums:
        if re.search(r"\b(?:sec\.?|section|bns|ipc|bnss|posh|reg\.?)\s*" + re.escape(num) + r"\b", q_lower):
            best = max(best, 0.90)

    return min(1.0, best)


def _should_use_in_memory() -> bool:
    return (
        os.getenv("MOCK_ASR") == "1"
        or bool(os.getenv("PYTEST_CURRENT_TEST"))
        or os.getenv("QDRANT_IN_MEMORY") == "1"
    )


def _should_try_fastembed() -> bool:
    if os.getenv("MOCK_ASR") == "1":
        return False
    if os.getenv("VECTOR_EMBEDDER", "").strip().lower() == "tfidf":
        return False
    if os.getenv("PYTEST_CURRENT_TEST"):
        # Avoid multi-second model downloads during pytest unless explicitly opted in
        return os.getenv("VECTOR_EMBEDDER", "").strip().lower() == "fastembed"
    return True


def _compute_corpus_hash(corpus_bytes: bytes, embedder_name: str) -> str:
    h = hashlib.sha256()
    h.update(embedder_name.encode("utf-8"))
    h.update(b"|")
    h.update(corpus_bytes)
    return h.hexdigest()


class LegalVectorStore:
    """Embedded Qdrant vector store indexing BNS/BNSS/POSH/UGC statutes."""

    def __init__(
        self,
        corpus_path: str | Path | None = None,
        collection_name: str = COLLECTION_NAME,
        storage_dir: str | Path | None = None,
    ) -> None:
        self.corpus_path = Path(corpus_path) if corpus_path is not None else DEFAULT_CORPUS_PATH
        self.collection_name = collection_name
        self.storage_dir = Path(storage_dir) if storage_dir is not None else DEFAULT_STORAGE_DIR
        self._entries: list[dict[str, Any]] = []
        self._entries_by_id: dict[str, dict[str, Any]] = {}
        self._embedder: _FastEmbedWrapper | _HashedTfIdfEmbedder | None = None
        self.embedder_name: str = "uninitialized"
        self.storage_mode: str = "uninitialized"
        self._client: Any = None
        self._lock = threading.Lock()
        self._load_and_index()

    def _init_client(self) -> Any:
        from qdrant_client import QdrantClient

        qdrant_url = os.getenv("QDRANT_URL", "").strip()
        qdrant_api_key = os.getenv("QDRANT_API_KEY", "").strip() or None
        if qdrant_url:
            self.storage_mode = "remote"
            return QdrantClient(url=qdrant_url, api_key=qdrant_api_key, timeout=5.0)

        if _should_use_in_memory():
            self.storage_mode = "memory"
            return QdrantClient(":memory:")

        try:
            self.storage_dir.mkdir(parents=True, exist_ok=True)
            client = QdrantClient(path=str(self.storage_dir))
            self.storage_mode = f"local:{self.storage_dir}"
            return client
        except Exception as exc:
            logger.warning(
                "Qdrant local storage at %s unavailable (%s); falling back to :memory:",
                self.storage_dir,
                exc,
            )
            self.storage_mode = "memory-fallback"
            return QdrantClient(":memory:")

    def _init_embedder(self, entries: list[dict[str, Any]]) -> _FastEmbedWrapper | _HashedTfIdfEmbedder:
        if _should_try_fastembed():
            try:
                wrapper = _FastEmbedWrapper(FASTEMBED_MODEL)
                self.embedder_name = wrapper.name
                return wrapper
            except Exception as exc:
                logger.warning(
                    "fastembed unavailable (%s); falling back to deterministic 384-dim hashed TF-IDF embeddings",
                    exc,
                )
        fallback = _HashedTfIdfEmbedder(entries, dim=EMBEDDING_DIM)
        self.embedder_name = fallback.name
        return fallback

    def _marker_path(self) -> Path:
        return self.storage_dir / f".{self.collection_name}.sha256"

    def _is_index_up_to_date(self, corpus_hash: str) -> bool:
        if not self._client.collection_exists(self.collection_name):
            return False
        if self.storage_mode.startswith("local:"):
            marker = self._marker_path()
            if marker.exists():
                try:
                    return marker.read_text(encoding="utf-8").strip() == corpus_hash
                except OSError:
                    return False
            return False
        try:
            info = self._client.get_collection(self.collection_name)
            return int(getattr(info, "points_count", 0) or 0) == len(self._entries)
        except Exception:
            return False

    def _load_and_index(self) -> None:
        from qdrant_client import models

        corpus_bytes = self.corpus_path.read_bytes()
        entries = json.loads(corpus_bytes.decode("utf-8"))
        if not isinstance(entries, list) or not entries:
            raise ValueError(f"Legal corpus at {self.corpus_path} must be a non-empty JSON list")

        self._entries = entries
        self._entries_by_id = {str(e["id"]): e for e in entries}
        self._embedder = self._init_embedder(entries)
        self._client = self._init_client()

        corpus_hash = _compute_corpus_hash(corpus_bytes, self.embedder_name)
        if self._is_index_up_to_date(corpus_hash):
            return

        # Re-create collection cleanly on first run or corpus/embedder hash mismatch
        if self._client.collection_exists(self.collection_name):
            self._client.delete_collection(self.collection_name)

        self._client.create_collection(
            collection_name=self.collection_name,
            vectors_config=models.VectorParams(
                size=EMBEDDING_DIM,
                distance=models.Distance.COSINE,
            ),
        )

        if isinstance(self._embedder, _FastEmbedWrapper):
            texts = [_compose_index_text(e) for e in entries]
            vectors = self._embedder.embed_documents_batch(texts)
        else:
            vectors = [self._embedder.embed_document(e) for e in entries]

        points = []
        for entry, vec in zip(entries, vectors):
            payload = {
                "id": str(entry["id"]),
                "code": str(entry["code"]),
                "legacy_ipc": entry.get("legacy_ipc"),
                "title": str(entry["title"]),
                "track": str(entry["track"]),
                "kind": str(entry.get("kind", "offence")),
                "summary": str(entry["summary"]),
                "punishment": str(entry["punishment"]),
                "cognizable": bool(entry.get("cognizable", False)),
                "bailable": bool(entry.get("bailable", True)),
                "prelim_enquiry_eligible": bool(entry.get("prelim_enquiry_eligible", False)),
                "woman_officer_required": bool(entry.get("woman_officer_required", False)),
            }
            points.append(
                models.PointStruct(
                    id=_point_id(str(entry["id"])),
                    vector=vec,
                    payload=payload,
                )
            )

        self._client.upsert(collection_name=self.collection_name, points=points, wait=True)

        if self.storage_mode.startswith("local:"):
            try:
                self._marker_path().write_text(corpus_hash, encoding="utf-8")
            except OSError:
                pass

    def _embed_query(self, query_text: str) -> list[float]:
        assert self._embedder is not None
        return self._embedder.embed_query(query_text)

    def _qdrant_query(self, query_vec: list[float], limit: int) -> list[Any]:
        """Run cosine similarity query compatible across qdrant-client versions."""
        if hasattr(self._client, "query_points"):
            response = self._client.query_points(
                collection_name=self.collection_name,
                query=query_vec,
                limit=limit,
                with_payload=True,
            )
            return list(getattr(response, "points", response))
        return list(
            self._client.search(
                collection_name=self.collection_name,
                query_vector=query_vec,
                limit=limit,
                with_payload=True,
            )
        )

    def retrieve_sections(
        self,
        query_text: str,
        track_hint: str | None = None,
        top_k: int = 3,
    ) -> list[StatuteMatch]:
        """Retrieve top-k statutory provisions matching the complaint text."""
        if top_k <= 0:
            return []
        normalized = (query_text or "").strip()
        if not normalized:
            return []

        with self._lock:
            query_vec = self._embed_query(normalized)
            fetch_k = min(len(self._entries), max(top_k * 5, 20))
            hits = self._qdrant_query(query_vec, limit=fetch_k)

        wants_procedure = bool(_PROCEDURAL_HINT_RE.search(normalized))
        hint = track_hint.strip().upper() if track_hint else None
        is_fastembed = isinstance(self._embedder, _FastEmbedWrapper)

        ranked: list[tuple[float, str, dict[str, Any]]] = []
        seen_ids: set[str] = set()

        for hit in hits:
            payload = dict(getattr(hit, "payload", None) or {})
            entry_id = str(payload.get("id", ""))
            if not entry_id or entry_id in seen_ids:
                continue
            seen_ids.add(entry_id)
            raw_cos = float(getattr(hit, "score", 0.0) or 0.0)
            cos = max(0.0, min(1.0, raw_cos))

            entry = self._entries_by_id.get(entry_id, payload)
            kw_score = _keyword_overlap_score(normalized, entry)

            if is_fastembed:
                # BGE-small cosine scores cluster around 0.45-0.85; blend lightly with curated keyword hit
                combined = 0.72 * cos + 0.28 * kw_score
            else:
                # Deterministic random-projection cosine is exact for TF-IDF; boost with phrase overlap
                combined = 0.48 * cos + 0.52 * kw_score

            # Light metadata boost for matching statutory track
            if hint and str(payload.get("track", "")).upper() == hint:
                combined += 0.08

            # Lightly favour substantive offences over generic procedural rules unless query asks about procedure
            kind = str(payload.get("kind", "offence"))
            if kind == "offence" and not wants_procedure:
                combined += 0.05
            elif kind == "procedure" and wants_procedure:
                combined += 0.06

            # Keep completely unrelated text well below high-confidence threshold
            if kw_score == 0.0 and cos < 0.28:
                combined = min(combined, 0.32)

            clamped = round(max(0.0, min(1.0, combined)), 4)
            ranked.append((clamped, entry_id, payload))

        # Ensure deterministic tie-breaking by entry_id
        ranked.sort(key=lambda item: (-item[0], item[1]))

        matches: list[StatuteMatch] = []
        for score, _entry_id, payload in ranked[:top_k]:
            matches.append(
                StatuteMatch(
                    code=str(payload["code"]),
                    legacy_ipc=payload.get("legacy_ipc"),
                    title=str(payload["title"]),
                    track=str(payload["track"]),
                    summary=str(payload["summary"]),
                    punishment=str(payload["punishment"]),
                    cognizable=bool(payload.get("cognizable", False)),
                    bailable=bool(payload.get("bailable", True)),
                    prelim_enquiry_eligible=bool(payload.get("prelim_enquiry_eligible", False)),
                    woman_officer_required=bool(payload.get("woman_officer_required", False)),
                    score=score,
                )
            )
        return matches


_STORE_LOCK = threading.Lock()
_STORE_CACHE: dict[tuple[str, str, bool, str], LegalVectorStore] = {}


def get_vector_store(
    corpus_path: str | Path | None = None,
    collection_name: str = COLLECTION_NAME,
) -> LegalVectorStore:
    """Return a cached LegalVectorStore instance keyed by runtime config."""
    resolved_corpus = str((Path(corpus_path) if corpus_path is not None else DEFAULT_CORPUS_PATH).resolve())
    cache_key = (
        resolved_corpus,
        collection_name,
        _should_use_in_memory(),
        os.getenv("VECTOR_EMBEDDER", "").strip().lower(),
    )
    with _STORE_LOCK:
        store = _STORE_CACHE.get(cache_key)
        if store is None:
            store = LegalVectorStore(corpus_path=resolved_corpus, collection_name=collection_name)
            _STORE_CACHE[cache_key] = store
        return store


def reset_vector_store_cache() -> None:
    """Clear the cached singleton store (useful in tests)."""
    with _STORE_LOCK:
        _STORE_CACHE.clear()
