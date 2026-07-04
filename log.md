# Build Log

## Step 1 — Backend scaffold (FastAPI)
- Created `backend/` with a Python 3.13 venv and `requirements.txt`
  (fastapi, uvicorn, google-genai, langgraph, chromadb, pyjwt, python-dotenv, pydantic).
- `app/db.py`: SQLite with three tables — `users`, `nodes`, `edges`. Nodes/edges are
  keyed by `(id, user_id)` so every user is an isolated tenant.
- `app/auth.py`: plain JWT auth. Passwords hashed with PBKDF2 (stdlib, no bcrypt dep),
  HS256 tokens with 7-day expiry, `get_current_user` FastAPI dependency reads the
  Bearer token.

## Step 2 — Graph store + RAG (ChromaDB)
- `app/graph_store.py`: CRUD for nodes/edges. Node ids are slugs of the label
  (e.g. "Quantum Physics" → `quantum-physics`); edge ids are `source--target`.
  Deleting a node cascades to its edges. `graph_as_text()` renders an LLM-readable
  snapshot.
- `app/rag.py`: ChromaDB `PersistentClient` at `backend/chroma_data/`, one collection
  per user (`user_<id>`). Ingestion = full re-sync after any mutation (graphs are
  small, so delete-collection + re-add is the simplest correct approach). Each node
  becomes a document describing its label, description, and neighbors; each edge
  becomes a sentence document. Retrieval = `collection.query` top-6.
- Fixed: `delete_collection` raises `NotFoundError` on first sync — now guarded.
- Verified with a smoke test (add nodes/edge → sync → retrieve → clean up).
  Chroma downloads its local MiniLM embedding model (~80 MB) on first use, then caches it.

## Step 3 — LangGraph workflow
- `app/agent.py`: three-node StateGraph — `route` → (`operate` | `answer`) → END.
  - `route`: Gemini (`gemini-3.5-flash`) classifies the message into
    `operation` or `query` using structured output (`generate_content` with
    `response_schema` set to a Pydantic `Intent` model).
  - `operate`: Gemini sees the current graph snapshot and emits an `OperationPlan`
    (list of add_node/update_node/delete_node/add_edge/delete_edge + a summary).
    Ops are applied to SQLite, then the user's Chroma collection is re-synced.
  - `answer`: retrieves top-6 docs from the user's Chroma collection and answers
    grounded in them.
- LLM calls use the official `google-genai` SDK directly inside LangGraph nodes
  (no langchain wrapper needed).

## Step 4 — API surface (`app/main.py`)
- `POST /auth/register`, `POST /auth/login` → `{token}`
- `GET /graph` (auth) → `{nodes, edges}` for the current user
- `POST /chat` (auth) → runs the LangGraph workflow, returns
  `{reply, intent, graph_changed}`
- CORS allows `http://localhost:5173` (Vite dev server). `.env` loaded from
  `backend/.env` (see `.env.example`). Missing `GEMINI_API_KEY` on `/chat`
  returns a clear 500 message instead of a stack trace.
- End-to-end tested register → login → graph → chat (chat verified up to the LLM
  call boundary; needs a real API key).

## Step 5 — Frontend (Vite + React + Ant Design + AntV G6)
- Scaffolded `client/` with Vite (React template); installed `antd`, `@antv/g6` (v5),
  `@ant-design/icons`, `axios`; removed template boilerplate.
- `src/api.js`: axios instance with Bearer-token interceptor (token in localStorage).
- `src/Login.jsx`: antd Card with Login/Register tabs.
- `src/GraphCanvas.jsx`: G6 v5 force-layout graph; re-renders via `setData()` when
  the graph prop changes; drag/zoom behaviors enabled.
- `src/ChatPanel.jsx`: chat UI with intent tag (operation/query) on assistant
  replies; triggers a graph refetch when the backend reports `graph_changed`.
- `src/App.jsx`: auth gate → Layout with G6 canvas (left) + chat sider (right).
- `npm run build` passes.

## Step 6 — Docs
- Wrote this log and `handoff.md`.

## Step 7 — Switched LLM from Claude to Gemini (cost)
- Replaced the `anthropic` SDK with `google-genai` in `app/agent.py`.
- Model: `gemini-3.5-flash` (current GA Flash; also what `gemini-flash-latest`
  points to), overridable via `GEMINI_MODEL` env var.
- Structured outputs (intent routing + operation plans) now use
  `generate_content(..., response_mime_type="application/json",
  response_schema=<PydanticModel>)` and read `resp.parsed` — same Pydantic
  models as before, no workflow changes.
- `.env` now needs `GEMINI_API_KEY` (see `.env.example`); `/chat` returns a
  clear error if it's missing. `anthropic` removed from requirements/venv.
