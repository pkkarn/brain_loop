# Brain Loop

<p align="center">
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/LangGraph-1C3C3A?style=for-the-badge&logo=langchain&logoColor=white" alt="LangGraph" />
  <img src="https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React-20232A?style=for-the-badge&logo=react&logoColor=61DAFB" alt="React" />
  <img src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=FFD62B" alt="Vite" />
  <img src="https://img.shields.io/badge/Ant%20Design-0170FE?style=for-the-badge&logo=antdesign&logoColor=white" alt="Ant Design" />
  <img src="https://img.shields.io/badge/Google%20Gemini-8E75C2?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Google Gemini" />
  <img src="https://img.shields.io/badge/SQLite-07405E?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite" />
  <img src="https://img.shields.io/badge/ChromaDB-002E4F?style=for-the-badge&logo=chroma&logoColor=white" alt="ChromaDB" />
</p>

A chat-driven, interactive knowledge-graph application. Brain Loop allows you to visualize and interact with a knowledge graph (built using AntV G6) via natural language chat driven by a Google Gemini-powered LangGraph backend.


<p align="center">
  <img src="demo/demo1.png" alt="Brain Loop Screenshot" width="800" />
</p>
<p align="center">
  <img src="demo/demo_gif_raw_loop.gif" alt="Brain Loop Walkthrough" width="800" />
</p>

---

## Key Features

- **Interactive Knowledge Graph**: Beautiful, responsive visualization of nodes and edges using AntV G6.
- **Natural Language Chat**: Add, update, delete nodes/edges, or query your graph by simply chatting.
- **Intelligent Routing**: Uses Google Gemini to classify messages into operations (mutations) or queries (questions).
- **RAG-based Question Answering**: Grounded responses about your graph, retrieved via semantic search over ChromaDB.
- **Tenant Isolation**: Fully isolated database (SQLite) and vector collection (ChromaDB) for each user.

---

## System Architecture

```
React (antd + G6)                 FastAPI                       Storage
┌───────────────┐   JWT   ┌──────────────────────┐   ┌──────────────────────┐
│ Login          │────────▶│ /auth/register|login │──▶│ SQLite users          │
│ GraphCanvas(G6)│  GET    │ /graph               │──▶│ SQLite nodes/edges    │
│ ChatPanel      │  POST   │ /chat                │   │  (keyed by user_id)   │
│                │         │                      │   │                      │
└───────────────┘         │   │                  │   │ ChromaDB user_<id>    │
                          │   ▼ LangGraph        │   │  collections          │
                          │ route ─┬─▶ operate ──┼──▶│ write SQLite + resync │
                          │        └─▶ answer  ──┼──▶│ query ChromaDB        │
                          └──────────────────────┘   └──────────────────────┘
```

### LangGraph Workflow (`backend/app/agent.py`)

The state of the graph consists of `{user_id, message, intent, reply, graph_changed}`.

1. **`route`** — Classifies the user message as a **graph operation** (adding, updating, or deleting nodes/edges) or a **query** (questions about graph relationships).
2. **`operate`** — Translates natural language requests into structured database operations (e.g., SQLite insertions/deletions) and performs a full synchronization of the user's vector index in ChromaDB.
3. **`answer`** — Performs a semantic search against the user's ChromaDB collection and queries Gemini with the retrieved context to answer user queries with strictly grounded data.

---

## Installation & Setup

### Prerequisites

- **Python**: v3.10+
- **Node.js**: v18+
- **Gemini API Key**: Obtain a key from [Google AI Studio](https://aistudio.google.com/).

### Backend Setup

1. **Navigate to backend folder**:
   ```bash
   cd backend
   ```

2. **Create a virtual environment & install dependencies**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

3. **Configure Environment Variables**:
   Create a `.env` file in the `backend` folder:
   ```bash
   cp .env.example .env
   ```
   Open the `.env` file and populate it with your keys:
   ```env
   GEMINI_API_KEY=your-actual-api-key-here
   JWT_SECRET=change-me-to-a-random-secured-key
   # Optional: defaults to gemini-3.5-flash
   GEMINI_MODEL=gemini-3.5-flash
   ```

4. **Run Backend Server**:
   ```bash
   uvicorn app.main:app --reload --port 8000
   ```

### Frontend Setup

1. **Navigate to client folder**:
   ```bash
   cd ../client
   ```

2. **Install dependencies**:
   ```bash
   npm install
   ```

3. **Run Development Server**:
   ```bash
   npm run dev
   ```
   Open [http://localhost:5173](http://localhost:5173) in your browser to access the app.

---

## Data Model

- **Nodes**: `nodes(id, user_id, label, description)` where `id` is a slug of the label.
- **Edges**: `edges(id, user_id, source, target, label)` where `id` is `source--target`.
- Deleting a node cascades to its edges automatically in the database store.
