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
from config import settings

from services.embed import chunk_chat, embed_chunks

client = OpenAI()
upload_router = APIRouter()
database_url = settings.database_url

logger = logging.getLogger(__name__)




@upload_router.post("/upload", status_code = status.HTTP_201_CREATED)
async def upload_file(
    background_task : BackgroundTasks,
    file : Annotated[UploadFile, File()] = None,
    session_id : str = Cookie(default=None)):   # retrieves browser saved cookie

        chat = await parse_file(file)


        start = perf_counter()
        # inserts file details and chats into database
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



        chunks_to_embed = chunk_chat(
                session_id=db_session_id,
                document_id=db_document_id,
                chat=chat
            )


        background_task.add_task(embed_chunks, chunks_to_embed)

        return {
            "success" : True,
            "session_id" : db_session_id,
            "document_id" : db_document_id,
            "filename" : file.filename,
            "chat" : chat
        }










message_start_pattern = re.compile(
    r"^(?:\[(?P<bracket_date>\d{1,2}/\d{1,2}/\d{2,4}),\s*"
    r"(?P<bracket_time>\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?i:[AP]M))?)\]|"
    r"(?P<plain_date>\d{1,2}/\d{1,2}/\d{2,4}),\s*"
    r"(?P<plain_time>\d{1,2}:\d{2}(?::\d{2})?(?:\s*(?i:[AP]M))?))\s*"
    r"(?:-\s*)?(?P<body>.*)$"
)

"""WhatsApp writes dates in the phone's regional format, so 05/12/24 can be 5 December or May 12.
A number above 12 can only be a day, so the whole file is checked for one to find the order"""
def is_day_first(timestamps : list[tuple[str, str]]) -> bool:
    day_first = month_first = 0
    for date, _ in timestamps:
        first, second, _ = date.split("/")
        day_first += int(first) > 12
        month_first += int(second) > 12

    if day_first != month_first:
        return day_first > month_first

    # No clue in the dates: US exports look like 5/12/24, 10:15 PM, most others are day first
    date, time = timestamps[0]
    return not (len(date.split("/")[-1]) == 2 and time.upper().endswith("M"))


def parse_date_time(date : str, time : str, day_first : bool) -> datetime:
    date_format = "%d/%m/" if day_first else "%m/%d/"
    date_format += "%y" if len(date.split("/")[-1]) == 2 else "%Y"

    time_format = "%H:%M" if time.count(":") == 1 else "%H:%M:%S"
    if time.upper().endswith("M"):
        time_format = time_format.replace("%H", "%I") + " %p"

    return datetime.strptime(f"{date} {time}", f"{date_format} {time_format}")


patterns_to_skip = [
    "<sticker omitted>",
    "<image omitted>",
    "<audio omitted>",
    "<media omitted>",
    "<Media omitted>",
    "<voice message omitted>",
    "<video omitted>",
    "<video message omitted>",
    "<document omitted>",
    "<unknown message>",
    "<album message>",
    "<This message was edited>",
    "[Forwarded]",
    "[Forwarded many times]",

    "This message was deleted",
    "You deleted this message",
    "Messages and calls are end-to-end encrypted. No one outside of this chat, not even WhatsApp, can read or listen to them.",

    "sticker omitted",
    "image omitted",
    "audio omitted",
    "video omitted",

    "Messages and calls are end-to-end encrypted. Only people in this chat can read, listen to, or share them.",
    "Missed voice call, Tap to call back",
    "You turned on disappearing messages. New messages will disappear from this chat 24 hours after they're sent, except when kept. Tap to change.",
    "turned off disappearing messages. Tap to change.",

    "<message_history_notice message>"
]


# group_chat_indicators = [
    # "you joined using this group's invite link",
    # "changed this group's settings",
    # "created the group",
    # "added You",
    # "joined via invite link",
    # "Only community admins can add groups"
# ]

MAX_UPLOAD_SIZE_MB = 10 * 1024 * 1024   #10mb
async def parse_file(file: UploadFile) -> list[dict]:
    if not file:
        raise HTTPException(status_code=404, detail="No file uploaded")

    
    if file.size > MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail="File size must not exceed 10MB. Retry uploading without media included"
        )

    if not file.filename.endswith(".txt"):
        raise HTTPException(status_code=415, detail="Invalid file type")

    try:
        read_file = await file.read()
        chat_string = read_file.decode("utf-8")

        chat_string = re.sub(r"[\u200e\u200f\ufeff\u202f]", "", chat_string)


        for item in patterns_to_skip:
            chat_string = chat_string.replace(item, "")
    except UnicodeDecodeError:
        raise HTTPException(
            status_code=422,
            detail="Couldn't read file. Make sure to upload a valid WhatsApp chat export.",
        )

    except HTTPException:
        raise

    except Exception as e:
        logger.exception(f"Unexpected error while parsing WhatsApp chat. {e}")

    # A new timestamp starts a message; intervening lines belong to its body.
    # This supports both bracketed iOS exports and Android's date - sender format.
    text_blocks = []
    current = None
    for line in chat_string.splitlines():
        match = message_start_pattern.match(line)
        if match:
            if current:
                text_blocks.append(current)
            message_date = match.group("bracket_date") or match.group("plain_date")
            message_time = match.group("bracket_time") or match.group("plain_time")
            current = [message_date, message_time, match.group("body")]
        elif current is not None:
            current[2] += "\n" + line
    if current:
        text_blocks.append(current)

    if not text_blocks:
        raise HTTPException(
            status_code=422,
            detail="Couldn't read file. Make sure to upload a valid WhatsApp chat export.",
        )

    day_first = is_day_first([(date, time) for date, time, _ in text_blocks])

    chat = []
    for index, text in enumerate(text_blocks):
        message_date, message_time, raw_body = text
        message_time = re.sub(r"(?i)(\d)(AM|PM)$", r"\1 \2", message_time.strip())
        if ": " not in raw_body:
            continue
        sender, body = raw_body.split(": ", 1)
        message_details = {
            "message_date": message_date,
            "message_time": message_time,
            "sender": sender.strip(),
            "message": body,
        }
        message_details["message_id"] = index

        # WhatsApp exports can contain sender records with no message body.
        # Ignore those before either chat_messages or message_chunks are written.
        message_details["message"] = message_details["message"].strip()
        if not message_details["message"]:
            continue

        try:
            parsed_date_time = parse_date_time(message_date, message_time, day_first)
        except ValueError:
            # one unreadable date shouldn't fail the whole upload
            logger.warning("Skipped message %d: unreadable date", index)
            continue

        message_details["date_time"] = parsed_date_time.replace(tzinfo=timezone.utc)
        message_details["message_date"] = parsed_date_time.date()
        message_details["message_time"] = parsed_date_time.time()
        chat.append(message_details)

    if not chat:
        raise HTTPException(
            status_code=422,
            detail="No messages found. Make sure to upload a valid WhatsApp chat export.",
        )

    return chat
