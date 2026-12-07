import re
import logging


from datetime import datetime, timezone
from time import perf_counter

from typing import Annotated

from fastapi import UploadFile, File
from fastapi import HTTPException, status
from fastapi import Cookie, APIRouter, BackgroundTasks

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
patterns_to_skip = [
    "<sticker omitted>",
    "<image omitted>",
    "This message was deleted",
    "You deleted this message",
    "<voice message omitted>",
    "<video omitted>",
    "<unknown message>"
]


@upload_router.post("/upload", status_code = status.HTTP_201_CREATED)
async def upload_file(
    background_task : BackgroundTasks,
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

        try:

            read_file = await file.read()
            chat_string = read_file.decode("utf-8") # decode bytes to regular string

            # replaced non text messages with whitespace
            for item in patterns_to_skip:
                if item in chat_string:
                    chat_string = chat_string.replace(item, "")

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

            parsed_date_time = datetime.strptime(
                f"{message_details["message_date"]} {message_details["message_time"]}",
                "%m/%d/%y %I:%M:%S %p",
            )

            # we need to set appropriate timezone for COPY to accept
            message_details["date_time"] = parsed_date_time.replace(tzinfo=timezone.utc)
            message_details["message_date"] = parsed_date_time.date()
            message_details["message_time"] = parsed_date_time.time()

        


            chat.append(message_details)

        




        start = perf_counter()
        with psycopg.connect(database_url, row_factory=dict_row) as conn:
            end = perf_counter()
            logger.info(f"\nUpload endpoint database connection completed in {end - start} seconds")

            workspace_session = conn.execute("""
                SELECT * FROM workspace
                WHERE session_id = %s
                """, (session_id,)).fetchall()
            
            if not workspace_session:
                raise HTTPException(
                    status_code=404,
                    detail="Session not found"
                    )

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




            start = perf_counter()
            with conn.cursor().copy(
                """COPY chat_messages(document_id, message_id, date_time, 
                                message_date, message_time, sender, message)
                    FROM STDIN (FORMAT BINARY)"""
            ) as copy:
                copy.set_types(["int4", "int4", "timestamptz", "date", "time", "text", "text"])

                end = perf_counter()
                logger.info(f"\nCOPY chat_messages completed in {end - start} seconds")

                start = perf_counter()
                for chat_message in chat:
                    copy.write_row((
                            db_document_id,
                            chat_message["message_id"],
                            chat_message["date_time"],
                            chat_message["message_date"],
                            chat_message["message_time"],
                            chat_message["sender"],
                            chat_message["message"]
                    ))

            end = perf_counter()
            print(f"\nINSERT into chat_messages completed in {end - start} seconds")


        chunks_to_embed = chunk_chat(
                session_id=db_session_id,
                document_id=db_document_id,
                chat=chat
            )


        background_task.add_task(embed_chunks, chunks_to_embed)
        # embed_chunks(chunks_to_embed)

        return {
            "success" : True,
            "session_id" : db_session_id,
            "document_id" : db_document_id,
            "chat" : chat
        }
