"""FastAPI entrypoint: auth, graph fetch, and the LangGraph-backed chat endpoint."""
import os

from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

from fastapi import Depends, FastAPI, HTTPException  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel  # noqa: E402

from . import graph_store  # noqa: E402
from .auth import authenticate, create_token, get_current_user, register_user  # noqa: E402
from .db import init_db  # noqa: E402

app = FastAPI(title="Brain Loop")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


class Credentials(BaseModel):
    email: str
    password: str


class ChatMessage(BaseModel):
    message: str


@app.post("/auth/register")
def register(body: Credentials):
    user_id = register_user(body.email, body.password)
    return {"token": create_token(user_id)}


@app.post("/auth/login")
def login(body: Credentials):
    user_id = authenticate(body.email, body.password)
    return {"token": create_token(user_id)}


@app.get("/graph")
def get_graph(user_id: int = Depends(get_current_user)):
    return graph_store.get_graph(user_id)


@app.post("/chat")
def chat(body: ChatMessage, user_id: int = Depends(get_current_user)):
    if not os.environ.get("GEMINI_API_KEY"):
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY is not set on the server (backend/.env)")
    from .agent import run_chat  # deferred: genai client needs env loaded first

    return run_chat(user_id, body.message)
