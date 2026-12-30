import psycopg
from pgvector.psycopg import register_vector
import numpy as np
import json
from time import perf_counter
from openai import OpenAI
from config import settings

import tiktoken
import time

import logging
client = OpenAI(max_retries=6)  # retries with backoff on rate limits and network errors
database_url = settings.database_url


logger = logging.getLogger(__name__)
encoding = tiktoken.get_encoding("cl100k_base")
MAX_BATCH_TOKENS = 250_000  # total tokens that can be embedded at once
MAX_BATCH_ITEMS = 500  # chunks per request. The API allows 2,048, but smaller batches keep memory low
MAX_CHUNK_TOKENS = 8_000  # chunks this size or larger are skipped, the model rejects them




def chunk_chat(session_id : str, 
               document_id : int | None = None, 
               chat : list[tuple] = None) -> list[dict]:

    messages = [f"{data["sender"]}: {data["message"]}" for data in chat]


    chunks_to_embed = []

    chunk_overlap = 2
    chunk_size = 5
    step_size = chunk_size - chunk_overlap

    # overlap of 2 for each chunk of 5
    for index, chunk_slice in enumerate(range(0, len(messages), step_size)):
        chunk = messages[chunk_slice: chunk_slice + chunk_size]

        chunks_to_embed.append({
            "session_id" : session_id,
            "document_id" : document_id,
            "chunk_id": index,
            "messages": chunk,
            "message_ids": [
                message["message_id"]
                for message in chat[chunk_slice: chunk_slice + chunk_size]
            ]
        })


    return chunks_to_embed










def save_chunks(chunks : list[dict], embeddings : list):
    """Writes one batch to the database. Commits when the connection block exits"""
    with psycopg.connect(database_url) as conn:
        register_vector(conn)

        with conn.cursor().copy(
            """COPY message_chunks(document_id, chunk_id,
               embeddings, message_ids, messages)
               FROM STDIN(FORMAT BINARY)"""
        ) as copy:

            # consider halfvector
            copy.set_types(["int4", "int4", "vector", "int4[]", "text"])

            for chunk, embedding in zip(chunks, embeddings, strict=True):
                copy.write_row((
                    chunk["document_id"],
                    chunk["chunk_id"],
                    np.array(embedding, dtype=np.float32),
                    chunk["message_ids"],
                    json.dumps(chunk["messages"])
                ))


def embed_and_save_batch(batch : list[tuple[dict, str]]):
    time.sleep(1)
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=[text for _, text in batch],
    )
    embeddings = sorted(response.data, key=lambda item: item.index)
    save_chunks(
        [chunk for chunk, _ in batch],
        [item.embedding for item in embeddings],
    )


"""Takes the chunks to be embedded from the upload endpoint.
Each batch is saved before the next is embedded, so memory use doesn't grow with
the size of the chat, and a crash only loses the batch in progress"""
def embed_chunks(chunks_to_embed : list[dict]):
    if not chunks_to_embed:
        logger.info("No chunks to embed")
        return

    document_id = chunks_to_embed[0]["document_id"]
    total_chunks = len(chunks_to_embed)
    start = perf_counter()

    batch = []  # (chunk, text) pairs being sent to the embedding model
    batch_token_count = 0   # number of tokens in that batch
    batch_count = 0
    saved_chunks = 0
    skipped_chunks = 0

    def flush():
        nonlocal batch, batch_token_count, batch_count, saved_chunks
        batch_count += 1
        embed_and_save_batch(batch)
        saved_chunks += len(batch)
        logger.info(
            "Document %s: saved batch %d (%d chunks, %d tokens), %d/%d chunks done",
            document_id, batch_count, len(batch), batch_token_count, saved_chunks, total_chunks,
        )
        batch = []
        batch_token_count = 0

    try:
        for chunk in chunks_to_embed:
            text = "\n".join(chunk["messages"])
            token_count = len(encoding.encode(text))
            if token_count >= MAX_CHUNK_TOKENS:
                skipped_chunks += 1
                continue

            # a check to make sure both number of items and tokens sent to the model is within its limits
            if batch and (
                batch_token_count + token_count > MAX_BATCH_TOKENS
                or len(batch) >= MAX_BATCH_ITEMS
            ):
                flush()

            batch.append((chunk, text))
            batch_token_count += token_count

        if batch:
            flush()
    except Exception:
        logger.exception(
            "Document %s: embedding failed on batch %d with %d/%d chunks saved",
            document_id, batch_count, saved_chunks, total_chunks,
        )
        raise

    logger.info(
        "Document %s: saved %d/%d chunks across %d batches in %.2fs; skipped %d oversized chunks",
        document_id, saved_chunks, total_chunks, batch_count, perf_counter() - start, skipped_chunks,
    )




def embed_user_search(query : str):
    query_response = client.embeddings.create(
        model = "text-embedding-3-small",
        input = query
    )

    embedded_query = query_response.data[0].embedding

    return embedded_query
