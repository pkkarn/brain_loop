"""LangGraph workflow driving the chatbot.

    router ──(operation)──▶ operate ──▶ END
       └────(query)──────▶ answer  ──▶ END

- router: Gemini classifies the message as a graph OPERATION (add/update/delete
  nodes or edges) or a QUERY (question about the graph).
- operate: Gemini emits a structured list of operations against the current
  graph snapshot; we apply them to SQLite and re-sync ChromaDB.
- answer: retrieve relevant docs from the user's ChromaDB collection and let
  Gemini answer grounded in them.
"""
import os
from typing import Literal, TypedDict

from google import genai
from google.genai import types
from langgraph.graph import END, StateGraph
from pydantic import BaseModel, Field

from . import graph_store, rag

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")

client = genai.Client()  # reads GEMINI_API_KEY from the environment


class AgentState(TypedDict):
    user_id: int
    message: str
    intent: str
    reply: str
    graph_changed: bool


# --- structured output schemas ---

class Intent(BaseModel):
    intent: Literal["operation", "query"] = Field(
        description="'operation' if the user wants to add/update/delete nodes or edges; "
                    "'query' if the user is asking a question about the graph."
    )


class Operation(BaseModel):
    action: Literal["add_node", "update_node", "delete_node", "add_edge", "delete_edge"]
    label: str | None = Field(default=None, description="Node label (add_node/update_node) or edge label (add_edge)")
    description: str | None = Field(default=None, description="Node description (add_node/update_node)")
    node_id: str | None = Field(default=None, description="Target node id (update_node/delete_node)")
    source: str | None = Field(default=None, description="Source node id (add_edge)")
    target: str | None = Field(default=None, description="Target node id (add_edge)")
    edge_id: str | None = Field(default=None, description="Edge id (delete_edge)")


class OperationPlan(BaseModel):
    operations: list[Operation]
    summary: str = Field(description="One or two friendly sentences telling the user what was done.")


def _generate_structured(system: str, message: str, schema):
    resp = client.models.generate_content(
        model=MODEL,
        contents=message,
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_schema=schema,
        ),
    )
    return resp.parsed


# --- graph nodes ---

def route(state: AgentState) -> AgentState:
    result = _generate_structured(
        "Classify the user's message about their knowledge graph.",
        state["message"],
        Intent,
    )
    state["intent"] = result.intent
    return state


def operate(state: AgentState) -> AgentState:
    user_id = state["user_id"]
    graph = graph_store.get_graph(user_id)
    plan = _generate_structured(
        (
            "You translate a user's request into operations on their knowledge graph.\n"
            "Rules:\n"
            "- Reference existing nodes/edges by their exact id from the snapshot.\n"
            "- When adding an edge to a node that doesn't exist yet, add the node first.\n"
            "- add_edge source/target must be node ids (for brand-new nodes, use a lowercase "
            "hyphenated slug of the label — that is how ids are generated).\n\n"
            f"Current graph:\n{graph_store.graph_as_text(graph)}"
        ),
        state["message"],
        OperationPlan,
    )

    applied = 0
    for op in plan.operations:
        if op.action == "add_node" and op.label:
            graph_store.add_node(user_id, op.label, op.description or "")
        elif op.action == "update_node" and op.node_id:
            graph_store.update_node(user_id, op.node_id, op.label, op.description)
        elif op.action == "delete_node" and op.node_id:
            graph_store.delete_node(user_id, op.node_id)
        elif op.action == "add_edge" and op.source and op.target:
            graph_store.add_edge(user_id, op.source, op.target, op.label or "")
        elif op.action == "delete_edge" and op.edge_id:
            graph_store.delete_edge(user_id, op.edge_id)
        else:
            continue
        applied += 1

    if applied:
        rag.sync_graph(user_id, graph_store.get_graph(user_id))

    state["reply"] = plan.summary if applied else "I couldn't map that to any graph change. Could you rephrase?"
    state["graph_changed"] = applied > 0
    return state


def answer(state: AgentState) -> AgentState:
    docs = rag.retrieve(state["user_id"], state["message"])
    context = "\n".join(f"- {d}" for d in docs) if docs else "(no graph content ingested yet)"
    resp = client.models.generate_content(
        model=MODEL,
        contents=state["message"],
        config=types.GenerateContentConfig(
            system_instruction=(
                "You answer questions about the user's knowledge graph. Ground your answer "
                "strictly in the retrieved graph context below. If the context doesn't cover "
                "the question, say so.\n\nRetrieved context:\n" + context
            ),
        ),
    )
    state["reply"] = resp.text
    state["graph_changed"] = False
    return state


def _build():
    g = StateGraph(AgentState)
    g.add_node("route", route)
    g.add_node("operate", operate)
    g.add_node("answer", answer)
    g.set_entry_point("route")
    g.add_conditional_edges("route", lambda s: s["intent"], {"operation": "operate", "query": "answer"})
    g.add_edge("operate", END)
    g.add_edge("answer", END)
    return g.compile()


workflow = _build()


def run_chat(user_id: int, message: str) -> dict:
    result = workflow.invoke(
        {"user_id": user_id, "message": message, "intent": "", "reply": "", "graph_changed": False}
    )
    return {"reply": result["reply"], "intent": result["intent"], "graph_changed": result["graph_changed"]}
