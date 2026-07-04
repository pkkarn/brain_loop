# Brain Loop — Handoff

A chat-driven knowledge-graph app. Users see their graph (nodes + edges) rendered
with AntV G6 and talk to a chatbot. A LangGraph workflow on the backend decides
whether each message is a **graph operation** (add/update/delete nodes or edges)
or a **query** (question about the graph, answered via RAG over ChromaDB).

## How to run

```bash
# Backend (terminal 1)
cd backend
cp .env.example .env        # put your real GEMINI_API_KEY + a JWT_SECRET in it
.venv/bin/uvicorn app.main:app --reload --port 8000

# Frontend (terminal 2)
cd client
npm run dev                 # http://localhost:5173
```

The venv already exists with all deps installed (`backend/.venv`). If recreating:
`python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`.

## Architecture

```
React (antd + G6)                 FastAPI                       Storage
┌───────────────┐   JWT   ┌──────────────────────┐   ┌──────────────────────┐
│ Login          │────────▶│ /auth/register|login │──▶│ SQLite users          │
│ GraphCanvas(G6)│  GET    │ /graph               │──▶│ SQLite nodes/edges    │
│ ChatPanel      │  POST   │ /chat                │   │  (keyed by user_id)   │
└───────────────┘         │   │                  │   │ ChromaDB user_<id>    │
                          │   ▼ LangGraph        │   │  collections          │
                          │ route ─┬─▶ operate ──┼──▶│ write SQLite + resync │
                          │        └─▶ answer  ──┼──▶│ query ChromaDB        │
                          └──────────────────────┘   └──────────────────────┘
```

### The LangGraph workflow (`backend/app/agent.py`)

State: `{user_id, message, intent, reply, graph_changed}`.

1. **route** — one Gemini call (`gemini-3.5-flash`) with structured output
   (`response_schema` + Pydantic `Intent`, parsed via `resp.parsed`) classifies the message:
   - "add a node called X", "connect X to Y", "delete the edge between…" → `operation`
   - "what's connected to X?", "summarize my graph" → `query`
2. **operate** (operational route) — Gemini receives the *full current graph as text*
   (`graph_store.graph_as_text`) plus the user message, and returns an
   `OperationPlan`: a list of typed ops
   (`add_node | update_node | delete_node | add_edge | delete_edge`) and a
   user-facing summary. The ops are applied to SQLite in order. Because the model
   sees real node ids, it can reference existing nodes correctly; for new nodes it
   uses the same slug convention the store uses (`"My Node"` → `my-node`), so an
   `add_node` followed by an `add_edge` in the same plan lines up. After applying,
   the user's whole graph is **re-ingested into ChromaDB** (full resync — simple
   and always consistent; fine because personal graphs are small).
3. **answer** (query route) — the message is embedded and matched against the
   user's Chroma collection (top-6 docs); Gemini answers grounded strictly in the
   retrieved context.

The response `{reply, intent, graph_changed}` goes back to the client; if
`graph_changed` is true, the client refetches `/graph` and re-renders G6.

### RAG / ChromaDB (`backend/app/rag.py`)

- One **collection per user** = tenant isolation (`user_<id>`), persistent at
  `backend/chroma_data/`.
- Documents: one per node ("Node 'X'. Description: … It connects to 'Y' (label)…")
  and one per edge ("Edge: 'X' relates to 'Y'."). Embedding neighbor info into node
  docs means one retrieved doc usually answers "what is X connected to?" directly.
- Embeddings: Chroma's default local model (all-MiniLM-L6-v2 via ONNX). Downloaded
  once to `~/.cache/chroma/` (~80 MB) — the very first sync/query is slow, then fast.
- Ingestion is a **full resync** (delete collection, re-add all docs) after every
  mutation. Deliberate non-optimization: incremental upserts would need dirty
  tracking of neighbor docs; resync is O(graph size) and always correct.

### Auth (`backend/app/auth.py`)

Plain JWT, nothing fancy: PBKDF2-hashed passwords in SQLite, HS256 token with
7-day expiry, `Authorization: Bearer <token>` on every request, decoded by a
FastAPI dependency into `user_id`. Secret from `JWT_SECRET` in `backend/.env`.

### Frontend (`client/src`)

- `api.js` — axios with a token interceptor (token in localStorage).
- `App.jsx` — auth gate; layout = G6 canvas (main) + 380px chat sider.
- `GraphCanvas.jsx` — G6 **v5** API: creates the Graph once, then `setData()` +
  `render()` on prop change. Force layout, drag/zoom/drag-element behaviors.
- `ChatPanel.jsx` — sends to `/chat`, tags replies with the routed intent, and
  calls `onGraphChanged` → App refetches the graph.

## Data model

- `nodes(id, user_id, label, description)` — id is a slug of the label.
- `edges(id, user_id, source, target, label)` — id is `source--target`.
- Deleting a node cascades to its edges (in `graph_store.delete_node`).

## Known limitations / next steps

- Chat has no conversation memory — each message is handled independently.
- Graph refetch is full (fine at this scale).
- `JWT_SECRET` defaults to `dev-secret` if `.env` is missing — set it.
- No streaming responses; chat waits for the full LLM reply.
- LLM model defaults to `gemini-3.5-flash`; override with `GEMINI_MODEL` in `backend/.env`.
