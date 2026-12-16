from fastapi import APIRouter, HTTPException
from fastapi import Cookie, APIRouter, Form
from pydantic import BaseModel

import psycopg
from psycopg.rows import dict_row   # tells database to return queries as dictionaries


from services.search import hybrid_search

from config import settings


database_url = settings.database_url
search_router = APIRouter()



class SearchRequest(BaseModel):
    document_id : int
    query : str

# searchrequestresponse model
class SearchResponse(BaseModel):
    document_id : int
    user_search : str
    search_result : str


@search_router.post("/search")
async def search_message(
        request : SearchRequest,
        session_id : str = Cookie(default=None)):

    with psycopg.connect(database_url, row_factory=dict_row) as conn:
        # CTEs dont have IDs of their own, we return the referenced table's id for that
        existing_document = conn.execute("""
            WITH search_document AS (
            SELECT * FROM chat_documents
            WHERE session_id = %s
            AND id = %s
            )

            SELECT document_id, chunk_id, message_ids, messages FROM message_chunks
            WHERE document_id IN (SELECT id FROM search_document)
            """, params = (session_id,request.document_id)).fetchall()

        if not existing_document:
            raise HTTPException(
                status_code=404,
                detail="document not found for this session"
            )



    

    search_details = {
        "query" : request.query,
        "session_id" : session_id,
        "document_id" : request.document_id
    }

    hybrid_search_results = hybrid_search(request.query, request.document_id)

    # Full search results details
    search_results = [{**search_details, **result} for result in hybrid_search_results]

    # details we want to send the frontend
    result = [{
        "query" : result["query"], 
        "document_id" : result["document_id"],
        "message_ids" : result["message_ids"],
        "result_messages" : result["messages"]} for result in search_results]

    return result









