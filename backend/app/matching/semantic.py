"""Semantic similarity between the candidate profile and a job, from sentence embeddings.

Both sides are split into short chunks (the embedding model only reads ~128 tokens per text). For each job chunk
the closest profile chunk is found; the mean of those best similarities is the raw relevance, calibrated to 0..1.
The profile chunks that were closest to the job are reported as "relevant experience".
"""

from __future__ import annotations

from dataclasses import dataclass

from app.ai.embeddings import Embedder, similarity_matrix
from app.matching.requirements import split_sections
from app.matching.scoring import SemanticResult

# Cosine similarities of paraphrase-multilingual-MiniLM: unrelated text ~0.1-0.3, closely related ~0.6+.
CALIBRATION_LOW = 0.25
CALIBRATION_HIGH = 0.65
RELEVANT_MIN_SIMILARITY = 0.45
MAX_JOB_CHUNKS = 40


@dataclass(frozen=True)
class ProfileChunk:
    text: str  # embedded
    display: str  # shown as "relevant experience"
    kind: str  # experience | project | skills | summary


def job_chunks(title: str, description: str | None) -> list[str]:
    """Title + requirement/task lines (benefits and boilerplate are skipped)."""
    lines = split_sections(description or "")
    preferred = [line for section, line in lines if section in ("required", "optional", "responsibilities")]
    candidates = preferred if len(preferred) >= 3 else [line for section, line in lines if section != "benefits"]
    chunks = [title]
    for line in candidates:
        line = line.strip(" -•*·")
        if 25 <= len(line) <= 400 and line not in chunks:
            chunks.append(line)
        if len(chunks) >= MAX_JOB_CHUNKS:
            break
    return chunks


def calibrate(raw: float) -> float:
    return max(0.0, min(1.0, (raw - CALIBRATION_LOW) / (CALIBRATION_HIGH - CALIBRATION_LOW)))


def compute_semantic(
    embedder: Embedder,
    profile_chunks: list[ProfileChunk],
    profile_vectors: list[list[float]],
    title: str,
    description: str | None,
) -> SemanticResult | None:
    chunks = job_chunks(title, description)
    if not profile_chunks or not chunks:
        return None
    job_vectors = embedder.encode(chunks)
    matrix = similarity_matrix(job_vectors, profile_vectors)  # rows: job chunks, cols: profile chunks
    best_per_job = [max(row) for row in matrix]
    raw = sum(best_per_job) / len(best_per_job)

    best_per_profile = [max(matrix[i][j] for i in range(len(chunks))) for j in range(len(profile_chunks))]
    ranked = sorted(
        (
            (score, chunk)
            for score, chunk in zip(best_per_profile, profile_chunks, strict=True)
            if chunk.kind in ("experience", "project") and score >= RELEVANT_MIN_SIMILARITY
        ),
        key=lambda pair: pair[0],
        reverse=True,
    )
    relevant: list[str] = []
    for _, chunk in ranked:
        if chunk.display not in relevant:
            relevant.append(chunk.display)
        if len(relevant) == 3:
            break
    return SemanticResult(similarity=round(calibrate(raw), 3), raw=round(raw, 4), relevant_experience=relevant)
