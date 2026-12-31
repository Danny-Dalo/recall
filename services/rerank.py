import json
import logging
from concurrent.futures import ThreadPoolExecutor

from typesafe_sdk import Noul, NoulCriteria, RetryPolicy, TypeSafeClient

from config import settings

logger = logging.getLogger(__name__)
# otherwise every chunk scored logs two lines
logging.getLogger("typesafe_sdk").setLevel(logging.WARNING)
logging.getLogger("httpx2").setLevel(logging.WARNING)

RELEVANCE_THRESHOLD = 0.5  # 0 to 1. Raise it for stricter results, lower it if good matches go missing
MAX_WORKERS = 20  # chunks scored at the same time
FALLBACK_RESULTS = 10  # results returned unfiltered if the reranker is unavailable



client = TypeSafeClient(
    api_key=settings.typesafe_key,  # works without this too
    model="jev-1.16.0",
    timeout=5.0,
    retry=RetryPolicy(max_retries=2, timeout=8.0),
)

is_relevant = Noul(
    instructions=(
        "Someone is searching their WhatsApp chat history. "
        "Does the chat excerpt contain what the search query is looking for?"
    ),
    criteria=NoulCriteria(
        true="At least one message directly matches, answers or discusses what the query describes, even in different words.",
        false="The messages only share a word or a loosely similar topic with the query, or are unrelated to it.",
    ),
)


def score_chunk(query : str, chunk : dict) -> float:
    response = client.system_one(
        state={
            "search_query": query,
            "chat_excerpt": "\n".join(json.loads(chunk["messages"])),
        },
        questions={"is_relevant": is_relevant},
    )
    return response.nouls["is_relevant"].noul





def rerank(query: str, chunks: list[dict]) -> list[dict]:

    try:
        # Score all chunks using multiple threads
        with ThreadPoolExecutor(MAX_WORKERS) as pool:
            scores = list(
                pool.map(lambda chunk: score_chunk(query, chunk), chunks)
            )

    except Exception:
        logger.exception("Reranking failed")
        return chunks[:FALLBACK_RESULTS]

    # Attach each score to its original chunk
    scored_chunks = []

    for chunk, score in zip(chunks, scores):
        chunk = {**chunk, "rerank_score": score}
        scored_chunks.append(chunk)

    # Keep only relevant chunks
    relevant_chunks = []

    for chunk in scored_chunks:
        if chunk["rerank_score"] >= RELEVANCE_THRESHOLD:
            relevant_chunks.append(chunk)

    # Sort from highest score to lowest
    relevant_chunks.sort(
        key=lambda chunk: chunk["rerank_score"],
        reverse=True
    )

    return relevant_chunks