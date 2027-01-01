# Recall

Long WhatsApp conversations can make it difficult to find a detail when you only remember the topic or meaning, not the exact words. Recall lets you upload an exported chat, browse its messages, and search for relevant conversations using a natural-language query.

You can try it out online [here](https://recall.fastapicloud.dev/).

## How it works

- Upload a WhatsApp chat export as a `.txt` file. Recall reads and saves its text messages.
- Select an uploaded chat to view its messages in date order.
- Search within the selected chat with a phrase or natural-language question. Recall combines keyword matching and semantic similarity to find relevant parts of the conversation, then shows the matching messages in the chat. Use the result controls to move between matches.
- Chats are saved on the server and associated with a browser session. They appear again when you return with that same session; closing the browser, clearing or changing the session cookie will open up a new separate workspace. Inactive sessions are deleted after 24hrs for added data security

Sticker and media content (including images, audio, and video) is not displayed or searchable yet. Both one-to-one and group chats are supported.

## Search details

Recall uses a hybrid retrieval process so results can match both exact terms and related meaning:

1. **Chunking:** Messages are grouped into chunks of five, with two messages overlapping between neighboring chunks. The overlap keeps nearby context available when a relevant message falls near a chunk boundary.

2. **Embeddings and semantic search:** Each chunk is embedded with OpenAI's `text-embedding-3-small` model and stored in PostgreSQL with pgvector. At search time, Recall embeds the query with the same model and ranks chunks by cosine similarity. This can find related ideas even when the wording differs.

3. **Keyword search:** PostgreSQL full-text search looks for query terms in the chunk text and ranks matching chunks by keyword relevance.

4. **Hybrid ranking:** Each method returns up to 30 chunks. Recall combines their rankings with reciprocal rank fusion (RRF), which gives a boost to chunks found by both methods. The merged list can contain up to 60 unique chunks.

5. **Reranking:** TypeSafe's Jev model scores each of those chunks from 0 to 1 for how well it matches the query. Chunks below 0.5 are dropped and the rest are sorted best first, so a search with no relevant messages returns nothing instead of weak matches. If the reranker is unavailable, Recall falls back to the top 10 chunks from the hybrid ranking.

6. **Results:** The API returns the messages and message IDs from the remaining chunks. The interface navigates through matching messages in the selected chat.

## Privacy

- Uploaded chats are stored in the app's database and linked to your browser session. They are deleted after 24 hours of inactivity.
- The text of an uploaded chat is sent to OpenAI to create embeddings. Search queries are sent there too.
- When you search, the query and up to 60 matching excerpts are sent to TypeSafe for reranking.
- Chats contain other people's messages as well as yours, so only upload one you're comfortable sharing with these services.

## Requirements

- Python 3.14 or newer
- PostgreSQL with the project's database schema
- An OpenAI API key (used to create chat search embeddings)
- A TypeSafe API key (used to rerank search results)

## Run locally

1. Install the Python dependencies:

   ```bash
   pip install .
   ```

2. Create a `.env` file in the project root:

   ```env
   DATABASE_URL=your_postgresql_connection_string
   OPENAI_API_KEY=your_openai_api_key
   TYPESAFE_API_KEY=your_typesafe_api_key
   ```

3. Start the app:

   ```bash
   fastapi dev main.py
   ```

4. Open the local address shown in the terminal.

Upload a WhatsApp chat exported as a `.txt` file (without media) to get started.
