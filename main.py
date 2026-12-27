from fastapi import FastAPI, Request, Cookie, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles

from datetime import datetime, timezone

import secrets
import logging

import psycopg
from psycopg.rows import dict_row   # tells database to return queries as dictionaries


from openai import OpenAI
from config import settings, log_process

from routes import upload, search

logger = logging.getLogger(__name__)

client = OpenAI()
database_url = settings.database_url



app = FastAPI()

app.mount(path="/static", app=StaticFiles(directory="static"), name="static")

app.include_router(upload.upload_router)
app.include_router(search.search_router)



templates = Jinja2Templates(directory="templates")


@app.get("/")
def home(request : Request) -> HTMLResponse:
        session_id = request.cookies.get("session_id") # has to match name of the set cookie

        if not session_id:
            session_id = secrets.token_urlsafe(32)

        # does not use location time
        current_time = datetime.now(timezone.utc).replace(tzinfo=None)

        with log_process("load home page data", logger=logger):
            with psycopg.connect(database_url, row_factory=dict_row) as conn:
                conn.execute("""
                    INSERT INTO workspace(session_id, last_seen)
                    VALUES (%s, %s)
                    ON CONFLICT(session_id)
                    DO UPDATE SET
                        last_seen = EXCLUDED.last_seen
                """, params=(session_id, current_time,))

                documents = conn.execute("""
                    SELECT id AS document_id, filename
                    FROM chat_documents
                    WHERE session_id = %s
                """, params = (session_id,))

                response = templates.TemplateResponse(
                    request=request,
                    name="main.html",
                    context = {
                        "request" : request,
                        "documents" : documents.fetchall()
                    }
                )

                response.set_cookie(
                    key = "session_id",
                    value = session_id,
                    httponly=True,
                    secure = True,
                    samesite="lax"
                )

        return response



"""Returns all messages for a given document ID that exists in a session"""
@app.get("/document/{doc_id}/messages")
def get_messages(doc_id: int, session_id: str = Cookie(default=None)):

    with log_process("load document messages", logger=logger):
        with psycopg.connect(database_url, row_factory=dict_row) as conn:
            # First, check whether the document belongs to this session
            document = conn.execute("""
                SELECT id
                FROM chat_documents
                WHERE id = %s
                AND session_id = %s
            """, (doc_id, session_id)).fetchone()

            if not document:
                raise HTTPException(
                    status_code = 404,
                    detail = "Document not found for this session"
                )

            # Then fetch its messages (returns list of dict)
            document_messages = conn.execute("""
                SELECT document_id, message_id, date_time, message_date, message_time, sender, message
                FROM chat_messages
                WHERE document_id = %s
            """, (doc_id,)).fetchall()

            return document_messages











from apscheduler.schedulers.background import BackgroundScheduler

scheduler = BackgroundScheduler()

def delete_inactive_sessions():
     with psycopg.connect(database_url) as conn:
        conn.execute("""
            DELETE FROM workspace
            WHERE last_seen <= NOW() - INTERVAL '24 hours'
        """)


scheduler.add_job(
    delete_inactive_sessions,
    trigger="interval",
    hours = 1
)

scheduler.start()