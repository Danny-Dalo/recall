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
client = OpenAI()
database_url = settings.database_url


logger = logging.getLogger(__name__)
encoding = tiktoken.get_encoding("cl100k_base")
MAX_BATCH_TOKENS = 250_000  # total tokens that can be embedded at once
MAX_BATCH_ITEMS = 2_048  # per embedding input sent to the model to be embedded, measured in input number not tokens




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










"""Takes is document id and chunks to be embedded from the upload endpoint"""
def embed_chunks(chunks_to_embed : list[dict]):
    if not chunks_to_embed:
        logger.info("No chunks to embed")
        return []

    total_chunks = len(chunks_to_embed)
    start = perf_counter()
    prepared_chunks = []
    for chunk in chunks_to_embed:
        text = "\n".join(chunk["messages"])
        token_count = len(encoding.encode(text))
        if token_count < 8000:
            prepared_chunks.append((chunk, text, token_count))

    chunks_to_embed = [chunk for chunk, _, _ in prepared_chunks]
    skipped_chunks = total_chunks - len(chunks_to_embed)
    logger.info(
        "Prepared %d chunks for embedding; skipped %d oversized chunks in %.2fs",
        len(chunks_to_embed), skipped_chunks, perf_counter() - start,
    )
    if not prepared_chunks:
        logger.warning("No chunks remain after filtering oversized chunks")
        return []



    all_message_embeddings = []

    batch = []  # batch being sent to the embedding model
    batch_token_count = 0   # number of tokens in that batch
    batch_count = 0
    embedding_start = perf_counter()

    for _, text, token_count in prepared_chunks:
        # a check to make sure both number of items and tokens sent to the model is within its limits
        if batch and (
            batch_token_count + token_count > MAX_BATCH_TOKENS
            or len(batch) >= MAX_BATCH_ITEMS
        ):
            batch_count += 1
            logger.info("Embedding batch %d: %d chunks, %d tokens", batch_count, len(batch), batch_token_count)
            time.sleep(1)
            response = client.embeddings.create(
                model="text-embedding-3-small",
                input=batch,
            )
            embeddings = sorted(response.data, key=lambda item: item.index)
            all_message_embeddings.extend(item.embedding for item in embeddings)
            # reset batch after each embed
            batch = []
            batch_token_count = 0

        batch.append(text)
        batch_token_count += token_count

    if batch:
        batch_count += 1
        logger.info("Embedding batch %d: %d chunks, %d tokens", batch_count, len(batch), batch_token_count)
        time.sleep(1)
        response = client.embeddings.create(
            model="text-embedding-3-small",
            input=batch,
        )

        embeddings = sorted(response.data, key=lambda item : item.index)
        all_message_embeddings.extend(item.embedding for item in embeddings)

    logger.info(
        "Embedded %d chunks across %d batches in %.2fs",
        len(all_message_embeddings), batch_count, perf_counter() - embedding_start,
    )




    with psycopg.connect(database_url) as conn:
        register_vector(conn)



        with conn.cursor().copy(
            """COPY message_chunks(document_id, chunk_id,
               embeddings, message_ids, messages)
               FROM STDIN(FORMAT BINARY)"""
        ) as copy:

            # consider halfvector
            copy.set_types(["int4", "int4", "vector", "int4[]", "text"])

            for chunk, embedding in zip(chunks_to_embed, all_message_embeddings):
                copy.write_row((
                    chunk["document_id"], 
                    chunk["chunk_id"], 
                    np.array(embedding, dtype=np.float32), 
                    chunk["message_ids"],
                    json.dumps(chunk["messages"])
                ))

            

            





def embed_user_search(query : str):
    query_response = client.embeddings.create(
        model = "text-embedding-3-small",
        input = query
    )

    embedded_query = query_response.data[0].embedding

    return embedded_query
