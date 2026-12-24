# Recall

Long WhatsApp conversations can make it difficult to find a detail when you only remember the topic or meaning, not the exact words. Recall lets you upload an exported chat, browse its messages, and search for relevant conversations using a natural-language query.

You can try it out online [here](https://recall.fastapicloud.dev/).

## How it works

- Upload a WhatsApp chat export as a `.txt` file. Recall reads and saves its text messages.
- Select an uploaded chat to view its messages in date order.
- Search within the selected chat with a phrase or natural-language question. Recall combines keyword matching and semantic similarity to find relevant parts of the conversation, then shows the matching messages in the chat. Use the result controls to move between matches.
- Chats are saved on the server and associated with a browser session. They appear again when you return with that same session; closing the browser, clearing or changing the session cookie will open up a new separate workspace. Inactive sessions are deleted after 24hrs for added data security

Sticker and media content (including images, audio, and video) is not displayed or searchable yet. Group chats are not currently supported.

## Search details

Recall uses a hybrid retrieval process so results can match both exact terms and related meaning:

1. **Chunking:** Messages are grouped into chunks of five, with two messages overlapping between neighboring chunks. The overlap keeps nearby context available when a relevant message falls near a chunk boundary.
2. **Embeddings and semantic search:** Each chunk is embedded with OpenAI's `text-embedding-3-small` model and stored in PostgreSQL with pgvector. At search time, Recall embeds the query with the same model and ranks chunks by cosine similarity. This can find related ideas even when the wording differs.
3. **Keyword search:** PostgreSQL full-text search looks for query terms in the chunk text and ranks matching chunks by keyword relevance.
4. **Hybrid ranking:** Each method returns up to 10 chunks. Recall combines their rankings with reciprocal rank fusion (RRF), which gives a boost to chunks found by both methods. Because the lists are merged, the final hybrid list can contain up to 20 unique chunks; it is not currently capped to 10 after fusion.
5. **Query Rewrite:** Search box gives users freedom to write or desribe the context of conversations or messages they may be looking to find; this dilutes search results with filler. so we make use of a lightweight model to extract only relevant context and keywords.
6. **Results:** The API returns the messages and message IDs from the ranked chunks. The interface navigates through matching messages in the selected chat.

## Requirements

- Python 3.14 or newer
- PostgreSQL with the project's database schema
- An OpenAI API key (used to create chat search embeddings)

## Run locally

1. Install the Python dependencies:

   ```bash
   pip install .
   ```

2. Create a `.env` file in the project root:

   ```env
   DATABASE_URL=your_postgresql_connection_string
   OPENAI_API_KEY=your_openai_api_key
   ```

3. Start the app:

   ```bash
   fastapi dev main.py
   ```

4. Open the local address shown in the terminal.

Upload a WhatsApp chat exported as a `.txt` file to get started.
