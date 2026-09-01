"""
Semantic Deduplication Engine for Sovereign AI Workbench.
Deduplicates overlapping RAG retrieved chunks using TF-IDF cosine similarity while preserving factual anchors.
"""

import collections
import math
import re
from typing import Dict, List, Set, Tuple


# Anchor patterns for preserving critical invariants during cluster merging
DEDUP_ANCHOR_PATTERNS = [
    # SOP Clauses and Sections
    r"\bSOP-(?:Clause|Section)\s+[A-Z0-9\.\:\-\(\)]+\b",
    r"\bAnnex\s+[A-Z0-9\.\:\-]+\b",
    # International Standards and Industrial Codes
    r"\b(?:ISO(?:\/IEC)?|IEC|ASTM|ASME(?:\s+Section)?|DIN(?:\s+EN)?|IEEE|AWS|BS(?:\s+EN)?|EN|API|SAE)\s+[A-Z0-9\.\:\-]+(?:\s+[A-Z0-9\.\:\-]+)*\b",
    # Equipment, Reactor, Line, Turbine, Serial, Part IDs
    r"\b[A-Z0-9_]+(?:-[A-Z0-9]+)+\b",
    r"\b(?:Unit|Turbine|Reactor(?:\s+Vessel)?|Pump|Motor|Compressor|Boiler|Vessel|Tank|Line)\s+[A-Z0-9\-]+\b",
    # Limits, Fits, and Grades
    r"\b\d+\s+[A-Za-z][0-9]+(?:\/[a-z0-9]+)?\b",
    # Tolerances
    r"[±\+\-]\s*\d+(?:\.\d+)?(?:\s*\/\s*[\+\-]\s*\d+(?:\.\d+)?)?\s*(?:[a-zA-ZµΩ°/%·]+(?:\/[a-zA-Z0-9µ°]+)?)?",
    # Physical and Engineering Units with Numbers
    r"\b\d+(?:\.\d+)?\s*(?:MPa|kPa|bar|mbar|torr|psi|mm|cm|m|µm|um|nm|kg|g|mg|°C|deg\s*C|K|°F|deg\s*F|Hz|kHz|MHz|GHz|ms|µs|us|ns|s|min|minutes|h|hours|N·m|N\.m|Nm|kN|MN|N|cSt|cP|RPM|rpm|m\/s|mm\/s|L\/min|m³\/h|m3\/h|gpm|cfm|mbar·L\/s|mbar\.L\/s|g\/m³|g\/m3|Ω|Ohm|kOhm|MOhm|µF|uF|nF|pF|F|kV|mV|V|kA|mA|A|kVA|MVA|VA|kW|MW|GW|W|ppm|ppb|dBA|dB|pH|%)\b",
]


class SemanticDedup:
    """TF-IDF and Cosine Similarity based deduplication engine."""

    def __init__(self, n_gram_range: Tuple[int, int] = (1, 1)):
        self.n_gram_range = n_gram_range
        self.anchor_regexes = [re.compile(p, re.IGNORECASE) for p in DEDUP_ANCHOR_PATTERNS]

    def deduplicate(self, chunks: List[str], threshold: float = 0.82) -> List[str]:
        """Deduplicates a list of context chunks based on semantic similarity threshold."""
        if not chunks:
            return []
        if len(chunks) == 1:
            return [chunks[0].strip()]

        clean_chunks = [c.strip() for c in chunks if c.strip()]
        if not clean_chunks:
            return []

        # Vectorize chunks
        vectors = self._compute_tfidf_vectors(clean_chunks)

        # Cluster similar chunks
        num_chunks = len(clean_chunks)
        keep_indices: List[int] = []
        visited: Set[int] = set()

        for i in range(num_chunks):
            if i in visited:
                continue

            visited.add(i)
            cluster = [i]

            for j in range(i + 1, num_chunks):
                if j in visited:
                    continue

                sim = self._cosine_similarity(vectors[i], vectors[j])
                if sim >= threshold:
                    cluster.append(j)
                    visited.add(j)

            # If cluster has duplicates, merge them while preserving factual anchors
            if len(cluster) == 1:
                keep_indices.append(cluster[0])
            else:
                merged_chunk = self._merge_cluster([clean_chunks[idx] for idx in cluster])
                clean_chunks[cluster[0]] = merged_chunk
                keep_indices.append(cluster[0])

        return [clean_chunks[idx] for idx in keep_indices]

    def deduplicate_text(self, text: str, threshold: float = 0.82) -> str:
        """Splits multi-paragraph text into passages and removes semantic duplicates."""
        if not text or not text.strip():
            return ""

        passages = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
        if len(passages) <= 1:
            return text

        deduped = self.deduplicate(passages, threshold=threshold)
        return "\n\n".join(deduped)

    def _extract_ngrams(self, text: str) -> List[str]:
        """Extracts word n-grams from text."""
        words = re.findall(r"\b[a-zA-Z0-9_\-\.\:\/]+\b", text.lower())
        ngrams: List[str] = list(words)  # Unigrams
        # Add bigrams if range allows
        if self.n_gram_range[1] >= 2:
            for i in range(len(words) - 1):
                ngrams.append(f"{words[i]} {words[i+1]}")
        return ngrams

    def _compute_tfidf_vectors(self, documents: List[str]) -> List[Dict[str, float]]:
        """Computes sparse TF-IDF vectors for a collection of documents."""
        doc_ngrams = [self._extract_ngrams(doc) for doc in documents]
        n_docs = len(documents)

        # Compute document frequencies
        df: Dict[str, int] = collections.defaultdict(int)
        for ngrams in doc_ngrams:
            unique_terms = set(ngrams)
            for term in unique_terms:
                df[term] += 1

        # Compute smooth IDF: log((N+1)/(df+1)) + 1.0
        idf: Dict[str, float] = {}
        for term, count in df.items():
            idf[term] = math.log((n_docs + 1) / (count + 1)) + 1.0

        # Compute normalized TF-IDF for each doc
        vectors: List[Dict[str, float]] = []
        for ngrams in doc_ngrams:
            tf: Dict[str, int] = collections.Counter(ngrams)
            total_terms = len(ngrams) or 1
            vec: Dict[str, float] = {}
            norm_sq = 0.0
            for term, count in tf.items():
                tfidf_val = (count / total_terms) * idf[term]
                vec[term] = tfidf_val
                norm_sq += tfidf_val * tfidf_val

            # L2 normalize
            norm = math.sqrt(norm_sq) or 1.0
            normalized_vec = {k: v / norm for k, v in vec.items()}
            vectors.append(normalized_vec)

        return vectors

    def _cosine_similarity(self, vec1: Dict[str, float], vec2: Dict[str, float]) -> float:
        """Computes hybrid similarity combining TF-IDF cosine similarity and token containment."""
        if not vec1 or not vec2:
            return 0.0

        # Cosine component
        dot_product = sum(val * vec2.get(term, 0.0) for term, val in vec1.items())
        cosine_sim = min(1.0, max(0.0, dot_product))

        # Containment component (subset overlap)
        set1 = set(vec1.keys())
        set2 = set(vec2.keys())
        intersection = len(set1.intersection(set2))
        min_len = min(len(set1), len(set2))
        containment = intersection / min_len if min_len > 0 else 0.0

        # Weighted hybrid similarity
        return round(0.65 * cosine_sim + 0.35 * containment, 4)

    def _merge_cluster(self, cluster_chunks: List[str]) -> str:
        """Merges redundant chunks into the primary chunk while preserving any extra factual details."""
        # Pick the longest chunk as baseline
        primary = max(cluster_chunks, key=len)

        # Extract factual anchors from other chunks (e.g. clause numbers, tolerance numbers, equipment IDs)
        extra_anchors: Set[str] = set()
        for chunk in cluster_chunks:
            if chunk == primary:
                continue
            for pat in self.anchor_regexes:
                for match in pat.finditer(chunk):
                    val = match.group(0).strip()
                    if val.lower() not in primary.lower():
                        extra_anchors.add(val)

        if extra_anchors:
            return f"{primary}\n[Preserved References: {', '.join(sorted(extra_anchors))}]"
        return primary
