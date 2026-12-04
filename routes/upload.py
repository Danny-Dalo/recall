import re
import logging


from datetime import datetime

from typing import Annotated

from fastapi import UploadFile, File
from fastapi import HTTPException, status
from fastapi import Cookie, APIRouter

import psycopg
from psycopg.rows import dict_row   # tells database to return query as dictionaries

from openai import OpenAI
from config import settings, log_process

from services.embed import chunk_chat, embed_chunks

client = OpenAI()
upload_router = APIRouter()
database_url = settings.database_url

logger = logging.getLogger(__name__)




chat_pattern = r"\[(\d+/\d+/\d+), (\d+:\d+:\d+ [AP]M)\] (.*?): (.*?)(?=\n\[|\Z)"

@upload_router.post("/upload", status_code = status.HTTP_201_CREATED)
async def upload_file(
    file : Annotated[UploadFile, File()] = None,
    session_id : str = Cookie(default=None)):   # retrieves browser saved cookie

    filename = file.filename if file else None
    with log_process("upload request", logger=logger, filename=filename):
        if not file:
            raise HTTPException(
                status_code=404,
                detail="No file uploaded"
            )
        if not file.filename.endswith(".txt"):
            raise HTTPException(
                status_code=415,
                detail="Invalid file type"
            )

        with log_process("read and parse uploaded chat", logger=logger, filename=filename):
            try:
                read_file = await file.read()
                chat_string = read_file.decode("utf-8") # decode bytes to regular string
            except UnicodeDecodeError:
                raise HTTPException(
                    status_code=422,
                    detail="Couldn't read file. Make sure to upload a valid WhatsApp chat export."
                )

            # Returns a list of tuples that match the regex pattern
            text_blocks = re.findall(chat_pattern, chat_string, re.DOTALL)
            if not text_blocks:
                raise HTTPException(
                            status_code=422,
                            detail="Couldn't read file. Make sure to upload a valid WhatsApp chat export."
                )

            chat = []   # a list of dictionaries
            keys = ["message_date", "message_time", "sender", "message"]    # matching the returned patterns
            for index, text in enumerate(text_blocks):
                message_details = dict(zip(keys, text))
                message_details["message_id"] = index

                message_details["date_time"] = datetime.strptime(
                    f"{message_details["message_date"]} {message_details["message_time"]}",
                    "%m/%d/%y %I:%M:%S %p"
                )

                chat.append(message_details)



        with log_process("save uploaded chat to database", logger=logger, filename=filename, message_count=len(chat)):
            with log_process("UPLOAD CONNECTION SETUP"):
                with psycopg.connect(database_url, row_factory=dict_row) as conn:
                    with log_process("Workspace identification check"):
                        workspace_session = conn.execute("""
                        SELECT * FROM workspace
                        WHERE session_id = %s
                        """, (session_id,)).fetchall()

                    with log_process("Workspace Lookup"):
                        if not workspace_session:
                            raise HTTPException(
                                status_code=404,
                                detail="Session not found"
                            )

                    with log_process("Upload document INSERT"):
                        cursor = conn.execute("""
                                WITH new_document as (
                                INSERT INTO chat_documents(session_id, filename)
                                VALUES(%s, %s)
                                RETURNING id, session_id
                                )
                                SELECT id, session_id FROM new_document
                            """, params = (session_id, file.filename,)).fetchone()

                    db_document_id = cursor["id"]
                    db_session_id = cursor["session_id"]

                    message_records = [(
                            db_document_id,
                            chat_message["message_id"],
                            chat_message["date_time"],
                            chat_message["message_date"],
                            chat_message["message_time"],
                            chat_message["sender"],
                            chat_message["message"]
                        ) for chat_message in chat]


                    with log_process("Chat Messages INSERT"):
                        conn.cursor().executemany("""
                            INSERT INTO chat_messages(
                            document_id, message_id,
                            date_time, message_date, message_time, sender, message)
                            VALUES (%s, %s, %s, %s, %s, %s, %s)
                            """, params_seq = message_records)

        with log_process("chunk uploaded chat", logger=logger, document_id=db_document_id, message_count=len(chat)):
            chunks_to_embed = chunk_chat(
                session_id=db_session_id,
                document_id=db_document_id,
                chat=chat
            )


        with log_process("create and save embeddings", logger=logger, document_id=db_document_id, chunk_count=len(chunks_to_embed)):
            embed_chunks(chunks_to_embed)

        return {
            "success" : True,
            "session_id" : db_session_id,
            "document_id" : db_document_id,
            "chat" : chat
        }
