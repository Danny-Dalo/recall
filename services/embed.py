import psycopg
from pgvector.psycopg import register_vector
import numpy as np
import json
from time import perf_counter
from openai import OpenAI
from config import settings

import tiktoken

import logging
client = OpenAI()
database_url = settings.database_url


logger = logging.getLogger(__name__)
encoding = tiktoken.get_encoding("cl100k_base")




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
        return []

    start = perf_counter()

    chunks_to_embed = [
    chunk for chunk in chunks_to_embed
    if len(encoding.encode("\n".join(chunk["messages"]))) < 8000
    ]

    message_chunks = ["\n".join(data["messages"]) for data in chunks_to_embed]

    end = perf_counter()
    print(f"\nJoin message chunks completed in {end - start} seconds")


    all_message_embeddings = []

    batch_size = 2048

    start = perf_counter() # ===================================
    for i in range(0, len(message_chunks), batch_size):
        chunks = message_chunks[i:i + batch_size]

        response = client.embeddings.create(
                model="text-embedding-3-small",
                input = chunks
            )

        # a list of sorted Embeddings() objects
        embeddings = sorted(response.data, key=lambda item : item.index)

        all_message_embeddings.extend(item.embedding for item in embeddings)

    end = perf_counter()
    logger.info(f"\nEmbed chunks completed in {end - start} seconds")   #   ==========================================



    connect_db_start = perf_counter()  #   ==========================================
    with psycopg.connect(database_url) as conn:
        register_vector(conn)

        connect_db_end = perf_counter()
        logger.info(f"\n Connection to DB finished in {connect_db_end - connect_db_start} seconds") #   ==========================================



        start = perf_counter() #   ==========================================
        with conn.cursor().copy(
            """COPY message_chunks(document_id, chunk_id, embeddings, message_ids, messages)
            FROM STDIN(FORMAT BINARY)"""
        ) as copy:
            end = perf_counter()
            logger.info(f"\nCOPY from STDIN finished in {end - start} seconds") #   ==========================================

            # consider halfvector
            copy.set_types(["int4", "int4", "vector", "int4[]", "text"])

            start = perf_counter() #   ==========================================
            for chunk, embedding in zip(chunks_to_embed, all_message_embeddings):
                copy.write_row((
                    chunk["document_id"], 
                    chunk["chunk_id"], 
                    np.array(embedding, dtype=np.float32), 
                    chunk["message_ids"],
                    json.dumps(chunk["messages"])
                ))
            end = perf_counter()   #   ==========================================
            logger.info(f"\nCOPY write row finished in {end - start} seconds")

            

            





def embed_user_search(query : str):
    query_response = client.embeddings.create(
        model = "text-embedding-3-small",
        input = query
    )

    embedded_query = query_response.data[0].embedding

    return embedded_query
